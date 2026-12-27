import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { uploadResume } from '../api/resources'
import { makeApplication, makeResumeDetail, makeScore } from '../test/fixtures'
import { ScoreBreakdown } from './ScoreBreakdown'
import { ThemeToggle } from './ThemeToggle'
import { ToastProvider } from './ToastProvider'
import { UploadZone } from './UploadZone'

vi.mock('../api/resources', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../api/resources')>()),
  uploadResume: vi.fn(),
}))

const upload = vi.mocked(uploadResume)

function pdf(name = 'cv.pdf', size = 2048) {
  return new File([new Uint8Array(size)], name, { type: 'application/pdf' })
}

function setup(onUploaded = vi.fn()) {
  render(
    <ToastProvider>
      <UploadZone onUploaded={onUploaded} />
    </ToastProvider>,
  )
  return { onUploaded, user: userEvent.setup({ applyAccept: false }) }
}

describe('UploadZone', () => {
  // Braces matter: a function returned from beforeEach is run as cleanup, and mockReset() returns the mock.
  beforeEach(() => {
    upload.mockReset()
  })

  it('refuses a file of the wrong type without calling the server', async () => {
    const { user, onUploaded } = setup()

    await user.upload(screen.getByLabelText(/drop your resume/i), new File(['x'], 'notes.txt', { type: 'text/plain' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Only PDF and DOCX files are accepted.')
    expect(upload).not.toHaveBeenCalled()
    expect(onUploaded).not.toHaveBeenCalled()
  })

  it('uploads a valid file, reports it, and announces it', async () => {
    const created = makeResumeDetail({ processing_status: 'pending' })
    upload.mockResolvedValue(created)
    const { user, onUploaded } = setup()
    const file = pdf()

    await user.upload(screen.getByLabelText(/drop your resume/i), file)

    await waitFor(() => expect(onUploaded).toHaveBeenCalledWith(created))
    expect(upload).toHaveBeenCalledWith(file)
    expect(screen.getByRole('status')).toHaveTextContent("Uploaded cv.pdf. We're reading it now.")
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it("shows the server's reason when the upload is rejected", async () => {
    upload.mockRejectedValue(new ApiError(429, 'Too many requests. Try again in 30 seconds.'))
    const { user } = setup()

    await user.upload(screen.getByLabelText(/drop your resume/i), pdf())

    expect(await screen.findByRole('alert')).toHaveTextContent('Try again in 30 seconds')
  })

  it('accepts a file dropped on the zone', async () => {
    upload.mockResolvedValue(makeResumeDetail())
    const { onUploaded } = setup()
    const zone = screen.getByLabelText(/drop your resume/i).closest('label') as HTMLElement

    fireEvent.dragOver(zone)
    expect(zone).toHaveAttribute('data-dragging', 'true')
    fireEvent.drop(zone, { dataTransfer: { files: [pdf('dropped.pdf')] } })

    await waitFor(() => expect(onUploaded).toHaveBeenCalled())
    expect(zone).toHaveAttribute('data-dragging', 'false')
  })

  it('asks for one file at a time', async () => {
    setup()
    const zone = screen.getByLabelText(/drop your resume/i).closest('label') as HTMLElement

    fireEvent.drop(zone, { dataTransfer: { files: [pdf('a.pdf'), pdf('b.pdf')] } })

    expect(await screen.findByRole('alert')).toHaveTextContent('one file at a time')
    expect(upload).not.toHaveBeenCalled()
  })
})

describe('ScoreBreakdown', () => {
  it('shows all eight factors, the marker for found skills and the red pen for missing ones', () => {
    render(<ScoreBreakdown score={makeScore()} />)

    for (const label of ['Skills match', 'Relevance', 'Experience', 'Education', 'Readability', 'Resume quality', 'Certifications', 'Projects']) {
      expect(screen.getByRole('meter', { name: label })).toBeInTheDocument()
    }
    expect(screen.getByRole('meter', { name: 'Skills match' })).toHaveAttribute('aria-valuenow', '50')
    expect(screen.getByText('Python', { selector: 'mark' })).toBeInTheDocument()
    expect(screen.getByText('Docker', { selector: 'mark' })).toBeInTheDocument()
    expect(screen.getByText(/Kubernetes/)).toHaveTextContent('Kubernetes (not found)')
    expect(screen.getByText('Your resume shows 5 years of experience; the job asks for 3.')).toBeInTheDocument()
  })

  it('says so when nothing required is missing', () => {
    const explanation = { skills_match: { matched_required_skills: ['Python'], matched_preferred_skills: [], missing_required_skills: [] } }
    render(<ScoreBreakdown score={makeScore({ explanation })} />)

    expect(screen.getByText('Your resume covers every required skill.')).toBeInTheDocument()
    expect(screen.queryByText('Preferred skills found')).not.toBeInTheDocument()
  })

  it('still shows the factor bars when the explanation has no skills block', () => {
    render(<ScoreBreakdown score={makeScore({ explanation: {} })} />)

    expect(screen.getAllByRole('meter')).toHaveLength(8)
    expect(screen.queryByText('Required skills found')).not.toBeInTheDocument()
  })

  it('is built from an application the way the page builds it', () => {
    expect(makeApplication().score?.overall_score).toBe(71.5)
  })
})

describe('ThemeToggle', () => {
  afterEach(() => {
    document.documentElement.classList.remove('dark')
    localStorage.clear()
  })

  it('switches the theme, remembers the choice and reports its state', async () => {
    const user = userEvent.setup()
    render(<ThemeToggle />)
    const toggle = screen.getByRole('switch', { name: 'Dark mode' })
    expect(toggle).toHaveAttribute('aria-checked', 'false')

    await user.click(toggle)

    expect(toggle).toHaveAttribute('aria-checked', 'true')
    expect(document.documentElement).toHaveClass('dark')
    expect(localStorage.getItem('theme')).toBe('dark')

    await user.click(toggle)

    expect(document.documentElement).not.toHaveClass('dark')
    expect(localStorage.getItem('theme')).toBe('light')
  })
})
