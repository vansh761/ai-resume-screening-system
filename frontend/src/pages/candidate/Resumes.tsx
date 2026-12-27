import { useCallback, useState } from 'react'
import { ApiError } from '../../api/client'
import { getResume, listMyResumes } from '../../api/resources'
import type { Resume, ResumeDetail } from '../../api/types'
import { UploadZone } from '../../components/UploadZone'
import { Button, EmptyState, ErrorNotice, PageHeader, ProcessingBadge, Sheet, SkillChip, Skeleton } from '../../components/ui'
import { useLoad } from '../../hooks/useLoad'
import { usePollWhile } from '../../hooks/usePollWhile'
import { formatDate, humanize, newestFirst } from '../../lib/format'
import { loadResumes } from './loaders'

const POLL_MS = 3000

function Details({ detail }: { detail: ResumeDetail }) {
  return (
    <dl className="mt-3 space-y-2 text-sm">
      <div className="flex gap-4">
        <dt className="w-28 shrink-0 text-muted">Experience</dt>
        <dd>{detail.years_experience === null ? 'Not found' : `${detail.years_experience} years`}</dd>
      </div>
      <div className="flex gap-4">
        <dt className="w-28 shrink-0 text-muted">Education</dt>
        <dd>{detail.education_level === null ? 'Not found' : humanize(detail.education_level)}</dd>
      </div>
      <div className="flex gap-4">
        <dt className="w-28 shrink-0 text-muted">Skills found</dt>
        <dd className="flex flex-wrap gap-2">
          {detail.extracted_skills.length === 0 ? 'None recognised' : detail.extracted_skills.map((skill) => <SkillChip key={skill} name={skill} />)}
        </dd>
      </div>
    </dl>
  )
}

function ResumeRow({ resume }: { resume: Resume }) {
  const [open, setOpen] = useState(false)
  const [detail, setDetail] = useState<ResumeDetail | null>(null)
  const [problem, setProblem] = useState<string | null>(null)

  function toggle() {
    const next = !open
    setOpen(next)
    if (next && detail === null) {
      setProblem(null)
      getResume(resume.id).then(setDetail, (caught: unknown) =>
        setProblem(caught instanceof ApiError ? caught.message : 'Could not load the details.'),
      )
    }
  }

  return (
    <li className="py-4">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="min-w-0">
          <p className="truncate font-medium">{resume.original_filename}</p>
          <p className="text-sm text-muted">
            {resume.file_type.toUpperCase()} · uploaded {formatDate(resume.created_at)}
          </p>
        </div>
        <div className="flex items-center gap-4">
          <ProcessingBadge status={resume.processing_status} />
          {resume.processing_status === 'completed' ? (
            <Button variant="quiet" type="button" aria-expanded={open} onClick={toggle}>
              {open ? 'Hide details' : 'Details'}
            </Button>
          ) : null}
        </div>
      </div>
      {resume.processing_status === 'pending' ? (
        <div className="mt-3">
          <div className="h-1 overflow-hidden bg-rule">
            <div className="h-full w-1/3 animate-slide bg-ink motion-reduce:animate-none" />
          </div>
          <p className="mt-2 text-sm text-muted">
            Reading your resume. This usually takes under a minute; the first one after a restart can take a few minutes. This
            page updates by itself.
          </p>
        </div>
      ) : null}
      {resume.processing_status === 'failed' ? (
        <p className="mt-2 text-sm">
          The file may be damaged or contain only images (for example a scan). Export it again as a text-based PDF or DOCX and
          upload it.
        </p>
      ) : null}
      {open ? (
        <div>
          {problem ? <ErrorNotice>{problem}</ErrorNotice> : null}
          {detail ? <Details detail={detail} /> : problem ? null : <Skeleton className="mt-3 h-16" />}
        </div>
      ) : null}
    </li>
  )
}

export function Resumes() {
  const { data, error, loading, reload, setData } = useLoad(loadResumes)
  const items = data ? newestFirst(data.items) : []
  const anyPending = items.some((resume) => resume.processing_status === 'pending')

  // While anything is still being read, refresh the list every few seconds.
  const refresh = useCallback(async () => {
    const page = await listMyResumes()
    setData(() => page)
  }, [setData])
  usePollWhile(anyPending, refresh, POLL_MS)

  function handleUploaded(resume: ResumeDetail) {
    setData((current) =>
      current && { ...current, total: current.total + 1, items: [resume, ...current.items.filter((item) => item.id !== resume.id)] },
    )
  }

  return (
    <>
      <PageHeader title="My resumes">
        Upload a resume and we'll read its skills, experience and education. You can then check how well you match a job
        before applying.
      </PageHeader>
      <UploadZone onUploaded={handleUploaded} />
      <div className="mt-8">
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
            <Skeleton className="h-16" />
            <Skeleton className="h-16" />
          </div>
        ) : null}
        {data !== null ? (
          <Sheet className="px-6">
            {items.length === 0 ? (
              <EmptyState title="No resumes yet">Drop a file above to get started.</EmptyState>
            ) : (
              <ul className="divide-y divide-rule">
                {items.map((resume) => (
                  <ResumeRow key={resume.id} resume={resume} />
                ))}
              </ul>
            )}
          </Sheet>
        ) : null}
      </div>
    </>
  )
}
