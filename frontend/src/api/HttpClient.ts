import type { TokenStore } from './TokenStore'

/** A failed API call, carrying the server's own `detail` message. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

type FetchFn = typeof fetch

/** JSON over fetch, with the bearer token attached and errors turned into ApiError. */
export class HttpClient {
  private readonly tokens: TokenStore
  private readonly fetchFn: FetchFn
  private readonly onUnauthorized: () => void

  constructor(tokens: TokenStore, fetchFn: FetchFn = (...args) => fetch(...args), onUnauthorized: () => void = () => {}) {
    this.tokens = tokens
    this.fetchFn = fetchFn
    this.onUnauthorized = onUnauthorized
  }

  get<T>(path: string): Promise<T> {
    return this.request<T>('GET', path)
  }

  post<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>('POST', path, body)
  }

  put<T>(path: string, body: unknown): Promise<T> {
    return this.request<T>('PUT', path, body)
  }

  delete<T = void>(path: string): Promise<T> {
    return this.request<T>('DELETE', path)
  }

  private async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' }
    const token = this.tokens.get()
    if (token) headers.Authorization = `Bearer ${token}`

    let response: Response
    try {
      response = await this.fetchFn(path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      })
    } catch {
      throw new ApiError(0, 'Cannot reach the server. Check your connection and try again.')
    }

    // Only a rejected token means the session ended; a 401 on login is just a wrong password.
    if (response.status === 401 && token) this.onUnauthorized()
    if (!response.ok) throw new ApiError(response.status, await this.messageOf(response))
    if (response.status === 204) return undefined as T
    return (await response.json()) as T
  }

  private async messageOf(response: Response): Promise<string> {
    try {
      const body = await response.json()
      if (typeof body?.detail === 'string') return body.detail
    } catch {
      // not JSON (e.g. a proxy error page)
    }
    return `Something went wrong (${response.status}). Please try again.`
  }
}
