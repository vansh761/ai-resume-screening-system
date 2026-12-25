import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { fetchCurrentUser, loginRequest, signupRequest } from '../api/auth'
import { ApiError, setUnauthorizedHandler } from '../api/client'
import type { SignupInput, User } from '../api/types'
import { AuthContext } from './auth-context'
import type { AuthContextValue, AuthState } from './auth-context'
import { clearToken, getToken, setToken } from './token'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(() =>
    getToken() ? { status: 'loading' } : { status: 'signedOut' },
  )
  const [attempt, setAttempt] = useState(0)

  // Restore the session after a page reload.
  useEffect(() => {
    if (!getToken()) return
    const controller = new AbortController()
    fetchCurrentUser(controller.signal)
      .then((user) => setState({ status: 'signedIn', user }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        if (error instanceof ApiError && error.status === 0) {
          setState({ status: 'unavailable', message: error.message })
          return
        }
        clearToken()
        setState({ status: 'signedOut' })
      })
    return () => controller.abort()
  }, [attempt])

  // An expired token, seen by any request, signs the user out everywhere.
  useEffect(() => {
    setUnauthorizedHandler(() => setState({ status: 'signedOut' }))
    return () => setUnauthorizedHandler(null)
  }, [])

  const completeSignIn = useCallback(async (token: string): Promise<User> => {
    setToken(token)
    try {
      const user = await fetchCurrentUser()
      setState({ status: 'signedIn', user })
      return user
    } catch (error) {
      clearToken()
      throw error
    }
  }, [])

  const login = useCallback(
    async (email: string, password: string) => completeSignIn(await loginRequest(email, password)),
    [completeSignIn],
  )
  const signup = useCallback(
    async (input: SignupInput) => completeSignIn(await signupRequest(input)),
    [completeSignIn],
  )
  const logout = useCallback(() => {
    clearToken()
    setState({ status: 'signedOut' })
  }, [])
  const retry = useCallback(() => {
    setState({ status: 'loading' })
    setAttempt((value) => value + 1)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({ state, login, signup, logout, retry }),
    [state, login, signup, logout, retry],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
