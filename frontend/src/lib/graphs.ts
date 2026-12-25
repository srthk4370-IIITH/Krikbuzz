import type { Graphs } from './types'

type Innings = Graphs['innings'][number]
export type Row = Record<string, number> // { over: 3, CTC: 21, GNG: 18 }

/** One row for each over, with a column for each team: what the chart package wants. */
export function rowsOf(innings: Innings[], kind: 'manhattan' | 'worm'): Row[] {
  return Array.from({ length: 20 }, (_, index) => {
    const row: Row = { over: index + 1 }
    for (const { team, manhattan, worm } of innings) {
      const value = kind === 'worm' ? worm[index]?.total : manhattan[index]?.runs
      if (value !== undefined) row[team] = value
    }
    return row
  })
}

/** Runs per over so far, after each over. For the chase also "needed": the rate for the rest. */
export function rateRows(innings: Innings[]): Row[] {
  const target = innings.length === 2 ? innings[0].worm.at(-1)!.total + 1 : null
  return Array.from({ length: 20 }, (_, index) => {
    const over = index + 1
    const row: Row = { over }
    for (const { innings: number, team, worm } of innings) {
      // The last over may not be complete, and then the division is wrong. So we leave it out
      if (over >= worm.length && over < 20) continue
      const total = worm[index]?.total
      if (total === undefined) continue
      row[team] = Number((total / over).toFixed(2))
      if (number === 2 && target && over < 20) {
        row.needed = Number((Math.max(target - total, 0) / (20 - over)).toFixed(2))
      }
    }
    return row
  })
}
