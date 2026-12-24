import { useMutation } from '@tanstack/react-query'
import { Problem, QuietButton } from '../components'
import { api } from '../lib/api'

const EVENTS = {
  dot: 'Dot ball',
  one: 'One',
  two: 'Two',
  three: 'Three',
  four: 'Four',
  six: 'Six',
  wicket: 'Wicket',
  wide: 'Wide',
  noball: 'No-ball',
}

/** Only shown to an admin. Hiding it is not the protection: the server checks the token. */
export default function AdminPanel() {
  const bowl = useMutation({
    mutationFn: (event?: string) => api('/api/matches/demo/simulate', { event }),
  })
  return (
    <>
      <p className="text-lg font-semibold">
        Bowl a ball now
        <span className="block text-sm font-normal text-soft">
          An extra one. The match goes on after it.
        </span>
      </p>
      <div className="mt-4 grid grid-cols-3 gap-2">
        {Object.entries(EVENTS).map(([event, name]) => (
          <QuietButton key={event} className="rounded-xl!" onClick={() => bowl.mutate(event)}>
            {name}
          </QuietButton>
        ))}
        <QuietButton className="col-span-3 rounded-xl!" onClick={() => bowl.mutate(undefined)}>
          Let the match decide
        </QuietButton>
      </div>
      <Problem error={bowl.error} />
    </>
  )
}
