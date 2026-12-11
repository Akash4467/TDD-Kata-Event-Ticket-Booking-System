import type { HttpClient } from './HttpClient'
import type { User } from './types'

export class AuthApi {
  private readonly http: HttpClient

  constructor(http: HttpClient) {
    this.http = http
  }

  register(email: string, password: string): Promise<User> {
    return this.http.post<User>('/api/auth/register', { email, password })
  }

  async login(email: string, password: string): Promise<string> {
    const { access_token } = await this.http.post<{ access_token: string }>('/api/auth/login', { email, password })
    return access_token
  }

  me(): Promise<User> {
    return this.http.get<User>('/api/auth/me')
  }
}
