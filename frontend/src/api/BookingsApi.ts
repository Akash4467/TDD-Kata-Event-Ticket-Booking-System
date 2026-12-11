import type { HttpClient } from './HttpClient'
import type { Booking, PaymentOutcome } from './types'

export class BookingsApi {
  private readonly http: HttpClient

  constructor(http: HttpClient) {
    this.http = http
  }

  /** Holds seats for five minutes as a pending booking; without seat ids the server picks them. */
  hold(eventId: string, tickets: number, seatIds?: string[]): Promise<Booking> {
    return this.http.post<Booking>(`/api/events/${eventId}/book`, seatIds ? { tickets, seat_ids: seatIds } : { tickets })
  }

  pay(bookingId: string, outcome: PaymentOutcome): Promise<Booking> {
    return this.http.post<Booking>(`/api/bookings/${bookingId}/pay`, { outcome })
  }

  mine(): Promise<Booking[]> {
    return this.http.get<Booking[]>('/api/bookings/me')
  }

  cancel(bookingId: string): Promise<Booking> {
    return this.http.post<Booking>(`/api/bookings/${bookingId}/cancel`)
  }
}
