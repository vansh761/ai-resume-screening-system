import { createContext, useContext } from 'react'
import type { SignupInput, User } from '../api/types'

export type AuthState =
  | { status: 'loading' }
  | { status: 'signedOut' }
  | { status: 'unavailable'; message: string }
  | { status: 'signedIn'; user: User }

export interface AuthContextValue {
  state: AuthState
  login: (email: string, password: string) => Promise<User>
  signup: (input: SignupInput) => Promise<User>
  logout: () => void
  retry: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (value === null) throw new Error('useAuth must be used inside <AuthProvider>')
  return value
}

/** For pages behind a RequireRole guard, where a signed-in user is guaranteed. */
export function useSignedInUser(): User {
  const { state } = useAuth()
  if (state.status !== 'signedIn') throw new Error('useSignedInUser must be used on a page behind RequireRole')
  return state.user
}
