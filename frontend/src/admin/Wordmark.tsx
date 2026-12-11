/** "Tickets" with a lavender "Admin" tag, so the console never looks like the public site. */
export function Wordmark({ tone }: { tone: 'dark' | 'light' }) {
  return (
    <span className={`flex items-center gap-2 font-display text-2xl tracking-wide ${tone === 'dark' ? 'text-ink' : 'text-paper'}`}>
      Tickets
      <span className="rounded-md bg-lavender px-1.5 py-0.5 font-sans text-[0.65rem] font-bold uppercase tracking-wider text-ink">Admin</span>
    </span>
  )
}
