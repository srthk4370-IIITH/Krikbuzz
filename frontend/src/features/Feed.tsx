import { useState } from 'react'
import { Empty, QuietButton } from '../components'
import { LANG, sourceOf, useLanguage, wordsOf } from '../lib/language'
import { kindOf } from '../lib/shots'
import { scoreText } from '../lib/stats'
import type { Ball, Summary } from '../lib/types'
import { useMatch } from '../store/match'
import BallChip from './BallChip'
import { COMMENTATORS } from './OnAir'
import PreviewLine from './Preview'
import Story from './Story'
import SummaryCard, { useSummaries } from './SummaryCard'

const PAGE = 40

type Props = {
  replay: Ball | null // the one the ground plays again right now
  onReplay: (ball: Ball) => void
}

export default function Feed({ replay, onReplay }: Props) {
  const balls = useMatch((match) => match.balls)
  const liveSince = useMatch((match) => match.liveSince)
  const [count, setCount] = useState(PAGE)
  // Kept here, not in the card: the card can go away while somebody reads
  const [story, setStory] = useState<{ summary: Summary; ball: Ball } | null>(null)
  // The server doesn't tell us if the AI is switched on. But if it wrote one of the last ten lines,
  // the next one is on its way too
  const aiIsOn = balls.slice(0, 10).some((ball) => ball.commentary.source === 'ai')

  const summaries = useSummaries(balls)

  if (balls.length === 0) return <Empty>The first ball is on its way.</Empty>
  return (
    <>
      {/* One line for the newest story, or nobody would find it after 40 more balls */}
      {summaries[0] && (
        <button
          onClick={() => setStory(summaries[0])}
          className="press ai-line mb-1 flex min-h-11 w-full items-center gap-3 rounded-xl bg-fill px-3.5 text-left text-sm font-medium hover:bg-fill-strong"
        >
          <svg viewBox="0 0 10 12" className="size-3 fill-current" aria-hidden>
            <path d="M0 0l10 6-10 6z" />
          </svg>
          Watch the story of {summaries[0].ball.score.battingTeam}'s innings
        </button>
      )}
      {/* From the break on, the story of the first innings is the better thing to read */}
      {summaries[0]?.ball.loopNo !== balls[0].loopNo && <PreviewLine key={balls[0].loopNo} />}
      <ol>
        {balls.slice(0, count).map((ball, place) => (
          <li key={ball.seq} className={ball.seq > liveSince ? 'feed-new' : ''}>
            <div>
            <Headline ball={ball} />
            {summaries.map(
              (one) =>
                one.ball.seq === ball.seq && (
                  <SummaryCard key="story" {...one} onOpen={() => setStory(one)} />
                ),
            )}
            <Row
              ball={ball}
              waiting={aiIsOn && place < 3 && ball.seq > liveSince}
              playing={replay?.seq === ball.seq}
              onReplay={onReplay}
            />
            </div>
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

type RowProps = {
  ball: Ball
  waiting: boolean
  playing: boolean
  onReplay: (ball: Ball) => void
}

/** One ball. A tap anywhere on it, and the ground plays it again. */
function Row({ ball, waiting, playing, onReplay }: RowProps) {
  const language = useLanguage((state) => state.language)
  const source = sourceOf(ball.commentary, language)
  const kind = kindOf(ball)
  const big = kind !== 'dot' && kind !== 'run'
  return (
    <div
      className={`group relative flex gap-3 border-t border-line py-3 transition-colors ${playing ? 'bg-fill' : 'hover:bg-fill/50'}`}
    >
      {/* Its ::after lies over the whole row, so all of it can be tapped */}
      <button
        onClick={() => onReplay(ball)}
        aria-label={`Play ball ${ball.over - 1}.${ball.ball} again`}
        className="grid w-9 shrink-0 cursor-pointer content-start justify-items-center gap-1.5 after:absolute after:inset-0"
      >
        <BallChip ball={ball} />
        <span className="relative text-xs text-faint tabular-nums">
          {/* Always there for the big ones, or nobody would find out */}
          <svg
            viewBox="0 0 10 12"
            aria-hidden
            className={`absolute top-1/2 right-full mr-1 h-2 w-1.5 -translate-y-1/2 fill-current transition-opacity ${playing ? 'text-ink' : big ? '' : 'opacity-0 group-hover:opacity-100'}`}
          >
            <path d="M0 0l10 6-10 6z" />
          </svg>
          {ball.over - 1}.{ball.ball}
        </span>
      </button>
      {/* key: when the AI's line replaces the ready-made one, it fades in */}
      <div key={source + language} className={`min-w-0 ${source === 'ai' ? 'ai-line' : ''}`}>
        <p lang={LANG[language]} className={`text-pretty ${big ? 'font-medium text-ink' : 'text-soft'}`}>
          {wordsOf(ball.commentary, language)}
        </p>
        {source === 'ai' ? (
          <p className="mt-1 text-xs text-faint">{COMMENTATORS[ball.commentary.voice]}</p>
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
