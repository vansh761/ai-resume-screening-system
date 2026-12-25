import { useSignedInUser } from '../auth/auth-context'
import { Sheet } from '../components/ui'

function AccountDetails() {
  const user = useSignedInUser()
  return (
    <dl className="mt-6 divide-y divide-rule border-y border-rule">
      <div className="flex justify-between gap-4 py-3">
        <dt className="text-muted">Email</dt>
        <dd className="break-words text-right">{user.email}</dd>
      </div>
      <div className="flex justify-between gap-4 py-3">
        <dt className="text-muted">Account type</dt>
        <dd>{user.role === 'recruiter' ? 'Recruiter' : 'Candidate'}</dd>
      </div>
    </dl>
  )
}

export function CandidateHome() {
  const user = useSignedInUser()
  return (
    <Sheet className="p-6">
      <h1 className="font-display text-3xl">Welcome, {user.full_name}</h1>
      <p className="mt-2 max-w-prose text-muted">
        Your account is ready. Resume upload, job browsing and applications are the next screens to be built.
      </p>
      <AccountDetails />
    </Sheet>
  )
}

export function RecruiterHome() {
  const user = useSignedInUser()
  return (
    <Sheet className="p-6">
      <h1 className="font-display text-3xl">Welcome, {user.full_name}</h1>
      <p className="mt-2 max-w-prose text-muted">
        Your account is ready. The dashboard, ranked applicants and exports come in the recruiter milestone.
      </p>
      <AccountDetails />
    </Sheet>
  )
}
