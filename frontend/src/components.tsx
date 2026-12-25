import { motion } from 'motion/react'
import { type ComponentProps, type KeyboardEvent, type ReactNode, useId, useSyncExternalStore } from 'react'

// Small parts that several screens use

/** A cricket ball with its seam. */
export function Mark({ className = 'size-6' }: { className?: string }) {
  const seam = 'M12 3.4c2.6 5 2.6 12.2 0 17.2'
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden>
      <circle cx="12" cy="12" r="9.6" stroke="currentColor" strokeWidth="1.6" />
      <g transform="rotate(32 12 12)" className="stroke-out">
        <path d={seam} strokeWidth="1.5" />
        <path d={seam} strokeWidth="5.4" strokeDasharray="1.1 2.3" strokeDashoffset="-1.6" />
      </g>
    </svg>
  )
}

export function Panel({ className = '', ...rest }: ComponentProps<'section'>) {
  return <section className={`glass rounded-2xl ${className}`} {...rest} />
}

/** The one bright button of a screen. */
export function Button({ className = '', ...rest }: ComponentProps<'button'>) {
  return (
    <button
      className={`press min-h-11 rounded-full bg-ink px-5 font-semibold text-night hover:bg-white disabled:opacity-50 ${className}`}
      {...rest}
    />
  )
}

export function QuietButton({ className = '', ...rest }: ComponentProps<'button'>) {
  return (
    <button
      className={`press min-h-11 rounded-full bg-fill px-4 text-soft hover:bg-fill-strong hover:text-ink disabled:opacity-50 ${className}`}
      {...rest}
    />
  )
}

/** The classes of a text field: also for the ones that aren't an <input>. */
export const FIELD =
  'min-h-11 w-full min-w-0 rounded-xl border border-line bg-fill px-3.5 text-ink outline-none transition-colors placeholder:text-faint hover:border-white/15 focus:border-white/40'

/** Tabs with a pill that slides to the open one. Arrow keys work too. */
export function Tabs<Name extends string>({
  names,
  open,
  onOpen,
  label,
}: {
  names: readonly Name[]
  open: Name
  onOpen: (name: Name) => void
  label: string
}) {
  const pill = useId()

  function onKeyDown(event: KeyboardEvent) {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key]
    if (!step) return
    const next = names[(names.indexOf(open) + step + names.length) % names.length]
    onOpen(next)
    const tabs = event.currentTarget.querySelectorAll<HTMLElement>('[role=tab]')
    tabs[names.indexOf(next)].focus()
  }

  return (
    <div
      role="tablist"
      aria-label={label}
      onKeyDown={onKeyDown}
      className="fade-more flex gap-0.5 overflow-x-auto rounded-xl bg-fill p-1 [scrollbar-width:none]"
    >
      {names.map((name) => (
        <button
          key={name}
          role="tab"
          aria-selected={name === open}
          tabIndex={name === open ? 0 : -1}
          onClick={() => onOpen(name)}
          className="press relative min-h-11 flex-auto rounded-lg px-2.5 text-sm font-medium whitespace-nowrap text-soft hover:text-ink aria-selected:text-ink lg:min-h-9"
        >
          {name === open && (
            <motion.span
              layoutId={pill}
              transition={{ type: 'spring', bounce: 0, duration: 0.35 }}
              className="absolute inset-0 rounded-lg bg-white/14 shadow-[inset_0_1px_0_rgb(255_255_255/.12)]"
            />
          )}
          <span className="relative">{name}</span>
        </button>
      ))}
    </div>
  )
}

/** Loading and error look the same everywhere. Give it what useQuery returns. */
export function Waiting({
  error,
  retry,
  lines = 4,
}: {
  error: Error | null
  retry: () => void
  lines?: number
}) {
  if (!error) {
    return (
      <div role="status" className="grid gap-3 py-1">
        <span className="sr-only">Loading…</span>
        {Array.from({ length: lines }, (_, line) => (
          <div
            key={line}
            className="h-5 animate-breathe rounded-md bg-fill-strong"
            style={{ width: `${92 - ((line * 23) % 41)}%`, animationDelay: `${line * 0.12}s` }}
          />
        ))}
      </div>
    )
  }
  return (
    <div role="alert" className="grid justify-items-start gap-3 py-1">
      <p>{error.message}</p>
      <QuietButton onClick={retry}>Try again</QuietButton>
    </div>
  )
}

export function Problem({ error }: { error: Error | null }) {
  if (!error) return null
  return (
    <p role="alert" className="mt-3 animate-arrive text-sm text-out">
      {error.message}
    </p>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="py-6 text-center text-sm text-balance text-soft">{children}</p>
}

/** A table that scrolls by itself on a narrow phone. The first column is text, the rest numbers. */
export function Table({ head, rows }: { head: string[]; rows: { key: number | string; cells: ReactNode[] }[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm tabular-nums">
        <thead className="text-xs text-faint">
          <tr>
            {head.map((name, column) => (
              <th
                key={name}
                scope="col"
                className={`pb-2 font-medium ${column ? 'pl-3 text-right' : 'text-left'}`}
              >
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ key, cells }) => (
            <tr key={key} className="border-t border-line">
              {cells.map((cell, column) => (
                <td
                  key={head[column]}
                  className={`py-2 ${column ? 'pl-3 text-right text-soft' : 'min-w-28'}`}
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Is the window this big right now? Changes when the window does. */
export function useMedia(query: string): boolean {
  return useSyncExternalStore(
    (changed) => {
      const media = matchMedia(query)
      media.addEventListener('change', changed)
      return () => media.removeEventListener('change', changed)
    },
    () => matchMedia(query).matches,
  )
}
