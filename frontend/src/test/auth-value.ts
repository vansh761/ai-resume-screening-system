import { vi } from 'vitest'
import type { AuthContextValue, AuthState } from '../auth/auth-context'

export function authValue(state: AuthState, overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  return { state, login: vi.fn(), signup: vi.fn(), logout: vi.fn(), retry: vi.fn(), ...overrides }
}
