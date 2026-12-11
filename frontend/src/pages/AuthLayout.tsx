import { lazy, Suspense, type ReactNode } from 'react'

const TicketScene = lazy(() => import('../ui/TicketScene'))

/** Black poster half with the page title in huge condensed type, white half with the form. */
export function AuthLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="grid min-h-dvh md:grid-cols-2">
      <section className="relative flex flex-col justify-between overflow-hidden bg-ink p-6 text-paper md:p-10">
        <p className="font-display text-2xl tracking-wide">Tickets</p>
        <div
          aria-hidden
          className="animate-grow absolute -right-16 top-16 size-64 rounded-full bg-paper md:top-24 lg:-right-10 lg:size-[24rem]"
        >
          <Suspense fallback={null}>
            <div className="absolute -inset-[10%]">
              <TicketScene />
            </div>
          </Suspense>
        </div>
        <h1 className="relative z-10 mt-56 max-w-[8ch] font-display text-7xl leading-[0.9] mix-blend-difference md:mt-auto md:text-9xl">
          {title}
        </h1>
        <p className="relative z-10 mt-6 hidden max-w-xs text-sm text-paper/70 md:block">
          Concerts, conferences, sports and theatre. Pick your seats and hold them for five minutes while you pay.
        </p>
      </section>
      <section className="flex items-center justify-center p-6 md:p-10">
        <div className="w-full max-w-sm">{children}</div>
      </section>
    </div>
  )
}
