import type { Seat } from '../api/types'

/** Rows of seats facing the stage. Free seats toggle; taken ones are disabled. */
export function SeatMap({
  seats,
  picked,
  onToggle,
  disabled = false,
}: {
  seats: Seat[]
  picked: string[]
  onToggle(seatId: string): void
  disabled?: boolean
}) {
  const rows = new Map<string, Seat[]>() // row letter -> its seats, in order
  for (const seat of seats) {
    const row = seat.label.match(/^[A-Z]+/)![0]
    rows.set(row, [...(rows.get(row) ?? []), seat])
  }

  return (
    <div className="overflow-x-auto pb-2">
      <div className="mx-auto w-max min-w-full">
        <div className="mx-auto mb-10 h-10 w-4/5 rounded-b-[100%] border-b-4 border-ink/80 text-center font-display text-sm tracking-[0.4em] text-muted">
          Stage
        </div>
        <ul className="flex flex-col gap-2.5">
          {[...rows].map(([row, rowSeats]) => (
            <li key={row} className="flex items-center justify-center gap-2 sm:gap-3">
              <span aria-hidden className="w-4 text-right font-display text-lg text-muted sm:w-5">
                {row}
              </span>
              <div className="flex gap-1 sm:gap-2">
                {rowSeats.map((seat, i) => {
                  const free = seat.status === 'available'
                  const isPicked = picked.includes(seat.id)
                  return (
                    <button
                      key={seat.id}
                      type="button"
                      aria-label={`Seat ${seat.label}`}
                      aria-pressed={free ? isPicked : undefined}
                      title={free ? seat.label : `${seat.label} is taken`}
                      disabled={!free || disabled}
                      onClick={() => onToggle(seat.id)}
                      className={`size-[22px] rounded-t-lg rounded-b-sm border-2 transition-all sm:size-8 sm:rounded-t-xl sm:rounded-b-md ${i === 4 ? 'mr-2.5 sm:mr-5' : ''} ${
                        !free
                          ? 'cursor-not-allowed border-transparent bg-ink/15'
                          : isPicked
                            ? 'scale-110 border-ink bg-lavender'
                            : 'border-ink/30 bg-paper hover:-translate-y-0.5 hover:border-ink disabled:hover:translate-y-0'
                      }`}
                    />
                  )
                })}
              </div>
              <span aria-hidden className="w-4 font-display text-lg text-muted sm:w-5">
                {row}
              </span>
            </li>
          ))}
        </ul>
        <ul aria-label="Seat colours" className="mt-8 flex justify-center gap-6 text-xs text-muted">
          <li className="flex items-center gap-2"><span className="size-4 rounded-t-md rounded-b-sm border-2 border-ink/30" />Free</li>
          <li className="flex items-center gap-2"><span className="size-4 rounded-t-md rounded-b-sm border-2 border-ink bg-lavender" />Yours</li>
          <li className="flex items-center gap-2"><span className="size-4 rounded-t-md rounded-b-sm bg-ink/15" />Taken</li>
        </ul>
      </div>
    </div>
  )
}
