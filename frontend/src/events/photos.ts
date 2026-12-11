import type { Category } from '../api/types'

// Free photos from Unsplash (Unsplash Licence: free to use, no attribution required), served by Unsplash's CDN.
// shortcut: events have no image field, so photos are picked per category; add an image_url to events to upload real ones.
const PHOTOS: Record<Category, string[]> = {
  concert: ['photo-1470229722913-7c0e2dbbafd3', 'photo-1603910234616-3b5f4a6be2b4', 'photo-1459749411175-04bf5292ceea'],
  conference: ['photo-1540575467063-178a50c2df87', 'photo-1582192730841-2a682d7375f9'],
  sports: ['photo-1489944440615-453fc2b6a9a9', 'photo-1512719994953-eabf50895df7', 'photo-1706675780107-7c43cc487928'],
  theatre: ['photo-1503095396549-807759245b35', 'photo-1514306191717-452ec28c7814', 'photo-1576724196706-3f23f51ea351'],
}

// Empty cinema seats in black and white, by Sylwia Bartyzel on Unsplash: closes the event list.
export const SEATS_PHOTO = 'photo-1794479487898-667d0f42cee3'

export function unsplash(photo: string, width: number): string {
  return `https://images.unsplash.com/${photo}?w=${width}&q=70&auto=format&fit=crop`
}

/** A stable photo for an event: the same event always shows the same picture. */
export function photoFor(event: { id: string; category: Category }, width: number): string {
  const options = PHOTOS[event.category]
  const hash = [...event.id].reduce((sum, char) => sum + char.charCodeAt(0), 0)
  return unsplash(options[hash % options.length], width)
}
