import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import type { EventsApi } from '../api/EventsApi'
import { ApiError } from '../api/HttpClient'
import { ApisProvider } from '../api/ApisProvider'
import { fakeApis, fakeEventsApi, makeEvent } from '../test/fakes'
import { EventsPage } from './EventsPage'

function renderPage(events: EventsApi = fakeEventsApi()) {
  render(
    <ApisProvider apis={fakeApis({ events })}>
      <MemoryRouter>
        <EventsPage />
      </MemoryRouter>
    </ApisProvider>,
  )
  return events
}

const grid = () => screen.getByRole('list', { name: 'Events' })

test('shows upcoming events with venue, price, seats and a Book link', async () => {
  renderPage(
    fakeEventsApi({
      upcoming: vi.fn().mockResolvedValue([makeEvent(), makeEvent({ id: 'e2', name: 'Hamlet', category: 'theatre' })]),
    }),
  )

  const card = (await screen.findByRole('heading', { name: 'Rock Night Live' })).closest('li')!
  expect(within(card).getByText('City Arena')).toBeInTheDocument()
  expect(within(card).getByText('₹1,499')).toBeInTheDocument()
  expect(within(card).getByText('42 seats left')).toBeInTheDocument()
  expect(within(card).getByRole('link', { name: 'Book Rock Night Live' })).toHaveAttribute('href', '/events/e1')
  expect(screen.getByText('2', { selector: '[data-testid="event-count"]' })).toBeInTheDocument()
})

test('a sold-out event cannot be booked', async () => {
  renderPage(fakeEventsApi({ upcoming: vi.fn().mockResolvedValue([makeEvent({ seats_available: 0 })]) }))

  await screen.findByRole('heading', { name: 'Rock Night Live' })
  expect(within(grid()).getByRole('button', { name: 'Sold out' })).toBeDisabled()
  expect(within(grid()).queryByRole('link', { name: /Book/ })).not.toBeInTheDocument()
})

test('a category pill filters the list, and pressing it again clears the filter', async () => {
  const events = renderPage(
    fakeEventsApi({ search: vi.fn().mockResolvedValue([makeEvent({ id: 'e3', name: 'Cricket Final', category: 'sports' })]) }),
  )
  await screen.findByRole('heading', { name: 'Rock Night Live' })
  const user = userEvent.setup()

  await user.click(screen.getAllByRole('button', { name: 'Sports' })[0])

  expect(await screen.findByRole('heading', { name: 'Cricket Final' })).toBeInTheDocument()
  expect(events.search).toHaveBeenCalledWith(expect.objectContaining({ category: 'sports' }))
  expect(screen.getAllByRole('button', { name: 'Sports' })[0]).toHaveAttribute('aria-pressed', 'true')

  await user.click(screen.getAllByRole('button', { name: 'Sports' })[0])

  expect(await screen.findByRole('heading', { name: 'Rock Night Live' })).toBeInTheDocument()
})

test('searching by name sends the query', async () => {
  const events = renderPage(fakeEventsApi({ search: vi.fn().mockResolvedValue([makeEvent()]) }))
  await screen.findByRole('heading', { name: 'Rock Night Live' })
  const user = userEvent.setup()

  await user.type(screen.getByRole('searchbox', { name: 'Search events' }), 'rock')
  await user.click(screen.getByRole('button', { name: 'Search' }))

  expect(events.search).toHaveBeenCalledWith(expect.objectContaining({ query: 'rock' }))
})

test('price and date filters are sent with the search', async () => {
  const events = renderPage(fakeEventsApi({ search: vi.fn().mockResolvedValue([makeEvent()]) }))
  await screen.findByRole('heading', { name: 'Rock Night Live' })
  const user = userEvent.setup()

  await user.type(screen.getByLabelText('Max price'), '2000')
  await user.type(screen.getByLabelText('From'), '2027-01-10')
  await user.click(screen.getByRole('button', { name: 'Search' }))

  expect(events.search).toHaveBeenCalledWith(expect.objectContaining({ priceMax: '2000', dateFrom: '2027-01-10' }))
})

