import type { ButtonHTMLAttributes } from 'react'

type Tone = 'dark' | 'light' | 'danger'

const tones: Record<Tone, string> = {
  dark: 'bg-ink text-paper hover:bg-ink/85',
  light: 'bg-paper text-ink hover:bg-paper/85',
  danger: 'bg-failed text-paper hover:bg-failed/85',
}

/** The reference's pill button. */
export function Button({ tone = 'dark', className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { tone?: Tone }) {
  return (
    <button
      className={`inline-flex h-11 items-center justify-center rounded-full px-6 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${tones[tone]} ${className}`}
      {...props}
    />
  )
}
