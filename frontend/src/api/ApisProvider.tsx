import { createContext, useContext, type ReactNode } from 'react'
import type { BookingsApi } from './BookingsApi'
import type { EventsApi } from './EventsApi'

/** The API objects pages talk to; built once in main.tsx, replaced by fakes in tests. */
export interface Apis {
  events: EventsApi
  bookings: BookingsApi
}

const ApisContext = createContext<Apis | null>(null)

export function ApisProvider({ apis, children }: { apis: Apis; children: ReactNode }) {
  return <ApisContext.Provider value={apis}>{children}</ApisContext.Provider>
}

export function useApis(): Apis {
  const apis = useContext(ApisContext)
  if (!apis) throw new Error('useApis must be used inside <ApisProvider>')
  return apis
}
