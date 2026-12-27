import { Link } from 'react-router'
import type { ReactNode } from 'react'
import { useSignedInUser } from '../../auth/auth-context'
import { buttonClass } from '../../components/button-styles'
import { ErrorNotice, PageHeader, Sheet, Skeleton } from '../../components/ui'
import { useLoad } from '../../hooks/useLoad'
import { loadApplications, loadResumes } from './loaders'

interface Step {
  text: string
  to: string
  action: string
}

function nextStep(resumes: number, ready: number, processing: number, applications: number): Step {
  if (resumes === 0) {
    return { text: 'Upload your resume so we can read your skills and experience.', to: '/candidate/resumes', action: 'Upload a resume' }
  }
  if (ready === 0 && processing > 0) {
    return { text: 'Your resume is being read. The resumes page shows its progress and updates by itself.', to: '/candidate/resumes', action: 'Check progress' }
  }
  if (ready === 0) {
    return { text: "We couldn't read your upload. Try exporting it again as a text-based PDF or DOCX.", to: '/candidate/resumes', action: 'Upload again' }
  }
  if (applications === 0) {
    return { text: 'Your resume is ready. Pick a job and see how well you match before you apply.', to: '/candidate/jobs', action: 'Browse jobs' }
  }
  return {
    text: `You have applied to ${applications} ${applications === 1 ? 'job' : 'jobs'}. Open an application to see exactly how it was scored.`,
    to: '/candidate/applications',
    action: 'View applications',
  }
}

function SummaryRow({ to, label, children }: { to: string; label: string; children: ReactNode }) {
  return (
    <li>
      <Link to={to} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3 hover:underline">
        <span className="font-medium">{label}</span>
        <span className="text-muted">{children}</span>
      </Link>
    </li>
  )
}

export function Overview() {
  const user = useSignedInUser()
  const resumes = useLoad(loadResumes)
  const applications = useLoad(loadApplications)
  const firstName = user.full_name.split(' ')[0] || user.full_name

  const failed = resumes.error ?? applications.error
  const ready = resumes.data?.items.filter((resume) => resume.processing_status === 'completed').length ?? 0
  const processing = resumes.data?.items.filter((resume) => resume.processing_status === 'pending').length ?? 0
  const resumeCount = resumes.data?.total ?? 0
  const applicationCount = applications.data?.total ?? 0
  const loaded = resumes.data !== null && applications.data !== null
  const step = nextStep(resumeCount, ready, processing, applicationCount)

  return (
    <>
      <PageHeader title={`Welcome, ${firstName}`} />
      {failed ? (
        <ErrorNotice>
          {failed}{' '}
          <button
            type="button"
            className="underline"
            onClick={() => {
              resumes.reload()
              applications.reload()
            }}
          >
            Try again
          </button>
        </ErrorNotice>
      ) : null}
      {!loaded && !failed ? (
        <div className="space-y-3" aria-label="Loading">
          <Skeleton className="h-28" />
          <Skeleton className="h-24" />
        </div>
      ) : null}
      {loaded ? (
        <div className="space-y-6">
          <Sheet className="p-6">
            <h2 className="font-display text-xl">Your next step</h2>
            <p className="mt-2 max-w-prose">{step.text}</p>
            <Link to={step.to} className={`${buttonClass('primary')} mt-4`}>
              {step.action}
            </Link>
          </Sheet>
          <Sheet className="px-6 py-2">
            <ul className="divide-y divide-rule">
              <SummaryRow to="/candidate/resumes" label="My resumes">
                {resumeCount === 0
                  ? 'None yet'
                  : `${resumeCount} uploaded · ${ready} ready${processing > 0 ? ` · ${processing} processing` : ''}`}
              </SummaryRow>
              <SummaryRow to="/candidate/applications" label="My applications">
                {applicationCount === 0 ? 'None yet' : `${applicationCount} submitted`}
              </SummaryRow>
              <SummaryRow to="/candidate/jobs" label="Jobs">
                Browse open positions
              </SummaryRow>
            </ul>
          </Sheet>
        </div>
      ) : null}
    </>
  )
}
