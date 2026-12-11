import type { AuthApi } from '../api/AuthApi'
import type { EventsApi } from '../api/EventsApi'
import type { EventSummary, User } from '../api/types'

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


export function makeEvent(overrides: Partial<EventSummary> = {}): EventSummary {
  return {
    id: 'e1',
    code: 'ROCK',
    name: 'Rock Night Live',
    venue: 'City Arena',
    category: 'concert',
    starts_at: '2027-01-15T13:00:00Z',
    ticket_price: '1499.00',
    seats_available: 42,
    ...overrides,
  }
}

export function fakeEventsApi(overrides: Partial<Record<keyof EventsApi, unknown>> = {}): EventsApi {
  return {
    upcoming: vi.fn().mockResolvedValue([makeEvent()]),
    search: vi.fn().mockResolvedValue([]),
    ...overrides,
  } as unknown as EventsApi
}
