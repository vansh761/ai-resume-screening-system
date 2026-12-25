import { Link, Outlet } from 'react-router'
import { useAuth } from '../auth/auth-context'
import { homePathFor } from '../auth/paths'
import { Button } from './ui'
import { ThemeToggle } from './ThemeToggle'

export function Shell() {
  const { state, logout, retry } = useAuth()
  const signedIn = state.status === 'signedIn' ? state.user : null

  return (
    <div className="min-h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:bg-sheet focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="border-t-[3px] border-b border-t-ink border-b-rule bg-sheet">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-3">
          <Link to={signedIn ? homePathFor(signedIn.role) : '/login'} className="font-display text-xl">
            Resume Screening
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            {signedIn ? (
              <p className="text-sm">
                <span className="font-medium">{signedIn.full_name}</span>{' '}
                <span className="text-muted">{signedIn.role === 'recruiter' ? 'Recruiter' : 'Candidate'}</span>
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
