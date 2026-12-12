import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { ApisProvider } from '../api/ApisProvider'
import type { EventsApi } from '../api/EventsApi'
import { ApiError } from '../api/HttpClient'
import { fakeApis, fakeEventsApi, makeEvent } from '../test/fakes'
import { AdminEventsPage } from './AdminEventsPage'

function renderPage(events: EventsApi = fakeEventsApi(), path = '/admin/events') {
  render(
    <ApisProvider apis={fakeApis({ events })}>
      <MemoryRouter initialEntries={[path]}>
        <AdminEventsPage />
      </MemoryRouter>
    </ApisProvider>,
  )
  return events
}

const rowOf = (name: string) => screen.findByRole('row', { name: new RegExp(name) })
const form = () => screen.getByRole('form', { name: /event/i })

async function fillNewEvent(user: ReturnType<typeof userEvent.setup>) {
  const f = form()
  await user.type(within(f).getByLabelText('Code'), 'JAZZ')
  await user.type(within(f).getByLabelText('Name'), 'Jazz Evening')
  await user.type(within(f).getByLabelText('Venue'), 'Blue Hall')
  await user.selectOptions(within(f).getByLabelText('Category'), 'concert')
  await user.type(within(f).getByLabelText('Starts at'), '2027-03-01T20:00')
  await user.type(within(f).getByLabelText('Ticket price (₹)'), '799')
  await user.type(within(f).getByLabelText('Seats'), '120')
}

test('shows events in a table with their actions', async () => {
  renderPage()

  const row = await rowOf('Rock Night Live')
  expect(within(row).getByText('ROCK')).toBeInTheDocument()
  expect(within(row).getByText('42')).toBeInTheDocument()
  for (const action of ['Edit', 'Add seats', 'Delete']) expect(within(row).getByRole('button', { name: new RegExp(`^${action}`) })).toBeInTheDocument()
})

test('puts the wide table in its own keyboard-scrollable region, so phones scroll the table and not the page', async () => {
  renderPage()
  await rowOf('Rock Night Live')

  const region = screen.getByRole('region', { name: 'Events table' })
  expect(region).toHaveAttribute('tabindex', '0')
  expect(region).toHaveClass('overflow-x-auto', 'relative') // relative: keeps the sr-only header text inside the scroll box
  expect(within(region).getByRole('table')).toBeInTheDocument()
})

test('filters the table by name, code or venue', async () => {
  renderPage(fakeEventsApi({ upcoming: vi.fn().mockResolvedValue([makeEvent(), makeEvent({ id: 'e2', code: 'HAM', name: 'Hamlet', venue: 'Old Town Theatre' })]) }))
  const user = userEvent.setup()
  await rowOf('Hamlet')

  await user.type(screen.getByRole('searchbox', { name: 'Filter events' }), 'old town')

  expect(screen.queryByRole('row', { name: /Rock Night Live/ })).not.toBeInTheDocument()
  expect(screen.getByRole('row', { name: /Hamlet/ })).toBeInTheDocument()
})

test('creates an event from a side panel and adds it to the table', async () => {
  const created = makeEvent({ id: 'e9', code: 'JAZZ', name: 'Jazz Evening', seats_available: 120 })
  const events = renderPage(fakeEventsApi({ create: vi.fn().mockResolvedValue(created) }))
  const user = userEvent.setup()
  await rowOf('Rock Night Live')

  await user.click(screen.getByRole('button', { name: 'New event' }))
  expect(screen.getByRole('dialog', { name: 'New event' })).toBeInTheDocument()
  await fillNewEvent(user)
  await user.click(within(form()).getByRole('button', { name: 'Create event' }))

  expect(events.create).toHaveBeenCalledWith({
    code: 'JAZZ',
    name: 'Jazz Evening',
    venue: 'Blue Hall',
    category: 'concert',
    starts_at: new Date('2027-03-01T20:00').toISOString(),
    ticket_price: '799',
    total_seats: 120,
  })
  expect(await rowOf('Jazz Evening')).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})

test('the dashboard shortcut opens the new event panel', async () => {
  renderPage(fakeEventsApi(), '/admin/events?new=1')

  expect(await screen.findByRole('dialog', { name: 'New event' })).toBeInTheDocument()
})

