import { useMutation } from '@tanstack/react-query'
import { api } from '../lib/api'

const EVENTS = ['dot', 'one', 'two', 'three', 'four', 'six', 'wicket', 'wide', 'noball']

/** Only shown to an admin. Hiding it is not the protection: the server checks the token. */
export default function AdminPanel() {
  const bowl = useMutation({
    mutationFn: (event?: string) => api('/api/matches/demo/simulate', { event }),
  })
  return (
    <section className="mt-4 rounded bg-white p-4">
      <h2 className="mb-2 font-bold">Admin: bowl an extra ball now</h2>
      <div className="flex flex-wrap gap-2">
        {EVENTS.map((event) => (
          <button
            key={event}
            onClick={() => bowl.mutate(event)}
            className="min-h-11 cursor-pointer rounded border border-stone-400 px-3"
          >
            {event}
          </button>
        ))}
        <button
          onClick={() => bowl.mutate(undefined)}
          className="min-h-11 cursor-pointer rounded border border-stone-400 px-3"
        >
          random
        </button>
      </div>
      {bowl.error && (
        <p role="alert" className="mt-2 text-red-700">
          {bowl.error.message}
        </p>
      )}
    </section>
  )
}
