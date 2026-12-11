import type { HttpClient } from './HttpClient'
import type { EventDetail, EventFilters, EventSummary } from './types'

export class EventsApi {
  private readonly http: HttpClient

  constructor(http: HttpClient) {
    this.http = http
  }

  upcoming(): Promise<EventSummary[]> {
    return this.http.get<EventSummary[]>('/api/events')
  }

  get(id: string): Promise<EventDetail> {
    return this.http.get<EventDetail>(`/api/events/${id}`)
  }

  search(filters: EventFilters): Promise<EventSummary[]> {
    const params = new URLSearchParams()
    const set = (key: string, value: string | undefined) => value?.trim() && params.set(key, value.trim())
    set('q', filters.query)
    set('category', filters.category)
    set('date_from', filters.dateFrom && localDay(filters.dateFrom, 'start'))
    set('date_to', filters.dateTo && localDay(filters.dateTo, 'end'))
    set('price_min', filters.priceMin)
    set('price_max', filters.priceMax)
    return this.http.get<EventSummary[]>(`/api/events/search?${params}`)
  }
}

/** The API needs timezone-aware datetimes; a picked date means that whole day in the visitor's timezone. */
function localDay(isoDate: string, edge: 'start' | 'end'): string {
  const [y, m, d] = isoDate.split('-').map(Number)
  const date = edge === 'start' ? new Date(y, m - 1, d) : new Date(y, m - 1, d, 23, 59, 59, 999)
  return date.toISOString()
}
