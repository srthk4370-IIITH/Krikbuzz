import { useMutation, useQuery } from '@tanstack/react-query'
import { alerts, turnOff, turnOn } from '../lib/push'
import { useMatch } from '../store/match'

/** Wicket alerts on and off, for the T20 that is on. Not there if this browser can't show them. */
export default function Bell() {
  const loopNo = useMatch((match) => match.loopNo) ?? 0
  const { data, refetch } = useQuery({ queryKey: ['alerts'], queryFn: alerts, staleTime: Infinity })
  const on = !!data?.loopNo && data.loopNo >= loopNo // a new T20 began: off again
  const change = useMutation({
    mutationFn: () => (on ? turnOff() : turnOn(data!.key)),
    onSettled: () => refetch(),
  })
  if (!data) return null
  const label = on ? 'Wicket alerts are on until this match ends' : 'Tell me about wickets in this match'
  return (
    <div className="relative">
      <button
        aria-pressed={on}
        aria-label="Wicket alerts"
        title={label}
        disabled={change.isPending}
        onClick={() => change.mutate()}
        className={`press grid size-11 place-items-center rounded-full hover:text-ink disabled:opacity-50 ${on ? 'text-six' : 'text-soft'}`}
      >
        <svg viewBox="0 0 24 24" className="size-5" fill={on ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M6 10a6 6 0 0 1 12 0c0 5 2 6 2 7H4c0-1 2-2 2-7Z" />
          <path d="M10 20.5a2.2 2.2 0 0 0 4 0" fill="none" />
        </svg>
      </button>
      {change.error && (
        <p role="alert" className="glass absolute top-12 right-0 w-60 animate-arrive rounded-xl p-3 text-sm text-out">
          {change.error.message}
        </p>
      )}
    </div>
  )
}
