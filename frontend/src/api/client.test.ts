import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getToken, setToken } from '../auth/token'
import { request, setUnauthorizedHandler } from './client'

const fetchMock = vi.fn<typeof fetch>()

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  })
}

function sentHeaders(): Record<string, string> {
  return fetchMock.mock.calls[0]?.[1]?.headers as Record<string, string>
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  setUnauthorizedHandler(null)
  vi.unstubAllGlobals()
})

describe('request', () => {
  it('sends the bearer token and a JSON body', async () => {
    setToken('abc123')
    fetchMock.mockResolvedValue(jsonResponse({ ok: true }))

    await request('/jobs/', { method: 'POST', body: { title: 'Engineer' } })

    const [url, init] = fetchMock.mock.calls[0]!
    expect(url).toBe('/api/v1/jobs/')
    expect(init?.method).toBe('POST')
    expect(sentHeaders().Authorization).toBe('Bearer abc123')
    expect(sentHeaders()['Content-Type']).toBe('application/json')
    expect(init?.body).toBe(JSON.stringify({ title: 'Engineer' }))
  })

  it('leaves the token off when asked, even if one is stored', async () => {
    setToken('abc123')
    fetchMock.mockResolvedValue(jsonResponse({ access_token: 'x' }))

    await request('/auth/login', { method: 'POST', body: {}, auth: false })

    expect(sentHeaders().Authorization).toBeUndefined()
  })

  it('sends FormData without a Content-Type, so the browser can add the multipart boundary', async () => {
    fetchMock.mockResolvedValue(jsonResponse({}))
    const form = new FormData()
    form.append('file', new Blob(['x']), 'r.docx')

    await request('/resumes/upload', { method: 'POST', body: form })

    expect(sentHeaders()['Content-Type']).toBeUndefined()
    expect(fetchMock.mock.calls[0]?.[1]?.body).toBe(form)
  })

  it('returns undefined for 204 No Content', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }))
    await expect(request('/anything')).resolves.toBeUndefined()
  })
})

describe('request failures', () => {
  it('signs the user out when a request that carried a token gets 401', async () => {
    setToken('old')
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Could not validate credentials' }, 401))

    await expect(request('/users/me')).rejects.toMatchObject({
      status: 401,
      message: 'Your session has expired. Please sign in again.',
    })

    expect(handler).toHaveBeenCalledOnce()
    expect(getToken()).toBeNull()
  })

  it('keeps the server message for a 401 without a token (a wrong password) and does not sign anyone out', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Incorrect email or password' }, 401))

    await expect(request('/auth/login', { method: 'POST', body: {}, auth: false })).rejects.toMatchObject({
      status: 401,
      message: 'Incorrect email or password',
    })

    expect(handler).not.toHaveBeenCalled()
  })

  it('maps validation errors (422) to fields, dropping the leading "body"', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(
        {
          detail: [
            { loc: ['body', 'email'], msg: 'value is not a valid email address', type: 'value_error' },
            { loc: ['body', 'password'], msg: 'String should have at least 8 characters', type: 'string_too_short' },
          ],
        },
        422,
      ),
    )

    await expect(request('/auth/signup', { method: 'POST', body: {}, auth: false })).rejects.toMatchObject({
      status: 422,
      message: 'Please check the highlighted fields.',
      fieldErrors: {
        email: 'value is not a valid email address',
        password: 'String should have at least 8 characters',
      },
    })
  })

  it('exposes Retry-After for rate limiting (429)', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ detail: 'Too many requests. Try again in 30 seconds.' }, 429, { 'Retry-After': '30' }),
    )

    await expect(request('/auth/login', { method: 'POST', body: {}, auth: false })).rejects.toMatchObject({
      status: 429,
      message: 'Too many requests. Try again in 30 seconds.',
      retryAfterSeconds: 30,
    })
  })

  it('shows the server explanation for 409 and 503', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: 'This resume is still being processed.' }, 409))
    await expect(request('/applications/', { method: 'POST', body: {} })).rejects.toMatchObject({
      message: 'This resume is still being processed.',
    })

    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: 'AI summary generation is temporarily unavailable' }, 503))
    await expect(request('/insights/x')).rejects.toMatchObject({
      status: 503,
      message: 'AI summary generation is temporarily unavailable',
    })
  })

  it('falls back to a plain message when the error body is not JSON', async () => {
    fetchMock.mockResolvedValue(new Response('<html>Bad gateway</html>', { status: 502 }))

    await expect(request('/jobs/')).rejects.toMatchObject({
      status: 502,
      message: 'The server had a problem (error 502). If it has just started, wait a minute and try again.',
    })
  })

  it('reports an unreachable server as status 0', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))

    await expect(request('/jobs/')).rejects.toMatchObject({ status: 0 })
  })
})
