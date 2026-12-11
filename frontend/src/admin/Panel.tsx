import { useEffect, useId, useRef, type ReactNode } from 'react'

/**
 * A modal surface: a centred dialog, or a drawer sliding in from the right for longer forms.
 * Escape and the backdrop close it; focus moves in on open and back to the trigger on close.
 */
// shortcut: focus is moved in but not trapped; add a focus trap if the console grows more complex dialogs.
export function Panel({
  title,
  variant = 'dialog',
  onClose,
  children,
}: {
  title: string
  variant?: 'dialog' | 'drawer'
  onClose(): void
  children: ReactNode
}) {
  const box = useRef<HTMLDivElement>(null)
  const close = useRef(onClose)
  close.current = onClose
  const titleId = useId()

  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    box.current?.querySelector<HTMLElement>('input, select, textarea, [data-autofocus]')?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && close.current()
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      opener?.focus?.()
    }
  }, [])

  const drawer = variant === 'drawer'
  return (
    <div className={`fixed inset-0 z-40 flex ${drawer ? 'justify-end' : 'items-center justify-center p-4'}`}>
      <div aria-hidden className="animate-fade absolute inset-0 bg-ink/40 backdrop-blur-[2px]" onClick={() => close.current()} />
      <div
        ref={box}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className={`relative flex flex-col bg-paper shadow-2xl ${
          drawer ? 'animate-drawer h-full w-full max-w-lg' : 'animate-pop w-full max-w-md rounded-2xl'
        }`}
      >
        <div className="flex items-center justify-between gap-4 border-b border-line px-6 py-4">
          <h2 id={titleId} className="text-lg font-bold">{title}</h2>
          <button
            type="button"
            aria-label="Close"
            onClick={() => close.current()}
            className="grid size-8 place-items-center rounded-lg text-xl text-muted hover:bg-canvas hover:text-ink"
          >
            ×
          </button>
        </div>
        <div className={`px-6 py-5 ${drawer ? 'flex-1 overflow-y-auto' : ''}`}>{children}</div>
      </div>
    </div>
  )
}
