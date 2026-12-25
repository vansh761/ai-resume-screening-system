import { isRecord } from '../lib/guards'
import { ApiError, request } from './client'
import type { Role, SignupInput, User } from './types'

const UNEXPECTED = 'The server sent a response this app does not understand.'

function parseToken(data: unknown): string {
  if (isRecord(data) && typeof data.access_token === 'string' && data.access_token !== '') {
    return data.access_token
  }
  throw new ApiError(0, UNEXPECTED)
}

function isRole(value: unknown): value is Role {
  return value === 'candidate' || value === 'recruiter'
}

function parseUser(data: unknown): User {
  if (
    isRecord(data) &&
    typeof data.id === 'string' &&
    typeof data.email === 'string' &&
    typeof data.full_name === 'string' &&
    isRole(data.role)
  ) {
    return { id: data.id, email: data.email, full_name: data.full_name, role: data.role }
  }
  throw new ApiError(0, UNEXPECTED)
}

export async function loginRequest(email: string, password: string): Promise<string> {
  return parseToken(await request<unknown>('/auth/login', { method: 'POST', body: { email, password }, auth: false }))
}

export async function signupRequest(input: SignupInput): Promise<string> {
  return parseToken(await request<unknown>('/auth/signup', { method: 'POST', body: input, auth: false }))
}

export async function fetchCurrentUser(signal?: AbortSignal): Promise<User> {
  return parseUser(await request<unknown>('/users/me', { signal }))
}
