import type { ReactNode } from 'react'

/** Black poster half with the page title in huge condensed type, white half with the form. */
export function AuthLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="grid min-h-dvh md:grid-cols-2">
      <section className="relative flex flex-col justify-between overflow-hidden bg-ink p-6 text-paper md:p-10">
        <p className="font-display text-2xl tracking-wide">Tickets</p>
        <div
          aria-hidden
          className="absolute -right-20 top-1/2 size-72 -translate-y-1/2 rounded-full bg-paper lg:size-[26rem]"
        />
        <h1 className="relative z-10 my-12 max-w-[8ch] font-display text-7xl leading-[0.9] mix-blend-difference md:my-0 md:text-9xl">
          {title}
        </h1>
        <p className="relative z-10 hidden max-w-xs text-sm text-paper/70 md:block">
          Concerts, conferences, sports and theatre. Pick your seats and hold them for five minutes while you pay.
        </p>
      </section>
      <section className="flex items-center justify-center p-6 md:p-10">
        <div className="w-full max-w-sm">{children}</div>
      </section>
    </div>
  )
}
