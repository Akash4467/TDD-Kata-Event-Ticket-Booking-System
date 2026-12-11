import { useId, useState, type FormEvent } from 'react'
import { messageOf } from '../api/errors'
import { CATEGORIES, type Category, type EventInput, type EventSummary, type NewEventInput } from '../api/types'
import { Button } from '../ui/Button'
import { TextField } from '../ui/TextField'

const MAX_SEATS = 5000 // the API's per-request limit

const CATEGORY_LABELS: Record<Category, string> = { concert: 'Concert', conference: 'Conference', sports: 'Sports', theatre: 'Theatre' }

type Fields = { code: string; name: string; venue: string; category: Category | ''; startsAt: string; price: string; seats: string }
type Errors = Partial<Record<keyof Fields, string>>

/** ISO time -> the visitor's local "YYYY-MM-DDTHH:mm", the format of <input type="datetime-local">. */
function toLocalInput(iso: string): string {
  const d = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function validate(f: Fields, isNew: boolean): Errors {
  const errors: Errors = {}
  if (!f.code.trim()) errors.code = 'Enter a code'
  if (!f.name.trim()) errors.name = 'Enter a name'
  if (!f.venue.trim()) errors.venue = 'Enter a venue'
  if (!f.category) errors.category = 'Pick a category'
  if (!f.startsAt || Number.isNaN(Date.parse(f.startsAt))) errors.startsAt = 'Pick a date and time'
  if (f.price.trim() === '' || !(Number(f.price) >= 0)) errors.price = 'Enter a price of 0 or more'
  const seats = Number(f.seats)
  if (isNew && !(Number.isInteger(seats) && seats >= 1 && seats <= MAX_SEATS)) errors.seats = `Enter between 1 and ${MAX_SEATS} seats`
  return errors
}

/** Create an event (with its first seats) or edit one; seats are added separately once it exists. */
export function EventForm({
  event,
  onSave,
  onCancel,
}: {
  event?: EventSummary
  onSave(input: EventInput | NewEventInput): Promise<void>
  onCancel(): void
}) {
  const isNew = !event
  const [fields, setFields] = useState<Fields>({
    code: event?.code ?? '',
    name: event?.name ?? '',
    venue: event?.venue ?? '',
    category: event?.category ?? '',
    startsAt: event ? toLocalInput(event.starts_at) : '',
    price: event?.ticket_price ?? '',
    seats: '',
  })
  const [errors, setErrors] = useState<Errors>({})
  const [failure, setFailure] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const categoryId = useId()

  const field = (key: keyof Fields) => ({
    value: fields[key],
    error: errors[key],
    onChange: (e: { target: { value: string } }) => setFields({ ...fields, [key]: e.target.value }),
  })

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const found = validate(fields, isNew)
    setErrors(found)
    if (Object.keys(found).length) return
    const input: EventInput = {
      code: fields.code.trim(),
      name: fields.name.trim(),
      venue: fields.venue.trim(),
      category: fields.category as Category,
      starts_at: new Date(fields.startsAt).toISOString(),
      ticket_price: fields.price.trim(),
    }
    setBusy(true)
    setFailure(null)
    try {
      await onSave(isNew ? { ...input, total_seats: Number(fields.seats) } : input)
    } catch (err) {
      setFailure(messageOf(err))
      setBusy(false)
    }
  }

  return (
    <form aria-label={isNew ? 'New event' : 'Edit event'} noValidate onSubmit={submit} className="flex flex-col gap-6">
      <div className="grid gap-4">
        <TextField label="Code" maxLength={50} placeholder="JAZZ-EVE" {...field('code')} />
        <TextField label="Name" maxLength={200} {...field('name')} />
        <TextField label="Venue" maxLength={200} {...field('venue')} />
        <div className="flex flex-col gap-1.5">
          <label htmlFor={categoryId} className="text-sm font-semibold">Category</label>
          <select
            id={categoryId}
            value={fields.category}
            aria-invalid={errors.category ? true : undefined}
            aria-describedby={errors.category ? `${categoryId}-error` : undefined}
            onChange={(e) => setFields({ ...fields, category: e.target.value as Category })}
            className="h-12 rounded-full border border-ink/25 bg-paper px-5 text-base outline-none focus:border-ink aria-invalid:border-failed"
          >
            <option value="" disabled>Choose…</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{CATEGORY_LABELS[c]}</option>
            ))}
          </select>
          {errors.category && <p id={`${categoryId}-error`} className="px-5 text-sm text-failed">{errors.category}</p>}
        </div>
        <TextField label="Starts at" type="datetime-local" {...field('startsAt')} />
        <TextField label="Ticket price (₹)" type="number" min={0} step="0.01" inputMode="decimal" {...field('price')} />
        {isNew && <TextField label="Seats" type="number" min={1} max={MAX_SEATS} inputMode="numeric" placeholder="Rows of 10: A1-A10, B1-B10…" {...field('seats')} />}
      </div>
      {failure && <p role="alert" className="rounded-2xl bg-failed/10 px-5 py-3 text-sm text-failed">{failure}</p>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={busy}>{isNew ? 'Create event' : 'Save changes'}</Button>
        <Button type="button" tone="light" className="border border-ink/25" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  )
}
