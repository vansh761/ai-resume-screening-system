import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it } from 'vitest'
import type { User } from '../api/types'
import type { AuthState } from './auth-context'
import { RedirectIfSignedIn, RequireRole, RootRedirect } from './RequireRole'
import { authValue } from '../test/auth-value'
import { WithAuth } from '../test/WithAuth'

const candidate: User = { id: '1', email: 'cara@example.com', full_name: 'Cara', role: 'candidate' }
const recruiter: User = { id: '2', email: 'rex@example.com', full_name: 'Rex', role: 'recruiter' }

function renderAt(path: string, state: AuthState) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <WithAuth value={authValue(state)}>
        <Routes>
          <Route path="/" element={<RootRedirect />} />
          <Route element={<RedirectIfSignedIn />}>
            <Route path="/login" element={<p>login page</p>} />
          </Route>
          <Route element={<RequireRole role="candidate" />}>
            <Route path="/candidate" element={<p>candidate area</p>} />
          </Route>
          <Route element={<RequireRole role="recruiter" />}>
            <Route path="/recruiter" element={<p>recruiter area</p>} />
          </Route>
        </Routes>
      </WithAuth>
    </MemoryRouter>,
  )
}

describe('route guards', () => {
  it('sends a signed-out visitor to the login page', () => {
    renderAt('/candidate', { status: 'signedOut' })
    expect(screen.getByText('login page')).toBeInTheDocument()
  })

  it('lets a candidate into the candidate area', () => {
    renderAt('/candidate', { status: 'signedIn', user: candidate })
    expect(screen.getByText('candidate area')).toBeInTheDocument()
  })

  it("sends a candidate who opens the recruiter area back to their own", () => {
    renderAt('/recruiter', { status: 'signedIn', user: candidate })
    expect(screen.getByText('candidate area')).toBeInTheDocument()
    expect(screen.queryByText('recruiter area')).not.toBeInTheDocument()
  })

  it("sends a recruiter who opens the candidate area back to their own", () => {
    renderAt('/candidate', { status: 'signedIn', user: recruiter })
    expect(screen.getByText('recruiter area')).toBeInTheDocument()
  })

  it('shows nothing protected while the session is still being checked', () => {
    renderAt('/candidate', { status: 'loading' })
    expect(screen.queryByText('candidate area')).not.toBeInTheDocument()
    expect(screen.queryByText('login page')).not.toBeInTheDocument()
  })

  it('does not show the login page to someone already signed in', () => {
    renderAt('/login', { status: 'signedIn', user: recruiter })
    expect(screen.getByText('recruiter area')).toBeInTheDocument()
  })

  it('routes "/" by role', () => {
    renderAt('/', { status: 'signedIn', user: candidate })
    expect(screen.getByText('candidate area')).toBeInTheDocument()
  })
})
