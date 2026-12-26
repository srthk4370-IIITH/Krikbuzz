import type { Kind, Shot } from './shots'

// The cricket ground: dots on a canvas, seen by a camera that never stands quite still.
//
//   const ground = new Ground(canvas)
//   ground.moveTo({ top: 220, right: 380, bottom: 100, left: 380 })    keep it clear of the panels.
//                                The next call flies there, once around the ground
//   ground.shots = [...]         the lines that stay: a wagon wheel
//   ground.play(shot)            one ball, live
//   ground.sweep()               a soft light runs over the grass and up the stands
//   ground.enter()               the floodlights go on, the dots fly together, the camera comes down
//
// Its world: the middle of the pitch is 0, x goes right, y towards us, z up. 1 is the boundary.
// No library: it is only a few thousand small squares per frame. To save a phone's battery it draws
// fewer dots on a small screen, and only 15 frames a second while no ball is moving.

type Rgb = [number, number, number]
type Dot = { x: number; y: number; z: number; from: [number, number, number]; delay: number }
type Seat = Dot & { angle: number }
export type Inset = { top: number; right: number; bottom: number; left: number }

const INK: Rgb = [243, 244, 238]
const COLOUR: Record<Kind, Rgb> = {
  dot: [170, 180, 172],
  run: [205, 212, 204],
  four: [98, 211, 148],
  six: [246, 197, 80],
  wicket: [255, 106, 94],
}
const BATTER = -0.13 // where the batter stands, on the y axis
const DELIVERY = 260 // ms from the bowler to the bat
const FLIGHT: Record<Kind, number> = { dot: 420, run: 700, four: 850, six: 1250, wicket: 420 }
const HEIGHT: Record<Kind, number> = { dot: 0.01, run: 0.03, four: 0.09, six: 0.62, wicket: 0.01 }
const ENTER = 2600
const REST = 66 // ms between two frames of the slow drift: it moves less than half a pixel in that
const MOVE = 1500 // ms to fly to another place
const SWEEP = 2200
const PUSH = 2400 // ms the camera leans in after a four, a six or a wicket

const rgba = ([r, g, b]: Rgb, alpha: number) => `rgba(${r},${g},${b},${alpha})`
const clamp = (value: number) => Math.min(1, Math.max(0, value))
const easeOut = (t: number) => 1 - (1 - t) ** 3
const easeInOut = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2)
const mix = (a: number, b: number, t: number) => a + (b - a) * t

// The same "random" numbers on every visit
function randomNumbers(seed: number) {
  return () => {
    seed = (seed * 16807) % 2147483647
    return seed / 2147483647
  }
}

export class Ground {
  shots: Shot[] = []

  private canvas: HTMLCanvasElement
  private paint: CanvasRenderingContext2D
  private field: Dot[][] = [[], [], []] // by brightness: drawing one colour at a time is fast
  private seats: Seat[][] = [[], [], [], []]
  private glow = document.createElement('canvas')
  private small = innerWidth < 700
  private calm = matchMedia('(prefers-reduced-motion: reduce)').matches

  private width = 0
  private height = 0
  private frame = 0
  private pause: ReturnType<typeof setTimeout> | undefined
  private lastFrame = 0
  private visible = true
  private watchers: (() => void)[] = []

  private to: Inset | null = null // where it is, or where it flies to
  private from: Inset | null = null
  private moved = -Infinity // when the flight began
  private way = 1 // the direction of the next flight: there, and back the other way
  private swept = -Infinity
  private entered = -Infinity // when enter() was called. -Infinity: it is over
  private current: Shot | null = null
  private started = 0
  private lean = 0 // how far the camera leans in right now. It follows push()
  private turn = 0 // how far the fan has turned the ground
  private spin = 0 // how fast it is still turning, after letting go
  private held: { id: number; x: number; time: number } | null = null

  // This frame's camera
  private sinYaw = 0
  private cosYaw = 1
  private sinPitch = 0.6
  private cosPitch = 0.8
  private size = 100
  private middleX = 0
  private middleY = 0

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas
    this.paint = canvas.getContext('2d')!
    this.plant()
    this.makeGlow()

