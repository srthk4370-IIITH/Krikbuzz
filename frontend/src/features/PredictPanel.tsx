import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Empty, Problem, Waiting } from '../components'
import { api } from '../lib/api'
import { useSession } from '../lib/session'
import { type Bucket, BUCKETS, type OpenOver, type Prediction } from '../lib/types'
import { useMatch } from '../store/match'

export default function PredictPanel() {
  const user = useSession((session) => session.user)
  const openOver = useMatch((match) => match.openOver)

  return (
    <>
      {!openOver ? (
        <Empty>No over is open right now. The next match starts soon.</Empty>
      ) : (
        // key: a new over gets new buttons, without the error of the last one
        <Guess
          key={`${openOver.innings}-${openOver.over}`}
          openOver={openOver}
          loggedIn={user !== null}
        />
      )}
      {user && <LastResult />}
      <p className="mt-3 text-sm text-faint">
        Right: 10 points. One group off: 3. Extras count as runs.
      </p>
    </>
  )
}

/** How the newest finished guess went. It stays until the next one: the pop-up is gone after 6
    seconds (GuessResult.tsx), and not everybody looks at it in time. */
function LastResult() {
  const { data } = useMyGuesses()
  const loopNo = useMatch((match) => match.loopNo)
  const balls = useMatch((match) => match.balls)
  const last = data?.predictions.find((row) => row.status === 'scored') // the newest comes first
  if (!last) return null
  // The server gives the points, but not the runs of the over. We have the balls, so we add them up
  const runs = balls
    .filter(
      (ball) => ball.loopNo === loopNo && ball.innings === last.innings && ball.over === last.over,
    )
    .reduce((sum, ball) => sum + ball.runsBat + ball.extras, 0)
  return (
    <p className="mt-3 flex items-baseline gap-2 rounded-xl bg-fill px-3.5 py-2.5 text-sm text-soft">
      <span className="flex-1">
        Over {last.over}: <b className="font-semibold text-ink">{runs} {runs === 1 ? 'run' : 'runs'}</b>,
        you said {last.bucket}
      </span>
      <Result {...last} />
    </p>
  )
}

function useMyGuesses(loggedIn = true) {
  const loopNo = useMatch((match) => match.loopNo)
  return useQuery({
    queryKey: ['predictions', loopNo],
    queryFn: () => api<{ predictions: Prediction[] }>('/api/matches/demo/predictions/me'),
    refetchInterval: 15_000, // if an innings ends early, nobody tells us that a guess is void
    enabled: loggedIn,
  })
}

function Guess({ openOver, loggedIn }: { openOver: OpenOver; loggedIn: boolean }) {
  const { innings, over } = openOver
  const queryClient = useQueryClient()
  const { data } = useMyGuesses(loggedIn)
  const guess = useMutation({
    mutationFn: (bucket: Bucket) =>
      api('/api/matches/demo/predictions', { innings, over, bucket }),
    // Also after an error: "you already have a guess" means that our list is old
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['predictions'] }),
  })
  const saved = data?.predictions.find((row) => row.innings === innings && row.over === over)
  // At once, not after the answer. If the server says no, it goes back
  const mine = saved?.bucket ?? (guess.isError ? undefined : guess.variables)

  return (
    <div className="animate-arrive">
      <p className="text-lg font-semibold">
        How many runs in over {over}?
        <span className="block text-sm font-normal text-soft">
          {mine ? 'Locked in. Good luck!' : `Innings ${innings}. Open until its first ball.`}
        </span>
      </p>
      <div className="mt-4 grid grid-cols-3 gap-2">
        {BUCKETS.map((bucket) => (
          <button
            key={bucket}
            aria-pressed={mine === bucket}
            disabled={!loggedIn || mine !== undefined}
            onClick={() => guess.mutate(bucket)}
            className="press numerals min-h-18 rounded-xl border border-line bg-fill text-2xl hover:border-white/20 hover:bg-fill-strong disabled:text-faint disabled:hover:border-line disabled:hover:bg-fill aria-pressed:border-transparent! aria-pressed:bg-ink! aria-pressed:text-night!"
          >
            {bucket}
          </button>
        ))}
      </div>
      {!loggedIn && (
        <p className="mt-3 text-soft">
          <Link to="/login" className="font-semibold text-ink underline underline-offset-4">
            Log in
          </Link>{' '}
          to make your guess.
        </p>
      )}
      <Problem error={guess.error} />
    </div>
  )
}

export function MyGuesses() {
  const { data, error, refetch } = useMyGuesses()
  return (
    <>
      {!data ? (
        <Waiting error={error} retry={refetch} lines={3} />
      ) : (
        data.predictions.length === 0 && <Empty>No guesses in this match yet.</Empty>
      )}
      <ul className="tabular-nums">
        {data?.predictions.map((row) => (
          <li
            key={`${row.innings}-${row.over}`}
            className="flex items-baseline justify-between gap-2 border-t border-line py-2.5 text-sm first:border-0"
          >
            <span className="flex-1 text-soft">
              Over {row.over}
              <span className="text-faint">, innings {row.innings}</span>
            </span>
            <span>{row.bucket}</span>
            <Result {...row} />
          </li>
        ))}
      </ul>
    </>
  )
}

function Result({ status, points }: Prediction) {
  const look = 'w-20 text-right'
  if (status === 'pending') return <span className={`${look} text-faint`}>waiting</span>
  if (status === 'void') return <span className={`${look} text-faint`}>not bowled</span>
  if (!points) return <span className={`${look} text-faint`}>missed</span>
  return (
    <span className={`${look} font-semibold ${points === 10 ? 'text-four' : 'text-six'}`}>
      +{points}
    </span>
  )
}
