import { useState } from 'react'
import { Empty, QuietButton } from '../components'
import { kindOf } from '../lib/shots'
import { scoreText } from '../lib/stats'
import type { Ball, Summary } from '../lib/types'
import { useMatch } from '../store/match'
import BallChip from './BallChip'
import Story from './Story'
import SummaryCard, { useSummaries } from './SummaryCard'

// The two who write our commentary: backend/app/ai/commentary.py
const COMMENTATORS = { calm: 'Professor Googly', loud: 'Bunty Dhamaka' }
const PAGE = 40

export default function Feed() {
  const balls = useMatch((match) => match.balls)
  const liveSince = useMatch((match) => match.liveSince)
  const [count, setCount] = useState(PAGE)
  // Kept here, not in the card: the card can go away while somebody reads
  const [story, setStory] = useState<{ summary: Summary; ball: Ball } | null>(null)
  // The server doesn't tell us if the AI is switched on. But if it wrote one of the last ten lines,
  // the next one is on its way too
  const aiIsOn = balls.slice(0, 10).some((ball) => ball.commentary.source === 'ai')

  const summaries = useSummaries(balls)
  const newest = summaries[0]

  if (balls.length === 0) return <Empty>The first ball is on its way.</Empty>
  return (
    <>
      {/* The newest stays on top, or nobody would find it after 40 more balls */}
      {newest && <SummaryCard {...newest} onOpen={() => setStory(newest)} />}
      <ol>
        {balls.slice(0, count).map((ball, place) => (
          <li key={ball.seq} className={ball.seq > liveSince ? 'animate-arrive' : ''}>
            <Headline ball={ball} />
            {summaries.slice(1).map(
              (one) =>
                one.ball.seq === ball.seq && (
                  <SummaryCard key="story" {...one} onOpen={() => setStory(one)} />
                ),
            )}
            <Row ball={ball} waiting={aiIsOn && place < 3 && ball.seq > liveSince} />
          </li>
        ))}
      </ol>
      {story && <Story {...story} onClose={() => setStory(null)} />}
      {balls.length > count && (
        <QuietButton className="mt-3 w-full" onClick={() => setCount(count + PAGE)}>
          Earlier balls
        </QuietButton>
      )}
    </>
  )
}

function Row({ ball, waiting }: { ball: Ball; waiting: boolean }) {
  const { text, source, voice } = ball.commentary
  const kind = kindOf(ball)
  const big = kind !== 'dot' && kind !== 'run'
  return (
    <div className="flex gap-3 border-t border-line py-3">
      <div className="grid w-9 shrink-0 content-start justify-items-center gap-1.5">
        <BallChip ball={ball} />
        <span className="text-xs text-faint tabular-nums">
          {ball.over - 1}.{ball.ball}
        </span>
      </div>
      {/* key: when the AI's line replaces the ready-made one, it fades in */}
      <div key={source} className={`min-w-0 ${source === 'ai' ? 'ai-line' : ''}`}>
        <p className={`text-pretty ${big ? 'font-medium text-ink' : 'text-soft'}`}>{text}</p>
        {source === 'ai' ? (
          <p className="mt-1 text-xs text-faint">{COMMENTATORS[voice]}</p>
        ) : (
          waiting && <p className="ai-coming mt-1 text-xs text-faint">AI commentary coming…</p>
        )}
      </div>
    </div>
  )
}

/** A line above the last ball of an over, an innings or a match. */
function Headline({ ball }: { ball: Ball }) {
  let text = ''
  if (ball.events.includes('match_end')) text = 'End of the match'
  else if (ball.events.includes('innings_end')) text = `End of innings ${ball.innings}`
  else if (ball.events.includes('over_end')) text = `End of over ${ball.over}`
  if (!text) return null
  return (
    <p className="flex justify-between gap-3 border-t border-line py-2.5 text-xs font-medium text-faint">
      {text}
      <span className="text-soft tabular-nums">
        {ball.score.battingTeam} {scoreText(ball.score)}
      </span>
    </p>
  )
}
