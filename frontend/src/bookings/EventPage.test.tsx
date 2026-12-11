import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { ApisProvider } from '../api/ApisProvider'
import type { BookingsApi } from '../api/BookingsApi'
import type { EventsApi } from '../api/EventsApi'
import { ApiError } from '../api/HttpClient'
import { fakeApis, fakeBookingsApi, fakeEventsApi, makeBooking, makeEventDetail, makeSeats } from '../test/fakes'
import { EventPage } from './EventPage'

function renderPage({ events = fakeEventsApi({ get: vi.fn().mockResolvedValue(makeEventDetail()) }), bookings = fakeBookingsApi() }: { events?: EventsApi; bookings?: BookingsApi } = {}) {
  render(
    <ApisProvider apis={fakeApis({ events, bookings })}>
      <MemoryRouter initialEntries={['/events/e1']}>
        <Routes>
          <Route path="/events/:eventId" element={<EventPage />} />
          <Route path="/bookings" element={<p>My bookings page</p>} />
        </Routes>
      </MemoryRouter>
    </ApisProvider>,
  )
  return { events, bookings }
}

const user = () => userEvent.setup()
const count = () => screen.getByTestId('ticket-count')
const holdButton = () => screen.getByRole('button', { name: /^Hold/ })

test('shows the event and its seat map, with taken seats disabled', async () => {
  renderPage()

  expect(await screen.findByRole('heading', { name: 'Rock Night Live', level: 1 })).toBeInTheDocument()
  expect(screen.getByText('City Arena')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Seat A1' })).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Seat A3' })).toBeEnabled()
  expect(screen.getByText('18 seats left')).toBeInTheDocument()
})

test('the ticket count goes from 1 up to the seats available, and the total follows', async () => {
  renderPage({ events: fakeEventsApi({ get: vi.fn().mockResolvedValue(makeEventDetail({ seats: makeSeats(1, ['A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A7', 'A8']) })) }) })
  const u = user()
  await screen.findByRole('heading', { name: 'Rock Night Live', level: 1 })

  expect(count()).toHaveTextContent('1')
  expect(screen.getByRole('button', { name: 'Fewer tickets' })).toBeDisabled()

  await u.click(screen.getByRole('button', { name: 'More tickets' }))
  expect(count()).toHaveTextContent('2')
  expect(screen.getByRole('button', { name: 'More tickets' })).toBeDisabled() // only 2 seats left
  expect(holdButton()).toHaveTextContent('₹2,998')
})

test('holding without picking seats lets the server choose, then counts down the hold', async () => {
  const { bookings } = renderPage()
  const u = user()
  await screen.findByRole('heading', { name: 'Rock Night Live', level: 1 })

  await u.click(screen.getByRole('button', { name: 'More tickets' }))
  await u.click(holdButton())

  expect(bookings.hold).toHaveBeenCalledWith('e1', 2, undefined)
  const hold = await screen.findByRole('region', { name: 'Your hold' })
  expect(within(hold).getByText('A3, A4')).toBeInTheDocument()
  expect(within(hold).getByRole('timer')).toHaveTextContent(/^(5:00|4:5\d)$/)
})

test('picked seats are sent, and holding waits until all of them are picked', async () => {
  const { bookings } = renderPage()
  const u = user()
  await screen.findByRole('heading', { name: 'Rock Night Live', level: 1 })
  await u.click(screen.getByRole('button', { name: 'More tickets' }))

  await u.click(screen.getByRole('button', { name: 'Seat B5' }))
  expect(screen.getByRole('button', { name: 'Seat B5' })).toHaveAttribute('aria-pressed', 'true')
  expect(holdButton()).toBeDisabled()
  expect(screen.getByText(/Pick 1 more seat/)).toBeInTheDocument()

  await u.click(screen.getByRole('button', { name: 'Seat B6' }))
  await u.click(screen.getByRole('button', { name: 'Seat B7' })) // already picked 2 of 2: ignored
  expect(screen.getByRole('button', { name: 'Seat B7' })).toHaveAttribute('aria-pressed', 'false')

  await u.click(holdButton())
  expect(bookings.hold).toHaveBeenCalledWith('e1', 2, ['s-B5', 's-B6'])
})

