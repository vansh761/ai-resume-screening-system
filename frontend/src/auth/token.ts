// The access token lives in sessionStorage: it disappears when the tab closes.
// Like any JavaScript-readable storage it is exposed to cross-site scripting; an HttpOnly
// cookie is the stronger pattern, but it needs backend changes (CSRF protection) and is
// out of scope here.
const KEY = 'access_token'

export function getToken(): string | null {
  try {
    return sessionStorage.getItem(KEY)
  } catch {
    return null
  }
}

export function setToken(token: string): void {
  try {
    sessionStorage.setItem(KEY, token)
  } catch {
    // Storage unavailable (for example a locked-down browser): the user stays signed in
    // until the page is reloaded.
  }
}

export function clearToken(): void {
  try {
    sessionStorage.removeItem(KEY)
  } catch {
    // Nothing to clear.
  }
}
