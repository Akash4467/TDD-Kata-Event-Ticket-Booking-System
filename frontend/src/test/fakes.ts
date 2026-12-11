import type { AuthApi } from '../api/AuthApi'
import type { Apis } from '../api/ApisProvider'
import type { BookingsApi } from '../api/BookingsApi'
import { TokenStore } from '../api/TokenStore'
import type { AdminServices } from '../admin/AdminApp'
import type { EventsApi } from '../api/EventsApi'
import type { Booking, EventDetail, EventSummary, Seat, User } from '../api/types'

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
    get: vi.fn().mockResolvedValue(makeEventDetail()),
    create: vi.fn(),
    update: vi.fn(),
    addSeats: vi.fn(),
    remove: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  } as unknown as EventsApi
}

/** Seats A1-A10, B1-B10, ... with ids like "s-A1"; `taken` labels are booked. */
export function makeSeats(rows: number, taken: string[] = []): Seat[] {
  return Array.from({ length: rows * 10 }, (_, i) => {
    const label = `${String.fromCharCode(65 + Math.floor(i / 10))}${(i % 10) + 1}`
    return { id: `s-${label}`, label, status: taken.includes(label) ? 'booked' : 'available' }
  })
}

export function makeEventDetail(overrides: Partial<EventDetail> = {}): EventDetail {
  const seats = overrides.seats ?? makeSeats(2, ['A1', 'A2'])
  return {
    ...makeEvent(),
    seats_available: seats.filter((seat) => seat.status === 'available').length,
    seats,
    ...overrides,
  }
}

export function makeBooking(overrides: Partial<Booking> = {}): Booking {
  return {
    id: 'b1',
    status: 'pending',
    event_id: 'e1',
    event: { code: 'ROCK', name: 'Rock Night Live', venue: 'City Arena', starts_at: '2027-01-15T13:00:00Z' },
    tickets: 2,
    seats: ['A3', 'A4'],
    unit_price: '1499.00',
    total_price: '2998.00',
    booked_at: new Date().toISOString(),
    hold_expires_at: new Date(Date.now() + 5 * 60_000).toISOString(),
    ...overrides,
  }
}

export function fakeBookingsApi(overrides: Partial<Record<keyof BookingsApi, unknown>> = {}): BookingsApi {
  return {
    hold: vi.fn().mockResolvedValue(makeBooking()),
    pay: vi.fn().mockResolvedValue(makeBooking({ status: 'confirmed' })),
    mine: vi.fn().mockResolvedValue([]),
    cancel: vi.fn().mockResolvedValue(makeBooking({ status: 'cancelled' })),
    ...overrides,
  } as unknown as BookingsApi
}

export function fakeApis(overrides: Partial<Apis> = {}): Apis {
  return { events: fakeEventsApi(), bookings: fakeBookingsApi(), ...overrides }
}

export const ADMIN_TOKEN_KEY = 'tickets.admin-token'

/** The admin console's own session and APIs; `signedIn` stores an admin token first. */
export function fakeAdminServices({ signedIn = false, auth, apis }: { signedIn?: boolean; auth?: AuthApi; apis?: Partial<Apis> } = {}): AdminServices {
  const tokens = new TokenStore(ADMIN_TOKEN_KEY)
  if (signedIn) tokens.set('admin-jwt')
  return {
    auth: auth ?? fakeAuthApi({ me: vi.fn().mockResolvedValue(admin), login: vi.fn().mockResolvedValue('admin-jwt') }),
    tokens,
    apis: fakeApis(apis),
  }
}
