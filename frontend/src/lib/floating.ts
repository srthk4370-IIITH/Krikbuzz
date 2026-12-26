import type { MatchState } from '../store/match'
import { batting, inningsBalls, overBalls, scoreText } from './stats'
import { kindOf, type Kind } from './shots'
import type { Ball } from './types'

// The floating score: a small window that stays on top of everything else. Two ways, because no
// browser has both:
//
//   a laptop    a real little window with our own page in it (Document Picture-in-Picture)
//   a phone     only videos can float there. So we draw the score on a canvas, make a video of it,
//               and let that float
//
// floatingNow() says what is in it, for both. features/Floating.tsx opens it.

export type Floating = {
  title: string // "CTC 126/4"
  overs: string
  situation: string // "Need 48 from 32"
  batters: { name: string; runs: number | null; balls: number }[]
  over: { text: string; kind: Kind }[]
  flash: { word: string; kind: Kind } | null // the newest ball was a big one
}

const last = (name: string) => name.split(' ').at(-1)!

export function floatingNow(match: Pick<MatchState, 'score' | 'balls' | 'batters'>): Floating | null {
  const { score, balls, batters } = match
  if (!score) return null
  const newest = balls[0]
  // Between two innings the score is already the new one, and the newest ball still an old one
  const innings =
    newest && score.overs !== '0.0' ? inningsBalls(balls, newest.loopNo, newest.innings) : null
  const left = score.target === null ? null : Math.max(score.target - score.runs, 0)
  return {
    title: `${score.battingTeam} ${scoreText(score)}`,
    overs: score.overs,
    situation:
      left === null ? `Run rate ${score.runRate.toFixed(2)}` : left === 0 ? 'Target reached' : `Needs ${left} to win`,
    batters: batters
      .toSorted((a, b) => a.id - b.id) // or they change places after every single
      .map(({ id, name }) => {
        const own = innings && batting(innings, id)
        return { name: last(name), runs: own?.runs ?? null, balls: own?.balls ?? 0 }
      }),
    over: overBalls(balls).map((ball) => ({ text: ballText(ball), kind: kindOf(ball) })),
    flash: newest ? flashOf(newest) : null,
  }
}

/** "4", "W", "Wd", "2Nb": one ball in a few letters. */
export function ballText(ball: Ball): string {
  const runs = ball.runsBat + ball.extras
  if (ball.wicket) return 'W'
  if (ball.extraType === 'wide') return runs > 1 ? `${runs}Wd` : 'Wd'
  if (ball.extraType === 'noball') return runs > 1 ? `${runs}Nb` : 'Nb'
  return String(runs)
}

function flashOf(ball: Ball): Floating['flash'] {
  const kind = kindOf(ball)
  const word = { wicket: 'Out', six: 'Six', four: 'Four', run: '', dot: '' }[kind]
  return word ? { word, kind } : null
}

// ---------- The video for phones ----------

const WIDTH = 640
const HEIGHT = 360
const FLASH = 1800 // ms
// The same colours as in index.css. A canvas can't read those
const COLOUR: Record<Kind, string> = {
  dot: '#1b1f1d', run: '#2c312e', four: '#62d394', six: '#f6c550', wicket: '#ff6a5e',
}
const font = (size: number, weight = 600) => `${weight} ${size}px "Archivo Variable", sans-serif`

export function drawFloating(paint: CanvasRenderingContext2D, now: Floating, flash: boolean) {
  const word = flash ? now.flash : null
  paint.fillStyle = word ? COLOUR[word.kind] : '#050706'
  paint.fillRect(0, 0, WIDTH, HEIGHT)
  paint.textBaseline = 'middle'
  if (word) {
    paint.fillStyle = '#050706'
    paint.textAlign = 'center'
    paint.font = font(150, 800)
    paint.fillText(word.word.toUpperCase(), WIDTH / 2, 150)
    paint.font = font(54)
    paint.fillText(now.title, WIDTH / 2, 280)
    return
  }
  // Large: on a phone the whole thing is as big as two thumbs
  paint.textAlign = 'left'
  paint.fillStyle = '#f3f4ee'
  paint.font = font(92, 750)
  paint.fillText(now.title, 32, 84, WIDTH - 64)
  paint.fillStyle = '#a5aaa3'
  paint.font = font(44, 500)
  paint.fillText(`${now.overs} overs · ${now.situation}`, 32, 174, WIDTH - 64)
  // The last 7 balls: an over with wides can have more, and there is no room for them
  now.over.slice(-7).forEach(({ text, kind }, place) => {
    const x = 32 + place * 83
    paint.fillStyle = COLOUR[kind]
    paint.beginPath()
    paint.roundRect(x, 244, 72, 72, 18)
    paint.fill()
    paint.fillStyle = kind === 'dot' || kind === 'run' ? '#f3f4ee' : '#050706'
    paint.textAlign = 'center'
    paint.font = font(38, 700)
    paint.fillText(text, x + 36, 282, 64)
  })
}

/** A video that shows the score. Call show() with every change. */
export function makeVideo() {
  const canvas = document.createElement('canvas')
  canvas.width = WIDTH
  canvas.height = HEIGHT
  const paint = canvas.getContext('2d')!
  const video = document.createElement('video')
  video.muted = true
  video.playsInline = true
  video.srcObject = canvas.captureStream()
  const [track] = (video.srcObject as MediaStream).getVideoTracks() as (MediaStreamTrack & {
    requestFrame?: () => void
  })[]
  let shown: Floating | null = null
  let flashing: ReturnType<typeof setTimeout> | undefined

  function draw(flash: boolean) {
    if (!shown) return
    drawFloating(paint, shown, flash)
    // In a tab that nobody sees, the browser doesn't notice by itself that the canvas has changed
    track.requestFrame?.()
  }
  return {
    video,
    show(now: Floating, isNewBall: boolean) {
      shown = now
      clearTimeout(flashing)
      const flash = isNewBall && now.flash !== null
      draw(flash)
      if (flash) flashing = setTimeout(() => draw(false), FLASH)
    },
    stop() {
      clearTimeout(flashing)
      track.stop()
    },
  }
}