test('a successful payment confirms the booking', async () => {
  const { bookings } = renderPage()
  const u = user()
  await screen.findByRole('heading', { name: 'Rock Night Live', level: 1 })
  await u.click(holdButton())

  await u.click(await screen.findByRole('button', { name: /^Pay/ }))

  expect(bookings.pay).toHaveBeenCalledWith('b1', 'success')
  expect(await screen.findByRole('heading', { name: "You're going" })).toBeInTheDocument()
  await u.click(screen.getByRole('link', { name: 'See my bookings' }))
  expect(screen.getByText('My bookings page')).toBeInTheDocument()
})

test('a declined payment releases the seats and lets the person start again', async () => {
  const get = vi.fn().mockResolvedValue(makeEventDetail())
  const { bookings } = renderPage({
    events: fakeEventsApi({ get }),
    bookings: fakeBookingsApi({ pay: vi.fn().mockResolvedValue(makeBooking({ status: 'failed' })) }),
  })
  const u = user()
  await screen.findByRole('heading', { name: 'Rock Night Live', level: 1 })
  await u.click(holdButton())

  await u.click(await screen.findByRole('button', { name: 'Simulate a declined card' }))

  expect(bookings.pay).toHaveBeenCalledWith('b1', 'declined')
  expect(await screen.findByRole('alert')).toHaveTextContent('Payment declined')
  await u.click(screen.getByRole('button', { name: 'Choose seats again' }))
  expect(get).toHaveBeenCalledTimes(2) // fresh seat map
  expect(holdButton()).toBeEnabled()
})

test('an expired hold cannot be paid', async () => {
  renderPage({
    bookings: fakeBookingsApi({ hold: vi.fn().mockResolvedValue(makeBooking({ hold_expires_at: new Date(Date.now() - 1000).toISOString() })) }),
  })
  const u = user()
  await screen.findByRole('heading', { name: 'Rock Night Live', level: 1 })
  await u.click(holdButton())

  expect(await screen.findByText('Your hold has expired')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /^Pay/ })).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Choose seats again' })).toBeInTheDocument()
})

test('a seat taken meanwhile shows the reason and refreshes the seat map', async () => {
  const get = vi.fn().mockResolvedValue(makeEventDetail())
  renderPage({
    events: fakeEventsApi({ get }),
    bookings: fakeBookingsApi({ hold: vi.fn().mockRejectedValue(new ApiError(409, 'Some of these seats were just taken')) }),
  })
  const u = user()
  await screen.findByRole('heading', { name: 'Rock Night Live', level: 1 })

  await u.click(holdButton())

  expect(await screen.findByRole('alert')).toHaveTextContent('Some of these seats were just taken')
  expect(get).toHaveBeenCalledTimes(2)
})

test('a sold-out event cannot be booked', async () => {
  renderPage({ events: fakeEventsApi({ get: vi.fn().mockResolvedValue(makeEventDetail({ seats: makeSeats(1, ['A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A7', 'A8', 'A9', 'A10']) })) }) })

  expect(await screen.findByText('Sold out')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /^Hold/ })).not.toBeInTheDocument()
})

test('an event that has started cannot be booked', async () => {
  renderPage({ events: fakeEventsApi({ get: vi.fn().mockResolvedValue(makeEventDetail({ starts_at: '2020-01-01T10:00:00Z' })) }) })

  expect(await screen.findByText('This event has already started')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /^Hold/ })).not.toBeInTheDocument()
})

test('an unknown event says so', async () => {
  renderPage({ events: fakeEventsApi({ get: vi.fn().mockRejectedValue(new ApiError(404, 'Event not found')) }) })

  expect(await screen.findByRole('alert')).toHaveTextContent('Event not found')
})

test('names the browser tab after the event', async () => {
  renderPage()

  await screen.findByRole('heading', { name: 'Rock Night Live', level: 1 })
  await waitFor(() => expect(document.title).toBe('Rock Night Live · Tickets')) // set in an effect after paint
})
