import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Table, Waiting } from '../components'
import { api } from '../lib/api'
import type { History, Season } from '../lib/types'

export default function SeasonPage() {
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <SeasonTables />
      <Results />
    </div>
  )
}

function SeasonTables() {
  const { data, error, refetch } = useQuery({
    queryKey: ['season'],
    queryFn: () => api<Season>('/api/season'),
    refetchInterval: 60_000,
  })
  return (
    <section className="grid gap-4 rounded bg-white p-4">
      <h1 className="text-xl font-bold">Season {data?.seasonNo}</h1>
      {!data ? (
        <Waiting error={error} retry={refetch} />
      ) : (
        <>
          <Table
            head={['Team', 'P', 'W', 'L', 'T', 'NRR', 'Points']}
            rows={data.table.map((row) => ({
              key: row.team,
              cells: [
                row.name,
                row.played,
                row.won,
                row.lost,
                row.tied,
                row.netRunRate.toFixed(3),
                <strong key="points">{row.points}</strong>,
              ],
            }))}
          />
          <Table
            head={['Most runs', 'Runs']}
            rows={data.topRuns.map(({ id, name, team, runs }) => ({
              key: id,
              cells: [`${name} (${team})`, runs],
            }))}
          />
          <Table
            head={['Most wickets', 'Wickets']}
            rows={data.topWickets.map(({ id, name, team, wickets }) => ({
              key: id,
              cells: [`${name} (${team})`, wickets],
            }))}
          />
        </>
      )}
    </section>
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
    <section className="rounded bg-white p-4">
      <h2 className="mb-2 font-bold">Results</h2>
      {!data && <Waiting error={error} retry={refetch} />}
      {data && matches.length === 0 && <p>No match has ended yet.</p>}
      <ul>
        {matches.map((match) => (
          <li key={match.loopNo} className="border-t border-stone-200 py-2">
            <Link to={`/match/demo/history/${match.loopNo}`} className="underline">
              Match {match.loopNo}: {match.result}
            </Link>
            <span className="block text-sm tabular-nums">
              {match.scores
                .map(({ battingTeam, runs, wickets }) => `${battingTeam} ${runs}/${wickets}`)
                .join(', ')}
            </span>
          </li>
        ))}
      </ul>
      {hasNextPage && (
        <button
          disabled={isFetchingNextPage}
          onClick={() => fetchNextPage()}
          className="mt-2 min-h-11 cursor-pointer underline"
        >
          Older matches
        </button>
      )}
    </section>
  )
}
