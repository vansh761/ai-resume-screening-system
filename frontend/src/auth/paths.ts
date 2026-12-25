import { isRecord } from '../lib/guards'
import type { Role } from '../api/types'

export function homePathFor(role: Role): string {
  return role === 'recruiter' ? '/recruiter' : '/candidate'
}

/**
 * Where to go after signing in: the page the user was sent away from, but only if it
 * belongs to their own area (a recruiter bounced from /candidate must not land there).
 * Requiring the role's own prefix also rules out redirects to other sites.
 */
export function destinationAfterSignIn(locationState: unknown, role: Role): string {
  const home = homePathFor(role)
  if (isRecord(locationState) && isRecord(locationState.from)) {
    const { pathname, search } = locationState.from
    if (typeof pathname === 'string' && (pathname === home || pathname.startsWith(`${home}/`))) {
      return pathname + (typeof search === 'string' ? search : '')
    }
  }
  return home
}
