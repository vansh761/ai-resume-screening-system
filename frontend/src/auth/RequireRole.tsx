import { Navigate, Outlet, useLocation } from 'react-router'
import type { Role } from '../api/types'
import { useAuth } from './auth-context'
import { destinationAfterSignIn, homePathFor } from './paths'

/** Layout route: renders its children only for a signed-in user with the given role. */
export function RequireRole({ role }: { role: Role }) {
  const { state } = useAuth()
  const location = useLocation()

  if (state.status === 'signedOut') {
    return <Navigate to="/login" replace state={{ from: { pathname: location.pathname, search: location.search } }} />
  }
  if (state.status !== 'signedIn') return null // the shell shows the loading / unavailable message
  if (state.user.role !== role) return <Navigate to={homePathFor(state.user.role)} replace />
  return <Outlet />
}

/** Layout route for /login and /signup: a signed-in user has no business there. */
export function RedirectIfSignedIn() {
  const { state } = useAuth()
  const location = useLocation()

  if (state.status === 'signedIn') {
    return <Navigate to={destinationAfterSignIn(location.state, state.user.role)} replace />
  }
  if (state.status !== 'signedOut') return null
  return <Outlet />
}

/** "/": send the visitor to the right place. */
export function RootRedirect() {
  const { state } = useAuth()
  if (state.status === 'signedIn') return <Navigate to={homePathFor(state.user.role)} replace />
  if (state.status === 'signedOut') return <Navigate to="/login" replace />
  return null
}
