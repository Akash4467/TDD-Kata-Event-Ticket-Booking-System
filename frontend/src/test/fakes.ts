import type { AuthApi } from '../api/AuthApi'
import type { User } from '../api/types'

export const alice: User = { id: '1', email: 'alice@example.com', role: 'user' }
export const admin: User = { id: '2', email: 'admin@example.com', role: 'admin' }

/** An AuthApi double; override any method per test. */
export function fakeAuthApi(overrides: Partial<Record<keyof AuthApi, unknown>> = {}): AuthApi {
  return {
    register: vi.fn().mockResolvedValue(alice),
    login: vi.fn().mockResolvedValue('jwt'),
    me: vi.fn().mockResolvedValue(alice),
    ...overrides,
  } as unknown as AuthApi
}
