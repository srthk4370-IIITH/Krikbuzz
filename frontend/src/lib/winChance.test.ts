import { expect, test } from 'vitest'
import type { WinPoint } from './types'
import { turningPoint, withPoint } from './winChance'

const point = (innings: number, over: number, chance: number): WinPoint => ({
  innings, over, chance, why: `over ${over}`,
})

test('the biggest jump, up or down, and never the end of the match', () => {
  const points = [point(1, 19, 50), point(1, 20, 62), point(2, 1, 60), point(2, 2, 35), point(2, 3, 0)]
  expect(turningPoint(points)).toEqual({ ...point(2, 2, 35), before: 60 })
})

test('a match that never turned', () => {
  expect(turningPoint([point(1, 1, 50), point(1, 2, 55), point(1, 3, 51)])).toBeNull()
  expect(turningPoint([])).toBeNull()
})

test('a new point goes to its place, and replaces an old one of the same over', () => {
  const old = { loopNo: 3, teams: ['CTC', 'TT'], points: [point(1, 1, 50), point(2, 1, 40)] }
  const chances = (one: WinPoint) => withPoint(old, one)!.points.map(({ chance }) => chance)
  expect(chances(point(1, 20, 45))).toEqual([50, 45, 40])
  expect(chances(point(2, 1, 30))).toEqual([50, 30])
  expect(withPoint(undefined, point(1, 1, 50))).toBeUndefined()
})
