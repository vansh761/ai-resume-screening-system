import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client'
import { applyToJob, getJob, getResume, listJobs, listMyApplications, listMyResumes } from '../../api/resources'
import type { User } from '../../api/types'
import { ToastProvider } from '../../components/ToastProvider'
import { authValue } from '../../test/auth-value'
import { makeApplication, makeJob, makeResume, makeResumeDetail, makeScore, page } from '../../test/fixtures'
import { WithAuth } from '../../test/WithAuth'
import { Applications } from './Applications'
import { Jobs } from './Jobs'
import { Overview } from './Overview'
import { Resumes } from './Resumes'

vi.mock('../../api/resources', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/resources')>()),
  applyToJob: vi.fn(),
  getJob: vi.fn(),
  getResume: vi.fn(),
  listJobs: vi.fn(),
  listMyApplications: vi.fn(),
  listMyResumes: vi.fn(),
}))

const api = {
  applyToJob: vi.mocked(applyToJob),
  getJob: vi.mocked(getJob),
  getResume: vi.mocked(getResume),
  listJobs: vi.mocked(listJobs),
  listMyApplications: vi.mocked(listMyApplications),
  listMyResumes: vi.mocked(listMyResumes),
}

const cara: User = { id: 'u1', email: 'cara@example.com', full_name: 'Cara Candidate', role: 'candidate' }

function renderPage(element: React.ReactNode) {
  return render(
    <MemoryRouter>
      <WithAuth value={authValue({ status: 'signedIn', user: cara })}>
        <ToastProvider>{element}</ToastProvider>
      </WithAuth>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  for (const mock of Object.values(api)) mock.mockReset()
  api.listJobs.mockResolvedValue(page([]))
  api.listMyResumes.mockResolvedValue(page([]))
  api.listMyApplications.mockResolvedValue(page([]))
})

afterEach(() => {
  vi.useRealTimers()
})

