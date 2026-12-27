import { useCallback, useId, useState } from 'react'
import { Link } from 'react-router'
import { ApiError } from '../../api/client'
import { applyToJob, getResume } from '../../api/resources'
import type { Application, Job, Resume, ResumeDetail } from '../../api/types'
import { buttonClass } from '../../components/button-styles'
import { useToast } from '../../components/toast-context'
import {
  Button,
  EmptyState,
  ErrorNotice,
  MatchedSkill,
  MissingSkill,
  PageHeader,
  ScoreBar,
  Sheet,
  SkillChip,
  SkillGroup,
  Skeleton,
} from '../../components/ui'
import { useLoad } from '../../hooks/useLoad'
import { formatDate, humanize, newestFirst } from '../../lib/format'
import { filterJobs } from '../../lib/jobs'
import { previewSkills } from '../../lib/scoring'
import { loadApplications, loadJobs, loadResumes } from './loaders'

interface ApplyPanelProps {
  job: Job
  readyResumes: Resume[]
  processingCount: number
  resumesError: string | null
  application: Application | undefined
  onApplied: (application: Application) => void
}

function ApplyPanel({ job, readyResumes, processingCount, resumesError, application, onApplied }: ApplyPanelProps) {
  const toast = useToast()
  const [chosen, setChosen] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const groupName = useId()

  // The user's choice if it is still a ready resume, otherwise the newest ready one.
  const selectedId = readyResumes.some((resume) => resume.id === chosen) ? chosen : (readyResumes[0]?.id ?? '')
  const detailLoader = useCallback(
    (signal: AbortSignal): Promise<ResumeDetail | null> => (selectedId ? getResume(selectedId, signal) : Promise.resolve(null)),
    [selectedId],
  )
  const detail = useLoad(detailLoader)
  const current = detail.data && detail.data.id === selectedId ? detail.data : null

  if (application) {
    return (
      <div className="border-t border-rule pt-4">
        <p className="font-medium text-done">You applied on {formatDate(application.created_at)}.</p>
        {application.score ? (
          <div className="mt-3 max-w-md">
            <p className="mb-1 text-sm text-muted">Your match score</p>
            <ScoreBar value={application.score.overall_score} label="Overall match score" />
          </div>
        ) : null}
        <Link to="/candidate/applications" className={`${buttonClass('quiet')} mt-4`}>
          See how it was scored
        </Link>
      </div>
    )
  }

  if (resumesError) {
    return <ErrorNotice>{resumesError}</ErrorNotice>
  }

  if (readyResumes.length === 0) {
    return (
      <div className="border-t border-rule pt-4">
        <p>
          {processingCount > 0
            ? 'Your resume is still being read. You can apply as soon as it is ready.'
            : 'You need a resume that has been read before you can apply.'}
        </p>
        <Link to="/candidate/resumes" className={`${buttonClass('quiet')} mt-3`}>
          {processingCount > 0 ? 'Check progress' : 'Upload a resume'}
        </Link>
      </div>
    )
  }

  async function submit() {
    setBusy(true)
    setProblem(null)
    try {
      const created = await applyToJob(job.id, selectedId)
      onApplied(created)
      toast.notify(`Applied to ${job.title}.`)
    } catch (caught) {
      setProblem(caught instanceof ApiError ? caught.message : 'Could not submit your application. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  const preview = current && job.required_skills.length > 0 ? previewSkills(current.extracted_skills, job.required_skills) : null

  return (
    <div className="space-y-4 border-t border-rule pt-4">
      <fieldset>
        <legend className="text-sm font-medium">Apply with</legend>
        <div className="mt-2 space-y-2">
          {readyResumes.map((resume) => (
            <label key={resume.id} className="flex items-center gap-2">
              <input
                type="radio"
                name={groupName}
                value={resume.id}
                checked={resume.id === selectedId}
                onChange={() => setChosen(resume.id)}
              />
              <span>{resume.original_filename}</span>
              <span className="text-sm text-muted">uploaded {formatDate(resume.created_at)}</span>
            </label>
          ))}
        </div>
      </fieldset>
      {preview ? (
        <div className="space-y-3">
          <p className="text-sm text-muted">
            A quick preview from the skills found in this resume. Your official score is calculated when you apply.
          </p>
          <SkillGroup label="Required skills this resume has">
            {preview.matched.length > 0 ? preview.matched.map((name) => <MatchedSkill key={name} name={name} />) : <span className="text-sm text-muted">None</span>}
          </SkillGroup>
          {preview.missing.length > 0 ? (
            <SkillGroup label="Required skills not found">
              {preview.missing.map((name) => (
                <MissingSkill key={name} name={name} />
              ))}
            </SkillGroup>
          ) : null}
        </div>
      ) : null}
      {problem ? <ErrorNotice>{problem}</ErrorNotice> : null}
      <Button type="button" disabled={busy || !selectedId} onClick={submit}>
        {busy ? 'Applying…' : 'Apply with this resume'}
      </Button>
    </div>
  )
}

interface JobRowProps extends Omit<ApplyPanelProps, 'job'> {
  job: Job
}

function JobRow({ job, ...panel }: JobRowProps) {
  const [open, setOpen] = useState(false)
  const panelId = useId()
  const meta = [job.department, job.location, job.min_experience_years > 0 ? `${job.min_experience_years}+ years` : null].filter(Boolean)

  return (
    <li className="py-4">
      <h2 className="font-display text-xl">
        <button
          type="button"
          aria-expanded={open}
          aria-controls={open ? panelId : undefined}
          onClick={() => setOpen((value) => !value)}
          className="text-left hover:underline"
        >
          {job.title}
        </button>
      </h2>
      <p className="text-sm text-muted">{meta.length > 0 ? meta.join(' · ') : 'No further details'}</p>
      {panel.application ? <p className="mt-1 text-sm font-medium text-done">Applied {formatDate(panel.application.created_at)}</p> : null}
      {open ? (
        <div id={panelId} className="mt-4 space-y-5">
          <p className="max-w-prose whitespace-pre-line">{job.description}</p>
          {job.min_education_level ? <p className="text-sm">Education: {humanize(job.min_education_level)} or higher</p> : null}
          {job.required_skills.length > 0 ? (
            <SkillGroup label="Required skills">
              {job.required_skills.map((name) => (
                <SkillChip key={name} name={name} />
              ))}
            </SkillGroup>
          ) : null}
          {job.preferred_skills.length > 0 ? (
            <SkillGroup label="Nice to have">
              {job.preferred_skills.map((name) => (
                <SkillChip key={name} name={name} />
              ))}
            </SkillGroup>
          ) : null}
          <ApplyPanel job={job} {...panel} />
        </div>
      ) : null}
    </li>
  )
}

export function Jobs() {
  const jobs = useLoad(loadJobs)
  const resumes = useLoad(loadResumes)
  const applications = useLoad(loadApplications)
  const [query, setQuery] = useState('')
  const [hideApplied, setHideApplied] = useState(false)

  const appliedByJob = new Map((applications.data?.items ?? []).map((application) => [application.job_id, application] as const))
  const readyResumes = newestFirst((resumes.data?.items ?? []).filter((resume) => resume.processing_status === 'completed'))
  const processingCount = (resumes.data?.items ?? []).filter((resume) => resume.processing_status === 'pending').length
  const openJobs = newestFirst(jobs.data?.items ?? []).filter((job) => job.status === 'open')
  const visible = filterJobs(openJobs, query).filter((job) => !(hideApplied && appliedByJob.has(job.id)))

  function handleApplied(application: Application) {
    applications.setData((current) =>
      current && { ...current, total: current.total + 1, items: [application, ...current.items] },
    )
  }

  return (
    <>
      <PageHeader title="Jobs">Open positions. Search narrows the list instantly; open a job to see how your resume compares.</PageHeader>
      {jobs.error ? (
        <ErrorNotice>
          {jobs.error}{' '}
          <button type="button" className="underline" onClick={jobs.reload}>
            Try again
          </button>
        </ErrorNotice>
      ) : null}
      {jobs.loading && jobs.data === null ? (
        <div className="space-y-3" aria-label="Loading">
          <Skeleton className="h-16" />
          <Skeleton className="h-16" />
          <Skeleton className="h-16" />
        </div>
      ) : null}
      {jobs.data !== null ? (
        <>
          <div className="mb-4 flex flex-wrap items-center gap-x-6 gap-y-3">
            <input
              type="search"
              aria-label="Search jobs"
              placeholder="Search by title, skill or place"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className="w-full max-w-sm rounded border border-edge bg-sheet px-3 py-2 text-base"
            />
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={hideApplied} onChange={(event) => setHideApplied(event.target.checked)} />
              Hide jobs I've applied to
            </label>
          </div>
          <p aria-live="polite" className="mb-2 text-sm text-muted">
            Showing {visible.length} of {openJobs.length} open {openJobs.length === 1 ? 'job' : 'jobs'}
            {jobs.data.total > jobs.data.items.length ? ` (the first ${jobs.data.items.length} are loaded)` : ''}
          </p>
          <Sheet className="px-6">
            {visible.length === 0 ? (
              <EmptyState title={openJobs.length === 0 ? 'No open jobs right now' : 'No jobs match that search'}>
                {openJobs.length === 0 ? 'Check back soon.' : 'Try fewer or different words.'}
              </EmptyState>
            ) : (
              <ul className="divide-y divide-rule">
                {visible.map((job) => (
                  <JobRow
                    key={job.id}
                    job={job}
                    readyResumes={readyResumes}
                    processingCount={processingCount}
                    resumesError={resumes.error}
                    application={appliedByJob.get(job.id)}
                    onApplied={handleApplied}
                  />
                ))}
              </ul>
            )}
          </Sheet>
        </>
      ) : null}
    </>
  )
}
