/** Shapes returned by the backend API. */
export type Role = 'user' | 'admin'

export interface User {
  id: string
  email: string
  role: Role
}

export type Category = 'concert' | 'conference' | 'sports' | 'theatre'

export const CATEGORIES: readonly Category[] = ['concert', 'conference', 'sports', 'theatre']

export interface EventSummary {
  id: string
  code: string
  name: string
  venue: string
  category: Category
  starts_at: string
  ticket_price: string // decimal string, e.g. "1499.00"
  seats_available: number
}

/** Dashboard filters as typed by the person; empty fields are simply not sent. */
export interface EventFilters {
  query?: string
  category?: Category
  dateFrom?: string // yyyy-mm-dd from <input type="date">
  dateTo?: string
  priceMin?: string
  priceMax?: string
}

export type SeatStatus = 'available' | 'pending' | 'booked'

export interface Seat {
  id: string
  label: string // row letter + number, e.g. "B7"
  status: SeatStatus
}

export interface EventDetail extends EventSummary {
  seats: Seat[]
}

export type BookingStatus = 'pending' | 'confirmed' | 'failed' | 'expired' | 'cancelled'

export interface Booking {
  id: string
  status: BookingStatus
  event_id: string | null // null once the event was deleted; `event` keeps a snapshot
  event: { code: string; name: string; venue: string; starts_at: string }
  tickets: number
  seats: string[]
  unit_price: string
  total_price: string
  booked_at: string
  hold_expires_at: string
}

export type PaymentOutcome = 'success' | 'declined'

/** What an admin edits on an event; prices are decimal strings, times ISO with a timezone. */
export interface EventInput {
  code: string
  name: string
  venue: string
  category: Category
  starts_at: string
  ticket_price: string
}

export interface NewEventInput extends EventInput {
  total_seats: number
}
