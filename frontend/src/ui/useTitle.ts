import { useEffect } from 'react'

/** Names the browser tab after the page; screen readers announce it on navigation. */
export function useTitle(title: string | undefined) {
  useEffect(() => {
    document.title = title ? `${title} · Tickets` : 'Tickets'
  }, [title])
}