test('no matches explains it and offers to clear the filters', async () => {
  renderPage()
  await screen.findByRole('heading', { name: 'Rock Night Live' })
  const user = userEvent.setup()

  await user.type(screen.getByRole('searchbox', { name: 'Search events' }), 'zzz')
  await user.click(screen.getByRole('button', { name: 'Search' }))

  expect(await screen.findByText('No events match your search.')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(await screen.findByRole('heading', { name: 'Rock Night Live' })).toBeInTheDocument()
  expect(screen.getByRole('searchbox', { name: 'Search events' })).toHaveValue('')
})

test('a failed load shows the error and can be retried', async () => {
  const upcoming = vi
    .fn()
    .mockRejectedValueOnce(new ApiError(503, 'Search is temporarily unavailable'))
    .mockResolvedValueOnce([makeEvent()])
  renderPage(fakeEventsApi({ upcoming }))

  expect(await screen.findByRole('alert')).toHaveTextContent('Search is temporarily unavailable')
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

  expect(await screen.findByRole('heading', { name: 'Rock Night Live' })).toBeInTheDocument()
})

test('the pinned background crossfades to the photo of the event scrolled into view', async () => {
  // A stand-in IntersectionObserver that lets the test say which element is on screen.
  const observers: { callback: IntersectionObserverCallback; targets: Element[] }[] = []
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      targets: Element[] = []
      constructor(callback: IntersectionObserverCallback) {
        observers.push({ callback, targets: this.targets })
      }
      observe(el: Element) {
        this.targets.push(el)
      }
      unobserve() {}
      disconnect() {}
    },
  )
  // The page starts observing in an effect after paint, so wait until it watches the element.
  const scrollIntoView = async (el: Element) => {
    await waitFor(() => expect(observers.some((o) => o.targets.includes(el))).toBe(true))
    act(() =>
      observers
        .filter((o) => o.targets.includes(el))
        .forEach((o) => o.callback([{ target: el, isIntersecting: true } as unknown as IntersectionObserverEntry], {} as IntersectionObserver)),
    )
  }
  renderPage(
    fakeEventsApi({ upcoming: vi.fn().mockResolvedValue([makeEvent(), makeEvent({ id: 'e2', name: 'Hamlet', category: 'theatre' })]) }),
  )

  const hamlet = (await screen.findByRole('heading', { name: 'Hamlet' })).closest('li')!
  expect(screen.getByTestId('backdrop-e1')).toHaveAttribute('data-active', 'true')
  expect(screen.getByTestId('backdrop-e2')).toHaveAttribute('data-active', 'false')

  await scrollIntoView(hamlet)

  expect(screen.getByTestId('backdrop-e2')).toHaveAttribute('data-active', 'true')
  expect(screen.getByTestId('backdrop-e1')).toHaveAttribute('data-active', 'false')

  // The closing call to action is the stage's last slide, so its crowd photo fades in the same way.
  await scrollIntoView(screen.getByRole('heading', { name: 'Your seats are waiting' }).closest('[data-slide]')!)

  expect(screen.getByTestId('backdrop-closing')).toHaveAttribute('data-active', 'true')
  expect(screen.getByTestId('backdrop-e2')).toHaveAttribute('data-active', 'false')
  vi.unstubAllGlobals()
})

test('an event that has already started cannot be booked', async () => {
  renderPage(fakeEventsApi({ upcoming: vi.fn().mockResolvedValue([makeEvent({ starts_at: '2020-01-01T10:00:00Z' })]) }))

  await screen.findByRole('heading', { name: 'Rock Night Live' })
  expect(within(grid()).getByRole('button', { name: 'Started' })).toBeDisabled()
  expect(within(grid()).queryByRole('link', { name: /Book/ })).not.toBeInTheDocument()
})