test('a form with missing fields explains what to fix and sends nothing', async () => {
  const events = renderPage()
  const user = userEvent.setup()
  await rowOf('Rock Night Live')

  await user.click(screen.getByRole('button', { name: 'New event' }))
  await user.click(within(form()).getByRole('button', { name: 'Create event' }))

  expect(within(form()).getByLabelText('Name')).toHaveAccessibleDescription('Enter a name')
  expect(within(form()).getByLabelText('Starts at')).toHaveAccessibleDescription('Pick a date and time')
  expect(within(form()).getByLabelText('Seats')).toHaveAccessibleDescription('Enter between 1 and 5000 seats')
  expect(events.create).not.toHaveBeenCalled()
})

test('a refused create keeps the panel open with the reason', async () => {
  renderPage(fakeEventsApi({ create: vi.fn().mockRejectedValue(new ApiError(409, 'Event code JAZZ is already used')) }))
  const user = userEvent.setup()
  await rowOf('Rock Night Live')

  await user.click(screen.getByRole('button', { name: 'New event' }))
  await fillNewEvent(user)
  await user.click(within(form()).getByRole('button', { name: 'Create event' }))

  expect(await within(form()).findByRole('alert')).toHaveTextContent('Event code JAZZ is already used')
})

test('edits an event from a panel filled with its details', async () => {
  const events = renderPage(fakeEventsApi({ update: vi.fn().mockResolvedValue(makeEvent({ name: 'Rock Night Encore' })) }))
  const user = userEvent.setup()

  await user.click(within(await rowOf('Rock Night Live')).getByRole('button', { name: /^Edit/ }))
  const name = within(form()).getByLabelText('Name')
  expect(name).toHaveValue('Rock Night Live')
  expect(within(form()).queryByLabelText('Seats')).not.toBeInTheDocument()
  await user.clear(name)
  await user.type(name, 'Rock Night Encore')
  await user.click(within(form()).getByRole('button', { name: 'Save changes' }))

  expect(events.update).toHaveBeenCalledWith('e1', {
    code: 'ROCK',
    name: 'Rock Night Encore',
    venue: 'City Arena',
    category: 'concert',
    starts_at: '2027-01-15T13:00:00.000Z',
    ticket_price: '1499.00',
  })
  expect(await rowOf('Rock Night Encore')).toBeInTheDocument()
})

test('adds seats from a dialog', async () => {
  const events = renderPage(fakeEventsApi({ addSeats: vi.fn().mockResolvedValue(makeEvent({ seats_available: 92 })) }))
  const user = userEvent.setup()

  await user.click(within(await rowOf('Rock Night Live')).getByRole('button', { name: /^Add seats/ }))
  const dialog = screen.getByRole('dialog', { name: 'Add seats to Rock Night Live' })
  await user.type(within(dialog).getByLabelText('Seats to add'), '50')
  await user.click(within(dialog).getByRole('button', { name: 'Add' }))

  expect(events.addSeats).toHaveBeenCalledWith('e1', 50)
  expect(within(await rowOf('Rock Night Live')).getByText('92')).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})

test('deleting asks in a dialog first, then removes the row', async () => {
  const events = renderPage()
  const user = userEvent.setup()

  await user.click(within(await rowOf('Rock Night Live')).getByRole('button', { name: /^Delete/ }))
  await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Keep it' }))
  expect(events.remove).not.toHaveBeenCalled()

  await user.click(within(await rowOf('Rock Night Live')).getByRole('button', { name: /^Delete/ }))
  const dialog = screen.getByRole('dialog', { name: 'Delete Rock Night Live?' })
  expect(within(dialog).getByText(/bookings for it are cancelled/)).toBeInTheDocument()
  await user.click(within(dialog).getByRole('button', { name: 'Yes, delete' }))

  expect(events.remove).toHaveBeenCalledWith('e1')
  expect(screen.queryByRole('row', { name: /Rock Night Live/ })).not.toBeInTheDocument()
})

test('Escape closes a dialog', async () => {
  renderPage()
  const user = userEvent.setup()

  await user.click(within(await rowOf('Rock Night Live')).getByRole('button', { name: /^Delete/ }))
  await user.keyboard('{Escape}')

  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})
