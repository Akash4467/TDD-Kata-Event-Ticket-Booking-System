import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { ApisProvider } from '../api/ApisProvider'
import type { EventsApi } from '../api/EventsApi'
import { ApiError } from '../api/HttpClient'
import { fakeApis, fakeEventsApi, makeEvent } from '../test/fakes'
import { DashboardPage } from './DashboardPage'

function renderPage(events: EventsApi) {
  render(
    <ApisProvider apis={fakeApis({ events })}>
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    </ApisProvider>,
  )
}

const statValue = (label: string) => screen.getByText(label, { selector: 'dt' }).nextElementSibling

const upcoming = [
  makeEvent({ id: 'a', name: 'Rock Night Live', starts_at: '2027-02-01T18:00:00Z', seats_available: 42 }),
  makeEvent({ id: 'b', name: 'Hamlet', starts_at: '2027-03-01T18:00:00Z', seats_available: 0 }),
  makeEvent({ id: 'c', name: 'Jazz Evening', starts_at: '2027-01-10T18:00:00Z', seats_available: 5 }),
]

test('sums up the upcoming events', async () => {
  renderPage(fakeEventsApi({ upcoming: vi.fn().mockResolvedValue(upcoming) }))

  await screen.findByRole('heading', { name: 'Dashboard' })
  expect(await screen.findByText('3', { selector: 'dd' })).toBeInTheDocument()
  expect(statValue('Upcoming events')).toHaveTextContent('3')
  expect(statValue('Seats left')).toHaveTextContent('47')
  expect(statValue('Sold out')).toHaveTextContent('1')
  expect(statValue('Next event')).toHaveTextContent('Jazz Evening')
})

test('lists events running low on seats, emptiest first', async () => {
  renderPage(fakeEventsApi({ upcoming: vi.fn().mockResolvedValue(upcoming) }))

  const list = await screen.findByRole('list', { name: 'Selling fast' })
  const names = within(list).getAllByRole('listitem').map((item) => item.querySelector('a')?.textContent)
  expect(names).toEqual(['Hamlet', 'Jazz Evening'])
  expect(within(list).getByText('Sold out')).toBeInTheDocument()
})

test('offers a shortcut to create an event', async () => {
  renderPage(fakeEventsApi())

  expect(await screen.findByRole('link', { name: 'New event' })).toHaveAttribute('href', '/admin/events?new=1')
})

test('a failed load shows the error', async () => {
  renderPage(fakeEventsApi({ upcoming: vi.fn().mockRejectedValue(new ApiError(503, 'Database is unavailable')) }))

  expect(await screen.findByRole('alert')).toHaveTextContent('Database is unavailable')
})
