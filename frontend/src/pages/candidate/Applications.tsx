import { useId, useState } from 'react'
import { Link } from 'react-router'
import { getJob, listJobs, listMyApplications, MAX_PAGE } from '../../api/resources'
import type { Application, ApplicationStatus, Job } from '../../api/types'
import { buttonClass } from '../../components/button-styles'
import { ScoreBreakdown } from '../../components/ScoreBreakdown'
import { Button, EmptyState, ErrorNotice, PageHeader, ScoreBar, Sheet, Skeleton } from '../../components/ui'
import { useLoad } from '../../hooks/useLoad'
import { formatDate, humanize, newestFirst } from '../../lib/format'

interface Loaded {
  applications: Application[]
  jobsById: Map<string, Job>
}

/** Applications only carry a job id, so titles come from the jobs list, plus one lookup per job it doesn't contain. */
async function loadAll(signal: AbortSignal): Promise<Loaded> {
  const [applicationPage, jobPage] = await Promise.all([listMyApplications(MAX_PAGE, signal), listJobs(MAX_PAGE, signal)])
  const jobsById = new Map(jobPage.items.map((job) => [job.id, job] as const))
  const missing = [...new Set(applicationPage.items.map((application) => application.job_id))].filter((id) => !jobsById.has(id))
  const lookups = await Promise.allSettled(missing.map((id) => getJob(id, signal)))
  for (const lookup of lookups) {
    if (lookup.status === 'fulfilled') jobsById.set(lookup.value.id, lookup.value)
  }
  return { applications: newestFirst(applicationPage.items), jobsById }
}

const STATUS_COLOR: Partial<Record<ApplicationStatus, string>> = {
  shortlisted: 'text-done',
  hired: 'text-done',
  rejected: 'text-redpen',
}

function ApplicationRow({ application, job }: { application: Application; job: Job | undefined }) {
  const [open, setOpen] = useState(false)
  const panelId = useId()
  const score = application.score

  return (
    <li className="py-5">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <div className="min-w-0">
          <h2 className="font-display text-xl">{job ? job.title : 'This job is no longer available'}</h2>
          <p className="text-sm text-muted">
            Applied {formatDate(application.created_at)} ·{' '}
            <span className={`font-medium ${STATUS_COLOR[application.status] ?? 'text-ink'}`}>{humanize(application.status)}</span>
          </p>
        </div>
        {score ? (
          <p className="text-right">
            <span className="font-display text-3xl tabular-nums">{score.overall_score.toFixed(1)}</span>
            <span className="block text-sm text-muted">out of 100</span>
          </p>
        ) : (
          <p className="text-sm text-muted">No score yet</p>
        )}
      </div>
      {score ? (
        <>
          <div className="mt-3">
            <ScoreBar value={score.overall_score} label="Overall match score" showValue={false} />
          </div>
          <div className="mt-3">
            <Button variant="quiet" type="button" aria-expanded={open} aria-controls={open ? panelId : undefined} onClick={() => setOpen((value) => !value)}>
              {open ? 'Hide breakdown' : 'How this was scored'}
            </Button>
          </div>
          {open ? (
            <div id={panelId}>
              <ScoreBreakdown score={score} />
            </div>
          ) : null}
        </>
      ) : null}
    </li>
  )
}

export function Applications() {
  const { data, error, loading, reload } = useLoad(loadAll)

  return (
    <>
      <PageHeader title="My applications">
        Every score is explained: open one to see how each factor contributed and which skills were found.
      </PageHeader>
      {error ? (
        <ErrorNotice>
          {error}{' '}
          <button type="button" className="underline" onClick={reload}>
            Try again
          </button>
        </ErrorNotice>
      ) : null}
      {loading && data === null ? (
        <div className="space-y-3" aria-label="Loading">
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
      ) : null}
      {data !== null ? (
        <Sheet className="px-6">
          {data.applications.length === 0 ? (
            <EmptyState title="No applications yet">
              <p>Find a job you like and apply with a resume.</p>
              <Link to="/candidate/jobs" className={`${buttonClass('primary')} mt-4`}>
                Browse jobs
              </Link>
            </EmptyState>
          ) : (
            <ul className="divide-y divide-rule">
              {data.applications.map((application) => (
                <ApplicationRow key={application.id} application={application} job={data.jobsById.get(application.job_id)} />
              ))}
            </ul>
          )}
        </Sheet>
      ) : null}
    </>
  )
}
