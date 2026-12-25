import type { ReactNode } from 'react'
import { AuthContext } from '../auth/auth-context'
import type { AuthContextValue } from '../auth/auth-context'

export function WithAuth({ value, children }: { value: AuthContextValue; children: ReactNode }) {
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
