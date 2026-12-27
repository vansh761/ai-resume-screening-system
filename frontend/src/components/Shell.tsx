import { Link, NavLink, Outlet } from 'react-router'
import { useAuth } from '../auth/auth-context'
import { homePathFor } from '../auth/paths'
import { Button } from './ui'
import { ThemeToggle } from './ThemeToggle'

const CANDIDATE_NAV = [
  { to: '/candidate', label: 'Overview', end: true },
  { to: '/candidate/jobs', label: 'Jobs', end: false },
  { to: '/candidate/resumes', label: 'My resumes', end: false },
  { to: '/candidate/applications', label: 'My applications', end: false },
]

export function Shell() {
  const { state, logout, retry } = useAuth()
  const signedIn = state.status === 'signedIn' ? state.user : null
  const nav = signedIn?.role === 'candidate' ? CANDIDATE_NAV : []

  return (
    <div className="min-h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:bg-sheet focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="border-t-[3px] border-b border-t-ink border-b-rule bg-sheet">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-3">
          <Link to={signedIn ? homePathFor(signedIn.role) : '/login'} className="font-display text-xl">
            Resume Screening
          </Link>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
            {signedIn ? (
              <p className="text-sm">
                <span className="font-medium">{signedIn.full_name}</span>
                <span className="text-muted"> · {signedIn.role === 'recruiter' ? 'Recruiter' : 'Candidate'}</span>
              </p>
            ) : null}
            <ThemeToggle />
            {signedIn ? (
              <Button variant="quiet" type="button" onClick={logout}>
                Sign out
              </Button>
            ) : null}
          </div>
        </div>
        {nav.length > 0 ? (
          <nav aria-label="Main" className="mx-auto max-w-5xl px-4">
            <ul className="-mb-px flex flex-wrap gap-x-6">
              {nav.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      `block border-b-2 py-2 text-sm ${isActive ? 'border-ink font-medium' : 'border-transparent text-muted hover:text-ink'}`
                    }
                  >
                    {item.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        ) : null}
      </header>
      <main id="main" className="mx-auto max-w-5xl px-4 py-8">
        {state.status === 'loading' ? <p role="status">Checking your session…</p> : null}
        {state.status === 'unavailable' ? (
          <div role="alert" className="space-y-3">
            <p>{state.message}</p>
            <Button type="button" onClick={retry}>
              Try again
            </Button>
          </div>
        ) : null}
        {state.status === 'signedIn' || state.status === 'signedOut' ? <Outlet /> : null}
      </main>
    </div>
  )
}
