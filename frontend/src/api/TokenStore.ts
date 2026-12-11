/** Where a JWT lives between visits. The site and the admin console each keep their own. */
export class TokenStore {
  private readonly key: string

  constructor(key = 'tickets.token') {
    this.key = key
  }

  get(): string | null {
    return localStorage.getItem(this.key)
  }

  set(token: string): void {
    localStorage.setItem(this.key, token)
  }

  clear(): void {
    localStorage.removeItem(this.key)
  }
}
