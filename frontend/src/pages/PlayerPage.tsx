import { Link, useParams } from 'react-router'
import { Panel, Table, Waiting } from '../components'
import PlayerName, { usePlayer } from '../features/PlayerName'
import type { Duel, Numbers, PlayerPage as Player } from '../lib/types'

const ROLES = { batter: 'Batter', bowler: 'Bowler', allrounder: 'All-rounder', keeper: 'Wicketkeeper' }

export default function PlayerPage() {
  const { id } = useParams()
  const { data: player, error, refetch } = usePlayer(Number(id))
  return (
    <div className="mx-auto max-w-6xl animate-arrive px-4 pt-4 pb-16">
      <Link to="/match/demo" className="inline-grid min-h-11 place-items-center text-sm text-soft hover:text-ink">
        ← Live match
      </Link>
      {player ? (
        <Profile player={player} />
      ) : (
        <Panel className="mt-4 p-5">
          <Waiting error={error} retry={refetch} lines={6} />
        </Panel>
      )}
    </div>
  )
}

function Profile({ player }: { player: Player }) {
  const { name, team, role, bats, bowls, knownFor, seasonNo, season, career } = player
  const facts = [ROLES[role], `bats ${bats}-handed`, bowls && `bowls ${bowls}`].filter(Boolean)
  return (
    <>
      <h1 className="mt-2 text-4xl font-semibold tracking-tight">{name}</h1>
      <p className="mt-1 text-soft">
        {team.name} · {facts.join(', ')}
      </p>
      <p className="mt-3 mb-6 max-w-prose text-soft">Known for: {knownFor}.</p>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Panel className="p-5">
          <h2 className="mb-4 font-semibold">In numbers</h2>
          <NumbersTable season={season} career={career} seasonNo={seasonNo} />
        </Panel>
        <Panel className="p-5">
          <h2 className="mb-2 font-semibold">Last matches</h2>
          <LastMatches player={player} />
        </Panel>
        {player.asBatter.length > 0 && (
          <Duels title={`${name} against each bowler`} other="Bowler" rows={player.asBatter} />
        )}
        {player.asBowler.length > 0 && (
          <Duels title={`${name} against each batter`} other="Batter" rows={player.asBowler} />
        )}
      </div>
    </>
  )
}

/** This season and everything, next to each other. Only the half this player does. */
function NumbersTable({ season, career, seasonNo }: { season: Numbers; career: Numbers; seasonNo: number }) {
  const row = (name: string, pick: (numbers: Numbers) => string | number | null | undefined) => ({
    key: name,
    cells: [name, pick(season) ?? '–', <b key="all" className="font-semibold text-ink">{pick(career) ?? '–'}</b>],
  })
  const rows = [row('Matches', (numbers) => numbers.matches)]
  if (career.batting) {
    rows.push(
      row('Runs', ({ batting }) => batting?.runs),
      row('Highest', ({ batting }) => batting?.highest),
      row('Average', ({ batting }) => batting?.average),
      row('Strike rate', ({ batting }) => batting?.strikeRate.toFixed(1)),
      row('Fifties', ({ batting }) => batting?.fifties),
      row('Fours and sixes', ({ batting }) => batting && `${batting.fours} and ${batting.sixes}`),
    )
  }
  if (career.bowling) {
    rows.push(
      row('Wickets', ({ bowling }) => bowling?.wickets),
      row('Best bowling', ({ bowling }) => bowling?.best),
      row('Economy', ({ bowling }) => bowling?.economy.toFixed(2)),
      row('Overs', ({ bowling }) => bowling?.overs),
    )
  }
  return <Table head={['', `Season ${seasonNo}`, 'All']} rows={rows} />
}

function LastMatches({ player }: { player: Player }) {
  const most = Math.max(...player.lastMatches.map((match) => match.runs), 1)
  return (
    <ul>
      {player.lastMatches.map((match) => (
        <li key={match.loopNo} className="border-t border-line first:border-0">
          <Link
            to={match.live ? '/match/demo' : `/match/demo/history/${match.loopNo}`}
            className="press -mx-2 grid grid-cols-[5.5rem_1fr_auto] items-center gap-3 rounded-lg px-2 py-2.5 text-sm tabular-nums hover:bg-fill"
          >
            <span className="text-soft">
              v {match.against}
              <span className="block text-xs text-faint">{match.live ? 'Live now' : `Match ${match.loopNo}`}</span>
            </span>
            {/* The bar is only for the eye: the numbers stand next to it */}
            <span className="h-1.5 rounded-full bg-fill" aria-hidden>
              <span className="block h-full rounded-full bg-ink" style={{ width: `${(match.runs / most) * 100}%` }} />
            </span>
            <span className="text-right">
              {match.batted ? (
                <>
                  <b className="font-semibold">
                    {match.runs}
                    {!match.out && '*'}
                  </b>{' '}
                  <span className="text-faint">({match.balls})</span>
                </>
              ) : (
                <span className="text-faint">did not bat</span>
              )}
              {match.overs !== '0.0' && (
                <span className="block text-soft">
                  {match.wickets}/{match.conceded}
                </span>
              )}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

const SHOWN = 8

function Duels({ title, other, rows }: { title: string; other: string; rows: Duel[] }) {
  return (
    <Panel className="p-5">
      <h2 className="mb-4 font-semibold">{title}</h2>
      <Table
        head={[other, 'Balls', 'Runs', 'Out', 'Runs per 100']}
        rows={rows.slice(0, SHOWN).map((row) => ({
          key: row.id,
          cells: [
            <span key="name" className="font-medium">
              <PlayerName {...row} /> <span className="font-normal text-faint">{row.team}</span>
            </span>,
            row.balls,
            <b key="runs" className="font-semibold text-ink">{row.runs}</b>,
            row.outs,
            row.balls ? Math.round((row.runs * 100) / row.balls) : '–',
          ],
        }))}
      />
    </Panel>
  )
}
