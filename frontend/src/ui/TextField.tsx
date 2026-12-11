import { useId, type InputHTMLAttributes } from 'react'

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string }

/** Pill-shaped input with a visible label and an error tied to it for screen readers. */
export function TextField({ label, error, className = '', ...props }: Props) {
  const id = useId()
  const errorId = `${id}-error`
  return (
    <div className={`flex flex-col gap-1.5 ${className}`}>
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        className="h-12 rounded-full border border-ink/25 bg-paper px-5 text-base outline-none focus:border-ink aria-invalid:border-failed"
        {...props}
      />
      {error && (
        <p id={errorId} className="px-5 text-sm text-failed">
          {error}
        </p>
      )}
    </div>
  )
}