describe('Jobs page', () => {
  const backend = makeJob({ id: 'job-backend', title: 'Backend Engineer', location: 'Berlin' })
  const analyst = makeJob({ id: 'job-analyst', title: 'Data Analyst', location: 'Remote', required_skills: ['SQL'], preferred_skills: [] })
  const old = makeJob({ id: 'job-old', title: 'Retired Role', status: 'closed' })

  beforeEach(() => {
    api.listJobs.mockResolvedValue(page([backend, analyst, old]))
    api.listMyResumes.mockResolvedValue(page([makeResume()]))
    api.getResume.mockResolvedValue(makeResumeDetail())
  })

  it('lists only open jobs and narrows them as you type', async () => {
    const user = userEvent.setup()
    renderPage(<Jobs />)

    expect(await screen.findByRole('button', { name: 'Backend Engineer' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Data Analyst' })).toBeInTheDocument()
    expect(screen.queryByText('Retired Role')).not.toBeInTheDocument()
    expect(screen.getByText(/Showing 2 of 2 open jobs/)).toBeInTheDocument()

    await user.type(screen.getByRole('searchbox', { name: 'Search jobs' }), 'sql')

    expect(screen.queryByRole('button', { name: 'Backend Engineer' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Data Analyst' })).toBeInTheDocument()
    expect(screen.getByText(/Showing 1 of 2 open jobs/)).toBeInTheDocument()

    await user.clear(screen.getByRole('searchbox', { name: 'Search jobs' }))
    await user.type(screen.getByRole('searchbox', { name: 'Search jobs' }), 'zzz')
    expect(screen.getByText('No jobs match that search')).toBeInTheDocument()
  })

  it('previews the skills match, then applies and shows the score', async () => {
    const user = userEvent.setup()
    const created = makeApplication({ job_id: 'job-backend', score: makeScore({ overall_score: 71.5 }) })
    api.applyToJob.mockResolvedValue(created)
    renderPage(<Jobs />)

    await user.click(await screen.findByRole('button', { name: 'Backend Engineer' }))

    // the resume has "python" and "fastapi"; the job requires Python and Kubernetes
    expect(await screen.findByText('Python', { selector: 'mark' })).toBeInTheDocument()
    const missing = screen.getByText('Required skills not found').parentElement as HTMLElement
    expect(within(missing).getByText(/Kubernetes/)).toBeInTheDocument()
    expect(screen.getByText(/official score is calculated when you apply/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Apply with this resume' }))

    await waitFor(() => expect(api.applyToJob).toHaveBeenCalledWith('job-backend', 'resume-1'))
    expect(await screen.findByText(/You applied on/)).toBeInTheDocument()
    expect(screen.getByRole('meter', { name: 'Overall match score' })).toHaveAttribute('aria-valuenow', '72')
    expect(screen.getByText('Applied to Backend Engineer.')).toBeInTheDocument()
  })

  it("shows the server's reason when applying fails", async () => {
    const user = userEvent.setup()
    api.applyToJob.mockRejectedValue(new ApiError(409, 'You have already applied to this job.'))
    renderPage(<Jobs />)

    await user.click(await screen.findByRole('button', { name: 'Backend Engineer' }))
    await user.click(await screen.findByRole('button', { name: 'Apply with this resume' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('You have already applied to this job.')
    expect(screen.getByRole('button', { name: 'Apply with this resume' })).toBeEnabled()
  })

  it('asks for a resume when none is ready, and says when one is still processing', async () => {
    const user = userEvent.setup()
    api.listMyResumes.mockResolvedValue(page([makeResume({ processing_status: 'pending' })]))
    renderPage(<Jobs />)

    await user.click(await screen.findByRole('button', { name: 'Backend Engineer' }))

    expect(await screen.findByText(/still being read/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Check progress' })).toHaveAttribute('href', '/candidate/resumes')
    expect(screen.queryByRole('button', { name: 'Apply with this resume' })).not.toBeInTheDocument()
  })

  it('marks jobs already applied to, and can hide them', async () => {
    const user = userEvent.setup()
    api.listMyApplications.mockResolvedValue(page([makeApplication({ job_id: 'job-backend' })]))
    renderPage(<Jobs />)

    expect(await screen.findByText(/^Applied /)).toBeInTheDocument()

    await user.click(screen.getByRole('checkbox', { name: /Hide jobs I've applied to/ }))

    expect(screen.queryByRole('button', { name: 'Backend Engineer' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Data Analyst' })).toBeInTheDocument()
  })

  it('explains a failed load and retries', async () => {
    const user = userEvent.setup()
    api.listJobs.mockRejectedValueOnce(new ApiError(0, "Can't reach the server."))
    renderPage(<Jobs />)

    expect(await screen.findByRole('alert')).toHaveTextContent("Can't reach the server.")

    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('button', { name: 'Backend Engineer' })).toBeInTheDocument()
  })
})

describe('Applications page', () => {
  it('shows the job title, the score, and an explained breakdown on demand', async () => {
    const user = userEvent.setup()
    api.listMyApplications.mockResolvedValue(page([makeApplication()]))
    api.listJobs.mockResolvedValue(page([makeJob()]))
    renderPage(<Applications />)

    expect(await screen.findByRole('heading', { name: 'Backend Engineer' })).toBeInTheDocument()
    expect(screen.getByText('71.5')).toBeInTheDocument()
    expect(screen.queryByRole('meter', { name: 'Skills match' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'How this was scored' }))

    expect(screen.getByRole('meter', { name: 'Skills match' })).toBeInTheDocument()
    expect(screen.getByText('Python', { selector: 'mark' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Hide breakdown' })).toHaveAttribute('aria-expanded', 'true')
  })

  it('looks up a job that is missing from the list, and copes when it is gone', async () => {
    api.listMyApplications.mockResolvedValue(
      page([makeApplication({ id: 'a1', job_id: 'closed-job' }), makeApplication({ id: 'a2', job_id: 'deleted-job' })]),
    )
    api.listJobs.mockResolvedValue(page([]))
    api.getJob.mockImplementation(async (id: string) => {
      if (id === 'closed-job') return makeJob({ id, title: 'Closed Role', status: 'closed' })
      throw new ApiError(404, "We couldn't find that.")
    })
    renderPage(<Applications />)

    expect(await screen.findByRole('heading', { name: 'Closed Role' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'This job is no longer available' })).toBeInTheDocument()
  })

  it('lists the newest application first and handles one without a score', async () => {
    api.listMyApplications.mockResolvedValue(
      page([
        makeApplication({ id: 'old', job_id: 'j-old', created_at: '2026-01-01T00:00:00Z' }),
        makeApplication({ id: 'new', job_id: 'j-new', created_at: '2026-03-01T00:00:00Z', score: null }),
      ]),
    )
    api.listJobs.mockResolvedValue(page([makeJob({ id: 'j-old', title: 'Older Job' }), makeJob({ id: 'j-new', title: 'Newer Job' })]))
    renderPage(<Applications />)

    const headings = await screen.findAllByRole('heading', { level: 2 })
    expect(headings.map((heading) => heading.textContent)).toEqual(['Newer Job', 'Older Job'])
    expect(screen.getByText('No score yet')).toBeInTheDocument()
  })

  it('invites you to browse jobs when there are no applications', async () => {
    renderPage(<Applications />)

    expect(await screen.findByText('No applications yet')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Browse jobs' })).toHaveAttribute('href', '/candidate/jobs')
  })
})

describe('Resumes page', () => {
  it('keeps refreshing while a resume is processing, then shows it as ready', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    api.listMyResumes
      .mockResolvedValueOnce(page([makeResume({ processing_status: 'pending' })]))
      .mockResolvedValue(page([makeResume({ processing_status: 'completed' })]))
    renderPage(<Resumes />)

    expect(await screen.findByText('Processing')).toBeInTheDocument()
    expect(screen.getByText(/page updates by itself/)).toBeInTheDocument()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(3100)
    })

    expect(await screen.findByText('Ready')).toBeInTheDocument()
    expect(screen.queryByText('Processing')).not.toBeInTheDocument()
    const calls = api.listMyResumes.mock.calls.length
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10_000)
    })
    expect(api.listMyResumes.mock.calls.length).toBe(calls) // nothing pending any more: polling stopped
  })

  it('explains a file that could not be read', async () => {
    api.listMyResumes.mockResolvedValue(page([makeResume({ processing_status: 'failed' })]))
    renderPage(<Resumes />)

    expect(await screen.findByText("Couldn't read this file")).toBeInTheDocument()
    expect(screen.getByText(/text-based PDF or DOCX/)).toBeInTheDocument()
  })

  it('shows what was found in a ready resume when you open its details', async () => {
    const user = userEvent.setup()
    api.listMyResumes.mockResolvedValue(page([makeResume()]))
    api.getResume.mockResolvedValue(makeResumeDetail({ extracted_skills: ['python', 'sql'], years_experience: 5, education_level: 'master' }))
    renderPage(<Resumes />)

    await user.click(await screen.findByRole('button', { name: 'Details' }))

    expect(await screen.findByText('5 years')).toBeInTheDocument()
    expect(screen.getByText('Master')).toBeInTheDocument()
    expect(screen.getByText('python')).toBeInTheDocument()
    expect(screen.getByText('sql')).toBeInTheDocument()
  })

  it('welcomes you with an empty state', async () => {
    renderPage(<Resumes />)

    expect(await screen.findByText('No resumes yet')).toBeInTheDocument()
  })
})

describe('Overview page', () => {
  it('points a new candidate at the upload', async () => {
    renderPage(<Overview />)

    expect(await screen.findByRole('heading', { name: 'Welcome, Cara' })).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Upload a resume' })).toHaveAttribute('href', '/candidate/resumes')
  })

  it('points a candidate with a ready resume at the jobs, then at their applications', async () => {
    api.listMyResumes.mockResolvedValue(page([makeResume()]))
    const { unmount } = renderPage(<Overview />)

    expect(await screen.findByRole('link', { name: 'Browse jobs' })).toHaveAttribute('href', '/candidate/jobs')
    expect(screen.getByText('1 uploaded · 1 ready')).toBeInTheDocument()
    unmount()

    api.listMyApplications.mockResolvedValue(page([makeApplication()]))
    renderPage(<Overview />)

    expect(await screen.findByRole('link', { name: 'View applications' })).toBeInTheDocument()
    expect(screen.getByText('1 submitted')).toBeInTheDocument()
  })

  it('says a resume is being read while one is processing', async () => {
    api.listMyResumes.mockResolvedValue(page([makeResume({ processing_status: 'pending' })]))
    renderPage(<Overview />)

    expect(await screen.findByRole('link', { name: 'Check progress' })).toBeInTheDocument()
    expect(screen.getByText('1 uploaded · 0 ready · 1 processing')).toBeInTheDocument()
  })
})
