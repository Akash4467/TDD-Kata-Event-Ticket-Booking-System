const KEY = 'tickets.token'

/** Where the JWT lives between visits. */
export class TokenStore {
  get(): string | null {
    return localStorage.getItem(KEY)
  }

  set(token: string): void {
    localStorage.setItem(KEY, token)
  }

  clear(): void {
    localStorage.removeItem(KEY)
  }
}
