import { photoFor } from './photos'

test('each category gets its own photos, and an event always gets the same one', () => {
  const concert = photoFor({ id: 'a1', category: 'concert' }, 800)

  expect(concert).toMatch(/^https:\/\/images\.unsplash\.com\/photo-/)
  expect(concert).toContain('w=800')
  expect(photoFor({ id: 'a1', category: 'concert' }, 800)).toBe(concert)
  expect(photoFor({ id: 'a1', category: 'sports' }, 800)).not.toBe(concert)
})
