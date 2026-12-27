import { useSignedInUser } from '../auth/auth-context'
import { PageHeader, Sheet } from '../components/ui'

export function RecruiterHome() {
  const user = useSignedInUser()
  return (
    <>
      <PageHeader title={`Welcome, ${user.full_name}`}>
        Your account is ready. The dashboard, ranked applicants and exports come in the recruiter milestone.
      </PageHeader>
      <Sheet className="px-6">
        <dl className="divide-y divide-rule">
          <div className="flex justify-between gap-4 py-3">
            <dt className="text-muted">Email</dt>
            <dd className="break-words text-right">{user.email}</dd>
          </div>
          <div className="flex justify-between gap-4 py-3">
            <dt className="text-muted">Account type</dt>
            <dd>Recruiter</dd>
          </div>
        </dl>
      </Sheet>
    </>
  )
}