    const size = new ResizeObserver(() => this.resize())
    size.observe(canvas)
    // Nobody sees it (another tab, or scrolled away on a phone): don't use up the battery
    const sight = new IntersectionObserver(([entry]) => {
      this.visible = entry.isIntersecting
      this.wake()
    })
    sight.observe(canvas)
    const wake = () => this.wake()
    document.addEventListener('visibilitychange', wake)
    this.watchers.push(
      () => size.disconnect(),
      () => sight.disconnect(),
      () => document.removeEventListener('visibilitychange', wake),
    )
    this.listenToFingers()
    this.resize()
  }

  destroy() {
    this.sleep()
    for (const stop of this.watchers) stop()
  }

  enter() {
    if (!this.calm) this.entered = performance.now()
    this.wake()
  }

  skip() {
    this.entered = -Infinity
  }

  /** The first time it is just there. After that, the camera flies. */
  moveTo(inset: Inset) {
    const now = performance.now()
    if (this.to && !this.calm) {
      this.from = this.place(now)
      this.moved = now
      this.way = -this.way
    }
    this.to = inset
    this.wake()
  }

  sweep() {
    if (!this.calm) this.swept = performance.now()
    this.wake()
  }

  private place(now: number): Inset {
    const to = this.to ?? { top: 0, right: 0, bottom: 0, left: 0 }
    const t = easeInOut(clamp((now - this.moved) / MOVE))
    if (!this.from || t === 1) return to
    const { from } = this
    return {
      top: mix(from.top, to.top, t),
      right: mix(from.right, to.right, t),
      bottom: mix(from.bottom, to.bottom, t),
      left: mix(from.left, to.left, t),
    }
  }

  /** One ball: from the bowler to the bat, and away. */
  play(shot: Shot) {
    this.current = shot
    this.started = this.calm ? -Infinity : performance.now()
    this.wake()
  }

  // ---------- Building it ----------

  private plant() {
    const random = randomNumbers(11)
    const scattered = (): [number, number, number] => {
      const angle = random() * Math.PI * 2
      const far = 1.2 + random() * 1.8
      return [Math.cos(angle) * far, Math.sin(angle) * far, random() * 1.6]
    }
    const step = this.small ? 0.06 : 0.042
    for (let x = -1; x <= 1; x += step) {
      for (let y = -1; y <= 1; y += step) {
        const far = Math.hypot(x, y)
        if (far > 0.985 || (Math.abs(x) < 0.05 && Math.abs(y) < 0.2)) continue
        // Mown in stripes, and brighter in the middle, where the lights meet
        const stripe = Math.floor((x + 1) / 0.21) % 2
        const level = Math.min(2, stripe + (far < 0.5 ? 1 : 0))
        this.field[level].push({ x, y, z: 0, from: scattered(), delay: far * 0.5 })
      }
    }
    const rows = this.small ? 6 : 9
    for (let row = 0; row < rows; row++) {
      const far = 1.13 + (row * 0.378) / rows
      const count = Math.round(far * (this.small ? 130 : 190))
      for (let seat = 0; seat < count; seat++) {
        if (random() < 0.22) continue // not everybody came
        const angle = (seat / count) * Math.PI * 2 + random() * 0.012
        this.seats[Math.floor(random() * 4)].push({
          x: Math.cos(angle) * far,
          y: Math.sin(angle) * far,
          z: 0.05 + (row * 0.306) / rows,
          angle,
          from: scattered(),
          delay: 0.35 + random() * 0.35,
        })
      }
    }
  }

  private makeGlow() {
    this.glow.width = this.glow.height = 128
    const paint = this.glow.getContext('2d')!
    const light = paint.createRadialGradient(64, 64, 0, 64, 64, 64)
    light.addColorStop(0, 'rgba(255,255,250,1)')
    light.addColorStop(0.05, 'rgba(252,253,244,.85)')
    light.addColorStop(0.12, 'rgba(236,246,238,.3)')
    light.addColorStop(0.28, 'rgba(214,234,222,.09)')
    light.addColorStop(0.6, 'rgba(200,226,212,.02)')
    light.addColorStop(1, 'rgba(200,226,212,0)')
    paint.fillStyle = light
    paint.fillRect(0, 0, 128, 128)
  }

  private resize() {
    const { width, height } = this.canvas.getBoundingClientRect()
    const sharp = Math.min(devicePixelRatio, this.small ? 1.5 : 2)
    this.width = width
    this.height = height
    this.canvas.width = Math.round(width * sharp)
    this.canvas.height = Math.round(height * sharp)
    this.paint.setTransform(sharp, 0, 0, sharp, 0, 0)
    this.wake()
  }

  // ---------- Turning it by hand ----------

  private listenToFingers() {
    const { canvas } = this
    const down = (event: PointerEvent) => {
      canvas.setPointerCapture(event.pointerId)
      this.held = { id: event.pointerId, x: event.clientX, time: event.timeStamp }
      this.spin = 0
    }
    const move = (event: PointerEvent) => {
      if (this.held?.id !== event.pointerId) return
      const angle = (this.held.x - event.clientX) / (this.size * 1.4)
      const time = Math.max(event.timeStamp - this.held.time, 1)
      this.turn += angle
      this.spin = mix(this.spin, angle / time, 0.4)
      this.held = { id: event.pointerId, x: event.clientX, time: event.timeStamp }
      this.wake()
    }
    const up = (event: PointerEvent) => {
      if (this.held?.id !== event.pointerId) return
      if (event.timeStamp - this.held.time > 80) this.spin = 0 // it was held still before
      this.held = null
      this.wake()
    }
    canvas.addEventListener('pointerdown', down)
    canvas.addEventListener('pointermove', move)
    canvas.addEventListener('pointerup', up)
    canvas.addEventListener('pointercancel', up)
  }

  // ---------- Every frame ----------

  private sleep() {
    cancelAnimationFrame(this.frame)
    clearTimeout(this.pause)
  }

  private wake() {
    this.sleep()
    if (this.visible && document.visibilityState === 'visible') {
      this.frame = requestAnimationFrame((now) => this.tick(now))
    }
  }

  private tick(now: number) {
    const { current } = this
    const flying = current && now - this.started < DELIVERY + FLIGHT[current.kind] + 700
    const busy = this.held || this.spin || flying || now - this.entered < ENTER || now - this.moved < MOVE || now - this.swept < SWEEP || this.push(now) > 0 || this.lean > 0.002
    this.draw(now, Math.min(now - this.lastFrame, 100))
    this.lastFrame = now
    const next = () => (this.frame = requestAnimationFrame((time) => this.tick(time)))
    if (busy) next()
    else if (!this.calm) this.pause = setTimeout(next, REST)
  }

  /** 0 to 1 and back to 0: how far the camera leans in, after something big. */
  private push(now: number): number {
    const kind = this.current?.kind
    if (this.calm || !kind || kind === 'dot' || kind === 'run') return 0
    const t = (now - this.started - DELIVERY) / PUSH
    return t > 0 && t < 1 ? Math.sin(Math.PI * easeOut(t)) : 0
  }

  private aim(now: number, passed: number) {
    if (!this.held) {
      this.turn += this.spin * passed
      this.spin *= 0.996 ** passed // like a scroll that runs out
      if (Math.abs(this.spin) < 0.00002) this.spin = 0
      if (!this.spin) this.turn *= 0.9997 ** passed // and slowly back to the usual view
    }
    const arrival = easeInOut(clamp((now - this.entered) / ENTER))
    const drift = this.calm ? 0 : Math.sin(now / 9000) * 0.13
    // A flight goes once around the ground, and in the middle of it we look from high above
    const flight = easeInOut(clamp((now - this.moved) / MOVE))
    // Never at once: a replay can begin or end while the camera still leans in, and it would jump
    this.lean += (this.push(now) - this.lean) * (1 - 0.988 ** passed)
    const push = this.lean
    const yaw = this.turn + drift + mix(-0.9, 0, arrival) + this.way * flight * Math.PI * 2
    const pitch = mix(0.16, 0.6, arrival) + Math.sin(flight * Math.PI) * 0.5 - push * 0.07
    this.sinYaw = Math.sin(yaw)
    this.cosYaw = Math.cos(yaw)
    this.sinPitch = Math.sin(pitch)
    this.cosPitch = Math.cos(pitch)

    const { top, right, bottom, left } = this.place(now)
    const wide = this.width - left - right
    const high = this.height - top - bottom
    const fits = Math.max(Math.min(wide / 2.95, high / 1.6), 24)
    this.size = fits * mix(1.5, 1, arrival) * (1 + push * 0.09)
    this.middleX = left + wide / 2
    this.middleY = top + high * 0.545 + mix(high * 0.12, 0, arrival)
  }

  /** From the world to the screen. Gives [x, y, how near]. */
  private see(x: number, y: number, z: number): [number, number, number] {
    const across = x * this.cosYaw - y * this.sinYaw
    const along = x * this.sinYaw + y * this.cosYaw
    const near = 5 / (5 - along * this.cosPitch - z * this.sinPitch)
    return [
      this.middleX + across * near * this.size,
      this.middleY + (along * this.sinPitch - z * this.cosPitch) * near * this.size,
      near,
    ]
  }

  private draw(now: number, passed: number) {
    this.aim(now, passed)
    const { paint } = this
    paint.clearRect(0, 0, this.width, this.height)
    const since = clamp((now - this.entered) / ENTER)

    this.drawLights(since)
    this.drawDots(since, now)
    this.drawLines(easeOut(clamp(since * 1.8)))
    if (since > 0.75) {
      const alpha = clamp((since - 0.75) * 4)
      for (const shot of this.shots) if (shot.seq !== this.current?.seq) this.drawTrace(shot, alpha)
      if (this.current) this.drawBall(this.current, now - this.started)
    }
  }

  private drawLights(since: number) {
    const { paint } = this
    // Each of the four goes on by itself, with a short flicker
    const on = [0, 1, 2, 3].map((number) => {
      const t = (since - 0.08 - number * 0.13) * 14
      return t < 0 ? 0 : t < 1 ? (Math.sin(t * 22) > 0 ? 0.7 : 0.15) : 1
    })
    const all = on.reduce<number>((sum, light) => sum + light, 0) / 4

    // The light on the grass
    const [x, y] = this.see(0, 0, 0)
    paint.save()
    paint.translate(x, y)
    paint.scale(1, this.sinPitch)
    const grass = paint.createRadialGradient(0, 0, 0, 0, 0, this.size * 1.5)
    grass.addColorStop(0, rgba([126, 206, 152], 0.36 * all))
    grass.addColorStop(0.62, rgba([74, 150, 104], 0.2 * all))
    grass.addColorStop(0.7, rgba([70, 140, 104], 0.07 * all)) // it ends at the boundary, almost
    grass.addColorStop(1, rgba([60, 120, 90], 0))
    paint.fillStyle = grass
    paint.fillRect(-this.size * 1.6, -this.size * 1.6, this.size * 3.2, this.size * 3.2)
    paint.restore()

    paint.save()
    paint.globalCompositeOperation = 'lighter'
    for (const [number, angle] of [-142, -38, 38, 142].entries()) {
      const far = 1.62
      const px = Math.cos((angle * Math.PI) / 180) * far
      const py = Math.sin((angle * Math.PI) / 180) * far
      const [footX, footY] = this.see(px, py, 0.3)
      const [topX, topY, near] = this.see(px, py, 0.68)
      paint.strokeStyle = rgba(INK, 0.16)
      paint.lineWidth = 1
      paint.beginPath()
      paint.moveTo(footX, footY)
      paint.lineTo(topX, topY)
      paint.stroke()
      const glow = this.size * 0.95 * near
      paint.globalAlpha = on[number] * 0.85
      paint.drawImage(this.glow, topX - glow / 2, topY - glow / 2, glow, glow)
      paint.globalAlpha = 1
    }
    paint.restore()
  }

  private drawDots(since: number, now: number) {
    const { paint, current } = this
    const together = since < 1
    const dotSize = Math.max(this.size / (this.small ? 110 : 150), 1)
    // The same sums as in see(), written out: this runs for every dot in every frame, and an
    // array for each answer would cost more time than the sums
    const { sinYaw, cosYaw, sinPitch, cosPitch, middleX, middleY, size } = this
    const put = (dot: Dot) => {
      let { x, y, z } = dot
      if (together) {
        const t = easeOut(clamp(since * 1.9 - dot.delay))
        x = mix(dot.from[0], x, t)
        y = mix(dot.from[1], y, t)
        z = mix(dot.from[2], z, t)
      }
      const along = x * sinYaw + y * cosYaw
      const near = 5 / (5 - along * cosPitch - z * sinPitch)
      const side = dotSize * near
      paint.fillRect(
        middleX + (x * cosYaw - y * sinYaw) * near * size - side / 2,
        middleY + (along * sinPitch - z * cosPitch) * near * size - side / 2,
        side,
        side,
      )
    }
    const shine = clamp(since * 3)
    this.field.forEach((dots, level) => {
      paint.fillStyle = rgba([196, 226, 204], [0.3, 0.48, 0.7][level] * shine)
      for (const dot of dots) put(dot)
    })

    // Cameras go off in the stands: a few at any time, many after something big
    if (!this.calm && since === 1) {
      const all = this.seats[0]
      const push = this.push(now)
      for (let i = 0; i < (this.small ? 4 : 7) + push * 60; i++) {
        const turn = now / 420 + i * 0.37
        const seat = all[(Math.floor(turn) * 131 + i * 977) % all.length]
        const [x, y, near] = this.see(seat.x, seat.y, seat.z)
        const side = dotSize * near * 2.1
        paint.fillStyle = rgba([255, 255, 255], 0.95 * (1 - (turn % 1)) ** 2)
        paint.fillRect(x - side / 2, y - side / 2, side, side)
      }
    }

    // The end of an over: a ring of light runs outwards, over the grass and up the stands
    const swept = (now - this.swept) / SWEEP
    if (swept < 1) {
      paint.fillStyle = rgba([226, 246, 234], 0.75 * (1 - swept))
      for (const dots of [...this.field, ...this.seats]) {
        for (const dot of dots) {
          if (Math.abs(Math.hypot(dot.x, dot.y) - easeOut(swept) * 1.6) < 0.045) put(dot)
        }
      }
    }

    // A wicket: a red ring runs over the grass
    const age = current ? (now - this.started - DELIVERY) / 1000 : 9
    if (current?.kind === 'wicket' && age > 0 && age < 1.3) {
      paint.fillStyle = rgba(COLOUR.wicket, 0.95 * (1 - age / 1.3))
      for (const dot of this.field.flat()) {
        if (Math.abs(Math.hypot(dot.x, dot.y - BATTER) - age * 0.95) > 0.05) continue
        const [x, y, near] = this.see(dot.x, dot.y, 0)
        const side = dotSize * near * 2
        paint.fillRect(x - side / 2, y - side / 2, side, side)
      }
    }

    // The stands. After a boundary, a wave runs through the crowd from where the ball landed
    this.seats.forEach((seats, level) => {
      paint.fillStyle = rgba(INK, [0.2, 0.34, 0.52, 0.85][level] * shine)
      for (const seat of seats) put(seat)
    })
    const landed = age - (current ? FLIGHT[current.kind] / 1000 : 0) * 0.85
    if (current && (current.kind === 'six' || current.kind === 'four') && landed > 0 && landed < 1.5) {
      const home = Math.atan2(current.y, current.x)
      const strength = (current.kind === 'six' ? 1 : 0.65) * (1 - landed / 1.5)
      paint.fillStyle = rgba(COLOUR[current.kind], strength)
      for (const seat of this.seats.flat()) {
        const away = Math.abs(Math.atan2(Math.sin(seat.angle - home), Math.cos(seat.angle - home)))
        const wave = 1 - Math.abs(away - landed * 2.3) * 2.6
        if (wave <= 0) continue
        const [x, y, near] = this.see(seat.x, seat.y, seat.z + wave * 0.045) // they jump up
        const side = dotSize * near * (1 + wave)
        paint.fillRect(x - side / 2, y - side / 2, side, side)
      }
    }
  }

  private ring(radius: number, part = 1) {
    const { paint } = this
    paint.beginPath()
    for (let i = 0; i <= 96 * part; i++) {
      const angle = (i / 96) * Math.PI * 2 - Math.PI / 2
      const [x, y] = this.see(Math.cos(angle) * radius, Math.sin(angle) * radius, 0)
      if (i) paint.lineTo(x, y)
      else paint.moveTo(x, y)
    }
    paint.stroke()
  }

  private drawLines(part: number) {
    const { paint } = this
    // The rope shines a little: wide and faint first, then the line itself
    for (const [width, alpha] of [[9, 0.05], [4, 0.1], [1.4, 0.8]]) {
      paint.lineWidth = width
      paint.strokeStyle = rgba([226, 246, 234], alpha)
      this.ring(1, part)
    }
    paint.lineWidth = 1
    paint.strokeStyle = rgba(INK, 0.2)
    paint.setLineDash([3, 5])
    this.ring(0.5, part)
    paint.setLineDash([])

    // The pitch, with a crease and three stumps at each end
    paint.beginPath()
    for (const [x, y] of [[-0.034, -0.17], [0.034, -0.17], [0.034, 0.17], [-0.034, 0.17]]) {
      paint.lineTo(...(this.see(x, y, 0).slice(0, 2) as [number, number]))
    }
    paint.fillStyle = rgba([222, 206, 168], 0.42 * part)
    paint.fill()
    paint.strokeStyle = rgba(INK, 0.9 * part)
    for (const y of [-0.145, 0.145]) {
      for (const x of [-0.011, 0, 0.011]) {
        const [footX, footY] = this.see(x, y, 0)
        const [topX, topY] = this.see(x, y, 0.055)
        paint.beginPath()
        paint.moveTo(footX, footY)
        paint.lineTo(topX, topY)
        paint.stroke()
      }
    }
  }

  /** A point of the shot's flight. t goes from 0 (the bat) to 1 (the end). */
  private flight(shot: Shot, t: number): [number, number, number] {
    const up = HEIGHT[shot.kind] * 4 * t * (1 - t) + (shot.kind === 'six' ? 0.12 * t : 0)
    return this.see(shot.x * t, mix(BATTER, shot.y, t), up)
  }

  private curve(shot: Shot, from: number, to: number) {
    const { paint } = this
    paint.beginPath()
    for (let i = 0; i <= 22; i++) {
      const [x, y] = this.flight(shot, mix(from, to, i / 22))
      if (i) paint.lineTo(x, y)
      else paint.moveTo(x, y)
    }
    paint.stroke()
  }

  private drawTrace(shot: Shot, alpha: number) {
    if (!shot.region || shot.kind === 'dot') return
    const big = shot.kind === 'four' || shot.kind === 'six'
    this.paint.lineWidth = big ? 1.2 : 0.8
    this.paint.strokeStyle = rgba(COLOUR[shot.kind], (big ? 0.42 : 0.15) * alpha)
    this.curve(shot, 0, 1)
  }

  private drawBall(shot: Shot, age: number) {
    const { paint } = this
    if (age < DELIVERY) {
      const t = age / DELIVERY
      const [x, y] = this.see(0, mix(0.145, BATTER, t), 0.05 + 0.04 * Math.abs(Math.cos(t * 4)))
      paint.fillStyle = rgba(INK, 1)
      paint.beginPath()
      paint.arc(x, y, Math.max(this.size / 85, 1.8), 0, 7)
      paint.fill()
      return
    }
    if (!shot.region) return // a wide, or bowled: the ball stays here
    const t = easeOut(clamp((age - DELIVERY) / FLIGHT[shot.kind]))
    const colour = COLOUR[shot.kind]

    // Its shadow on the grass gives the flight a height
    if (shot.kind === 'six' && t < 1) {
      const [x, y] = this.see(shot.x * t, mix(BATTER, shot.y, t), 0)
      paint.fillStyle = 'rgba(0,0,0,.6)'
      paint.beginPath()
      paint.ellipse(x, y, this.size / 55, this.size / 110, 0, 0, 7)
      paint.fill()
    }
    paint.lineCap = 'round'
    paint.lineWidth = 5
    paint.strokeStyle = rgba(colour, 0.16)
    this.curve(shot, 0, t)
    paint.lineWidth = 1.8
    paint.strokeStyle = rgba(colour, 0.95)
    this.curve(shot, 0, t)

    const [x, y] = this.flight(shot, t)
    paint.fillStyle = rgba(INK, 1)
    paint.beginPath()
    paint.arc(x, y, Math.max(this.size / 80, 2.2), 0, 7)
    paint.fill()

    if (t === 1) {
      const after = clamp((age - DELIVERY - FLIGHT[shot.kind]) / 700)
      if (after < 1) {
        paint.lineWidth = 1.4
        paint.strokeStyle = rgba(colour, 1 - after)
        paint.beginPath()
        paint.ellipse(x, y, 4 + after * 20, (4 + after * 20) * this.sinPitch, 0, 0, 7)
        paint.stroke()
      }
      if (this.size < 90) return // too small for a word
      paint.fillStyle = rgba(INK, 0.8 * after)
      paint.font = '500 12px "Archivo Variable", sans-serif'
      paint.textAlign = 'center'
      paint.fillText(shot.region, x, y + (shot.y < 0 ? -11 : 20))
    }
  }
}
