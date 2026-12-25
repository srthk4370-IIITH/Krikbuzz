import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Empty, Problem, Waiting } from '../components'
import { api } from '../lib/api'
import { guessText, overSoFar, pastOvers, streak } from '../lib/guesses'
import { useSession } from '../lib/session'
import { type Bucket, BUCKETS, type OpenOver, type Prediction } from '../lib/types'
import { useShallow } from 'zustand/react/shallow'
import { useMatch } from '../store/match'

export default function PredictPanel() {
  const user = useSession((session) => session.user)
  const openOver = useMatch((match) => match.openOver)
  const known = useMatch((match) => match.status !== null) // false until the server has told us

  return (
    <>
      {!openOver ? (
        <Empty>
          {known
            ? 'No over is open right now. The next match starts soon.'
            : 'You can guess as soon as we are connected.'}
        </Empty>
      ) : (
        // key: a new over gets new buttons, without the error of the last one
        <Guess
          key={`${openOver.innings}-${openOver.over}`}
          openOver={openOver}
          loggedIn={user !== null}
        />
      )}
      {user && <GuessNow />}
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

/** The over that is bowled right now, if this fan has a guess for it. It moves with every ball. */
function GuessNow() {
  const { data } = useMyGuesses()
  const balls = useMatch((match) => match.balls)
  const newest = balls[0]
  if (!newest) return null
  const { loopNo, innings, over } = newest
  const mine = data?.predictions.find((row) => row.innings === innings && row.over === over)
  const now = overSoFar(balls, loopNo, innings, over)
  if (!mine || !now || now.ended) return null
  const { text, good } = guessText(mine.bucket, now.runs)
  return (
    <div className="mt-3 rounded-xl bg-fill px-3.5 py-3 text-sm" aria-live="polite">
      <p className="flex items-baseline justify-between gap-2 text-soft">
        <span>
          Over {over} now, you said <b className="font-semibold text-ink">{mine.bucket}</b>
        </span>
        <span className="numerals text-2xl leading-none text-ink">
          {now.runs} <span className="font-sans text-xs font-normal text-faint">runs</span>
        </span>
      </p>
      <p className={`mt-1 font-medium ${good ? 'text-four' : 'text-soft'}`}>{text}</p>
    </div>
  )
}

export function useMyGuesses(loggedIn = true) {
  const loopNo = useMatch((match) => match.loopNo)
  return useQuery({
    queryKey: ['predictions', loopNo],
    queryFn: () => api<{ predictions: Prediction[] }>('/api/matches/demo/predictions/me'),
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
  const loopNo = useMatch((match) => match.loopNo)
  const past = useMatch(useShallow((match) => pastOvers(match.balls, loopNo ?? 0)))
  const saved = data?.predictions.find((row) => row.innings === innings && row.over === over)
  // At once, not after the answer. If the server says no, it goes back
  const mine = saved?.bucket ?? (guess.isError ? undefined : guess.variables)

  const inARow = streak(data?.predictions ?? [])
  // What the others said, but only after your own guess. The server checks that too
  const { data: others } = useQuery({
    queryKey: ['crowd', loopNo, innings, over],
    queryFn: () =>
      api<{ innings: number; over: number; crowd: Record<Bucket, number> | null }>(
        '/api/matches/demo/predictions/crowd',
      ),
    enabled: saved !== undefined,
    refetchInterval: 10_000, // the others are still guessing
  })
  const crowd = others?.innings === innings && others.over === over ? others.crowd : null

  return (
    <div className="animate-arrive">
      <p className="text-lg font-semibold">
        How many runs in over {over}?
        <span className="block text-sm font-normal text-soft">
          {mine
            ? 'Locked in. Good luck!'
            : inARow > 1
              ? `${inARow} right in a row. Can you make it ${inARow + 1}?`
              : `Innings ${innings}. Open until its first ball.`}
        </span>
      </p>
      <div className="mt-4 grid grid-cols-3 gap-2">
        {BUCKETS.map((bucket) => (
          <button
            key={bucket}
            aria-pressed={mine === bucket}
            disabled={!loggedIn || mine !== undefined}
            onClick={() => guess.mutate(bucket)}
            className="press numerals min-h-19 rounded-xl border border-line bg-fill text-2xl hover:border-white/20 hover:bg-fill-strong disabled:text-faint disabled:hover:border-line disabled:hover:bg-fill aria-pressed:border-transparent! aria-pressed:bg-ink! aria-pressed:text-night!"
          >
            {bucket}
            <span className="block font-sans text-xs font-normal opacity-65">
              {crowd ? `${crowd[bucket]}% of fans` : `${past[bucket]} ${past[bucket] === 1 ? 'over' : 'overs'} so far`}
            </span>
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
