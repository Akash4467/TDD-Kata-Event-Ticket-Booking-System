import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { ApisProvider } from '../api/ApisProvider'
import type { BookingsApi } from '../api/BookingsApi'
import { ApiError } from '../api/HttpClient'
import { fakeApis, fakeBookingsApi, makeBooking } from '../test/fakes'
import { MyBookingsPage } from './MyBookingsPage'

function renderPage(bookings: BookingsApi) {
  render(
    <ApisProvider apis={fakeApis({ bookings })}>
      <MemoryRouter>
        <MyBookingsPage />
      </MemoryRouter>
    </ApisProvider>,
  )
  return bookings
}

const confirmed = makeBooking({ id: 'b1', status: 'confirmed' })
const rowOf = async (name: string) => (await screen.findByRole('heading', { name })).closest('li')!

test('lists my bookings with seats, tickets, total and status', async () => {
  renderPage(fakeBookingsApi({ mine: vi.fn().mockResolvedValue([confirmed]) }))

  const row = await rowOf('Rock Night Live')
  expect(within(row).getByText('City Arena')).toBeInTheDocument()
  expect(within(row).getByText('A3, A4')).toBeInTheDocument()
  expect(within(row).getByText('2 tickets')).toBeInTheDocument()
  expect(within(row).getByText('₹2,998')).toBeInTheDocument()
  expect(within(row).getByText('Confirmed')).toBeInTheDocument()
})

test('only confirmed bookings for events that have not started can be cancelled', async () => {
  renderPage(
    fakeBookingsApi({
      mine: vi.fn().mockResolvedValue([
        confirmed,
        makeBooking({ id: 'b2', status: 'cancelled', event: { ...confirmed.event, name: 'Hamlet' } }),
        makeBooking({ id: 'b3', status: 'confirmed', event: { ...confirmed.event, name: 'Old Show', starts_at: '2020-01-01T10:00:00Z' } }),
        makeBooking({ id: 'b4', status: 'pending', event: { ...confirmed.event, name: 'Jazz' } }),
      ]),
    }),
  )

  expect(within(await rowOf('Rock Night Live')).getByRole('button', { name: 'Cancel booking' })).toBeInTheDocument()
  for (const name of ['Hamlet', 'Old Show', 'Jazz']) {
    expect(within(await rowOf(name)).queryByRole('button', { name: 'Cancel booking' })).not.toBeInTheDocument()
  }
})

test('cancelling asks first, then shows the booking as cancelled', async () => {
  const bookings = renderPage(fakeBookingsApi({ mine: vi.fn().mockResolvedValue([confirmed]) }))
  const user = userEvent.setup()
  const row = await rowOf('Rock Night Live')

  await user.click(within(row).getByRole('button', { name: 'Cancel booking' }))
  expect(bookings.cancel).not.toHaveBeenCalled()
  await user.click(within(row).getByRole('button', { name: 'Keep it' }))
  expect(bookings.cancel).not.toHaveBeenCalled()

  await user.click(within(row).getByRole('button', { name: 'Cancel booking' }))
  await user.click(within(row).getByRole('button', { name: 'Yes, cancel' }))

  expect(bookings.cancel).toHaveBeenCalledWith('b1')
  expect(await within(row).findByText('Cancelled')).toBeInTheDocument()
  expect(within(row).queryByRole('button', { name: 'Cancel booking' })).not.toBeInTheDocument()
})

test('a refused cancel shows the reason on that booking', async () => {
  const user = userEvent.setup()
  renderPage(
    fakeBookingsApi({
      mine: vi.fn().mockResolvedValue([confirmed]),
      cancel: vi.fn().mockRejectedValue(new ApiError(409, 'Booking is already cancelled')),
    }),
  )
  const row = await rowOf('Rock Night Live')

  await user.click(within(row).getByRole('button', { name: 'Cancel booking' }))
  await user.click(within(row).getByRole('button', { name: 'Yes, cancel' }))

  expect(await within(row).findByRole('alert')).toHaveTextContent('Booking is already cancelled')
})

test('a pending booking shows it is waiting for payment', async () => {
  renderPage(fakeBookingsApi({ mine: vi.fn().mockResolvedValue([makeBooking({ status: 'pending' })]) }))

  const row = await rowOf('Rock Night Live')
  expect(within(row).getByText('Awaiting payment')).toBeInTheDocument()
})

test('with no bookings it points to the events', async () => {
  renderPage(fakeBookingsApi())

  expect(await screen.findByText('No bookings yet')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Browse events' })).toHaveAttribute('href', '/')
})

test('a failed load shows the error', async () => {
  renderPage(fakeBookingsApi({ mine: vi.fn().mockRejectedValue(new ApiError(0, 'Cannot reach the server')) }))

  expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server')
})
