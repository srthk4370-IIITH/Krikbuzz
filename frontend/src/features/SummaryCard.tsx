import { useQueries } from '@tanstack/react-query'
import { Button } from '../components'
import { api } from '../lib/api'
import { scoreText } from '../lib/stats'
import type { Ball, Summary, Told } from '../lib/types'

type Innings = { summary: Summary; ball: Ball } // ball: the last one of that innings

/** Everything the AI has told about one match. MatchPage asks again when there is something new. */
export const toldAbout = (loopNo: number) => ({
  queryKey: ['summary', loopNo],
  queryFn: () => api<Told>(`/api/matches/demo/summary?loop=${loopNo}`),
})

/** What the AI wrote about the innings that ended in these balls, newest first. */
export function useSummaries(balls: Ball[]): Innings[] {
  const ends = balls.filter((ball) => ball.events.includes('innings_end'))
  const loops = [...new Set(ends.map((ball) => ball.loopNo))]
  const answers = useQueries({ queries: loops.map(toldAbout) })
  return ends.flatMap((ball) => {
    const summaries = answers[loops.indexOf(ball.loopNo)].data?.summaries
    const summary = summaries?.find(({ innings }) => innings === ball.innings)
    return summary ? [{ summary, ball }] : [] // the AI doesn't write one for every innings
  })
}

export default function SummaryCard({ summary, ball, onOpen }: Innings & { onOpen: () => void }) {
  return (
    <section
      aria-label={`Innings ${ball.innings} in short`}
      className="ai-line mb-3 rounded-2xl bg-fill p-4"
    >
      <p className="mb-1.5 flex justify-between gap-3 text-xs font-medium text-faint">
        The story of innings {ball.innings}
        <span className="text-soft tabular-nums">
          {ball.score.battingTeam} {scoreText(ball.score)}
        </span>
      </p>
      <p className="line-clamp-3 text-pretty text-soft">{summary.text}</p>
      <div className="mt-3 flex items-center justify-between gap-3">
        <span className="text-xs text-faint">Professor Googly</span>
        <Button onClick={onOpen}>Watch the story</Button>
      </div>
    </section>
  )
}
