import { clearToken, getToken } from '../auth/token'
import { isRecord } from '../lib/guards'

const BASE = '/api/v1'

export class ApiError extends Error {
  /** HTTP status, or 0 when the server could not be reached or answered with something unreadable. */
  readonly status: number
  readonly retryAfterSeconds: number | null
  /** Validation messages keyed by field name (HTTP 422). */
  readonly fieldErrors: Record<string, string>

  constructor(
    status: number,
    message: string,
    extra: { retryAfterSeconds?: number | null; fieldErrors?: Record<string, string> } = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.retryAfterSeconds = extra.retryAfterSeconds ?? null
    this.fieldErrors = extra.fieldErrors ?? {}
  }
}

let onUnauthorized: (() => void) | null = null

/** The auth provider registers itself here, so an expired token signs the user out everywhere. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler
}

const FALLBACK_MESSAGES: Partial<Record<number, string>> = {
  403: "You don't have access to that.",
  404: "We couldn't find that.",
  409: 'That conflicts with the current state. Refresh the page and try again.',
  413: 'That file is too large.',
  429: 'Too many requests. Please wait a moment and try again.',
  503: 'This feature is temporarily unavailable. Please try again soon.',
}

/** Turns an error response into a readable message plus per-field validation messages. */
export function describeFailure(
  status: number,
  body: unknown,
  context: { sentToken: boolean },
): { message: string; fieldErrors: Record<string, string> } {
  const detail = isRecord(body) ? body.detail : undefined
  const fieldErrors: Record<string, string> = {}
  let serverMessage: string | null = null

  if (typeof detail === 'string' && detail.trim() !== '') {
    serverMessage = detail.trim()
  } else if (Array.isArray(detail)) {
    for (const item of detail as unknown[]) {
      if (!isRecord(item)) continue
      const text = typeof item.msg === 'string' ? item.msg : 'Invalid value'
      // loc looks like ["body", "email"]: drop the first part, which names where the value came from.
      const field = Array.isArray(item.loc) ? (item.loc as unknown[]).slice(1).join('.') : ''
      fieldErrors[field || 'form'] ??= text
    }
  }

  if (status === 401) {
    return context.sentToken
      ? { message: 'Your session has expired. Please sign in again.', fieldErrors }
      : { message: serverMessage ?? 'Incorrect email or password.', fieldErrors }
  }
  if (status === 422 && Object.keys(fieldErrors).length > 0) {
    return { message: 'Please check the highlighted fields.', fieldErrors }
  }
  const message =
    serverMessage ??
    FALLBACK_MESSAGES[status] ??
    (status >= 500
      ? `The server had a problem (error ${status}). If it has just started, wait a minute and try again.`
      : `The request failed (error ${status}).`)
  return { message, fieldErrors }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  /** A plain object is sent as JSON; FormData is sent as multipart. */
  body?: unknown
  /** Attach the stored token. Turn off for sign-in and sign-up. */
  auth?: boolean
  signal?: AbortSignal
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json()
  } catch {
    return null
  }
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, auth = true, signal } = options
  const headers: Record<string, string> = { Accept: 'application/json' }
  const token = auth ? getToken() : null
  if (token) headers.Authorization = `Bearer ${token}`

  let payload: BodyInit | undefined
  if (body instanceof FormData) {
    payload = body // the browser sets the multipart boundary itself
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }

  let response: Response
  try {
    response = await fetch(`${BASE}${path}`, { method, headers, body: payload, signal })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, "Can't reach the server. Check your connection and that the backend is running.")
  }

  if (response.ok) {
    if (response.status === 204) return undefined as T
    return (await readJson(response)) as T
  }

  const retryHeader = response.headers.get('Retry-After')
  const retryAfterSeconds = retryHeader !== null && /^\d+$/.test(retryHeader) ? Number(retryHeader) : null
  const { message, fieldErrors } = describeFailure(response.status, await readJson(response), {
    sentToken: token !== null,
  })

  if (response.status === 401 && token !== null) {
    clearToken()
    onUnauthorized?.()
  }
  throw new ApiError(response.status, message, { retryAfterSeconds, fieldErrors })
}
