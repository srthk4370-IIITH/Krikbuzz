import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Empty, Panel, QuietButton, Table, Waiting } from '../components'
import PlayerName from '../features/PlayerName'
import { api } from '../lib/api'
import { scoreText } from '../lib/stats'
import type { History, Season } from '../lib/types'

export default function SeasonPage() {
  const { data, error, refetch } = useQuery({
    queryKey: ['season'],
    queryFn: () => api<Season>('/api/season'),
    refetchInterval: 60_000,
  })
  return (
    <div className="mx-auto max-w-6xl animate-arrive px-4 pt-6 pb-16">
      <h1 className="mb-1 text-3xl font-semibold tracking-tight">Season {data?.seasonNo}</h1>
      <p className="mb-6 text-soft">Three gully teams, six matches, then it starts again.</p>
      <div className="grid items-start gap-4 lg:grid-cols-[1.35fr_1fr]">
        <div className="grid min-w-0 gap-4">
          <Panel className="p-5">
            {!data ? <Waiting error={error} retry={refetch} /> : <PointsTable table={data.table} />}
          </Panel>
          {data && (
            <div className="grid gap-4 sm:grid-cols-2">
              <Leaders title="Most runs" rows={data.topRuns.map((row) => ({ ...row, value: row.runs }))} />
              <Leaders
                title="Most wickets"
                rows={data.topWickets.map((row) => ({ ...row, value: row.wickets }))}
              />
            </div>
          )}
        </div>
        <Results />
      </div>
    </div>
  )
}

function PointsTable({ table }: { table: Season['table'] }) {
  return (
    <Table
      head={['Team', 'P', 'W', 'L', 'T', 'NRR', 'Pts']}
      rows={table.map((row) => ({
        key: row.team,
        cells: [
          <span key="name" className="font-medium">
            {row.name}
          </span>,
          row.played,
          row.won,
          row.lost,
          row.tied,
          row.netRunRate.toFixed(3),
          <strong key="points" className="font-semibold text-ink">
            {row.points}
          </strong>,
        ],
      }))}
    />
  )
}

type Leader = { id: number; name: string; team: string; value: number }

function Leaders({ title, rows }: { title: string; rows: Leader[] }) {
  return (
    <Panel className="p-5">
      <h2 className="mb-4 font-semibold">{title}</h2>
      {rows.length === 0 && <p className="text-sm text-soft">Nobody yet.</p>}
      <ol className="grid gap-3.5">
        {rows.map(({ id, name, team, value }, place) => (
          <li key={id} className="text-sm">
            <p className="mb-1.5 flex items-baseline justify-between gap-2">
              <span className="min-w-0 truncate">
                <PlayerName id={id} name={name} /> <span className="text-faint">{team}</span>
              </span>
              <span className="font-semibold tabular-nums">{value}</span>
            </p>
            <div className="h-1 rounded-full bg-fill-strong" aria-hidden>
              <div
                className={`h-full rounded-full transition-[width] duration-700 ease-out-soft ${place ? 'bg-white/45' : 'bg-six'}`}
                style={{ width: `${(value / rows[0].value) * 100}%` }}
              />
            </div>
          </li>
        ))}
      </ol>
    </Panel>
  )
}

function Results() {
  const { data, error, refetch, hasNextPage, fetchNextPage, isFetchingNextPage } = useInfiniteQuery({
    queryKey: ['history'],
    queryFn: ({ pageParam }) =>
      api<History>(`/api/matches/demo/history${pageParam ? `?before=${pageParam}` : ''}`),
    initialPageParam: 0,
    getNextPageParam: (page) => page.nextBefore,
  })
  const matches = data?.pages.flatMap((page) => page.matches) ?? []

  return (
    <Panel className="p-5">
      <h2 className="mb-2 font-semibold">Results</h2>
      {!data && <Waiting error={error} retry={refetch} />}
      {data && matches.length === 0 && <Empty>The first match is still on.</Empty>}
      <ul>
        {matches.map((match) => (
          <li key={match.loopNo} className="border-t border-line first:border-0">
            <Link
              to={`/match/demo/history/${match.loopNo}`}
              className="press -mx-2 block rounded-lg px-2 py-3 hover:bg-fill"
            >
              {match.result}
              <span className="mt-0.5 flex flex-wrap gap-x-3 text-sm text-faint tabular-nums">
                <span>Match {match.loopNo}</span>
                {match.scores.map((score) => (
                  <span key={score.battingTeam}>
                    {score.battingTeam} {scoreText(score)}
                  </span>
                ))}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {hasNextPage && (
        <QuietButton disabled={isFetchingNextPage} onClick={() => fetchNextPage()} className="mt-3 w-full">
          Earlier matches
        </QuietButton>
      )}
    </Panel>
  )
}
