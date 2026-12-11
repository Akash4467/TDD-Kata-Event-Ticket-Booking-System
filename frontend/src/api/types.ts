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
