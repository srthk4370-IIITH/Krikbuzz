import { expect, test } from 'vitest'
import { rateRows, rowsOf } from './graphs'
import type { Graphs } from './types'

const innings = (number: number, team: string, totals: number[]) =>
  ({
    innings: number, team,
    worm: totals.map((total, index) => ({ over: index + 1, total })),
    manhattan: totals.map((total, index) => ({ over: index + 1, runs: total - (totals[index - 1] ?? 0) })),
  }) as Graphs['innings'][number]
const first = innings(1, 'CTC', Array.from({ length: 20 }, (_, index) => (index + 1) * 8)) // 160
const second = innings(2, 'GNG', [10, 20, 23])

test('a row for each over, and no zero for an over that was not bowled', () => {
  expect(rowsOf([first, second], 'worm')[1]).toEqual({ over: 2, CTC: 16, GNG: 20 })
  expect(rowsOf([first, second], 'manhattan')[2]).toEqual({ over: 3, CTC: 8, GNG: 3 })
  expect(rowsOf([first, second], 'worm')[5]).toEqual({ over: 6, CTC: 48 })
})

test('run rate, and what the chase needs. Not for the over that is still on', () => {
  const rows = rateRows([first, second])
  expect(rows[1]).toEqual({ over: 2, CTC: 8, GNG: 10, needed: 7.83 }) // 141 in 18 overs
  expect(rows[2]).toEqual({ over: 3, CTC: 8 })
  expect(rows[19]).toEqual({ over: 20, CTC: 8 })
  expect(rateRows([second])[0]).toEqual({ over: 1, GNG: 10 }) // no target yet
})
