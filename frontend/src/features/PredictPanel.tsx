import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../lib/api'
import { useSession } from '../lib/session'
import { type Bucket, BUCKETS, type OpenOver, type Prediction } from '../lib/types'
import { useMatch } from '../store/match'

export default function PredictPanel() {
  const user = useSession((session) => session.user)
  const openOver = useMatch((match) => match.openOver)

  return (
    <section className="rounded bg-white p-4">
      <h2 className="mb-2 font-bold">Predict the next over</h2>
      <p className="mb-3 text-sm">
        How many runs, extras included? The right group gives 10 points, the one next to it 3.
      </p>
      {!openOver ? (
        <p>No over is open right now.</p>
      ) : !user ? (
        <p>
          Over {openOver.over} is open.{' '}
          <Link to="/login" className="underline">
            Log in
          </Link>{' '}
          to guess.
        </p>
      ) : (
        // key: a new over gets new buttons, without the error of the last one
        <Guess key={`${openOver.innings}-${openOver.over}`} openOver={openOver} />
      )}
      {user && <MyGuesses />}
    </section>
  )
}

function useMyGuesses() {
  const loopNo = useMatch((match) => match.loopNo)
  return useQuery({
    queryKey: ['predictions', loopNo],
    queryFn: () => api<{ predictions: Prediction[] }>('/api/matches/demo/predictions/me'),
    refetchInterval: 15_000, // if an innings ends early, nobody tells us that a guess is void
  })
}

function Guess({ openOver }: { openOver: OpenOver }) {
  const { innings, over } = openOver
  const queryClient = useQueryClient()
  const { data } = useMyGuesses()
  const guess = useMutation({
    mutationFn: (bucket: Bucket) =>
      api('/api/matches/demo/predictions', { innings, over, bucket }),
    // Also after an error: "you already have a guess" means that our list is old
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['predictions'] }),
  })
  const mine = data?.predictions.find((row) => row.innings === innings && row.over === over)

  if (mine) {
    return (
      <p>
        Over {over}: you said <strong>{mine.bucket}</strong>. Good luck!
      </p>
    )
  }
  return (
    <>
      <p className="mb-2">
        Innings {innings}, over {over}
      </p>
      <div className="grid grid-cols-3 gap-2">
        {BUCKETS.map((bucket) => (
          <button
            key={bucket}
            disabled={guess.isPending || guess.isSuccess}
            onClick={() => guess.mutate(bucket)}
            className="min-h-12 cursor-pointer rounded bg-green-900 font-bold text-white disabled:opacity-60"
          >
            {bucket}
          </button>
        ))}
      </div>
      {guess.error && (
        <p role="alert" className="mt-2 text-red-700">
          {guess.error.message}
        </p>
      )}
    </>
  )
}

function MyGuesses() {
  const { data, error, isPending } = useMyGuesses()
  return (
    <>
      <h3 className="mt-4 mb-1 font-bold">My guesses in this match</h3>
      {isPending && <p>Loading…</p>}
      {error && !data && <p className="text-red-700">{error.message}</p>}
      {data?.predictions.length === 0 && <p>None yet.</p>}
      <ul className="max-h-60 overflow-y-auto tabular-nums">
        {data?.predictions.map((row) => (
          <li
            key={`${row.innings}-${row.over}`}
            className="flex justify-between gap-2 border-t border-stone-200 py-1"
          >
            <span>
              Innings {row.innings}, over {row.over}
            </span>
            <span>{row.bucket}</span>
            <span className="w-24 text-right">{resultText(row)}</span>
          </li>
        ))}
      </ul>
    </>
  )
}

function resultText({ status, points }: Prediction): string {
  if (status === 'pending') return 'waiting'
  if (status === 'void') return 'not bowled'
  return `${points} points`
}
