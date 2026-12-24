/** The three stunt games: their courses in the sky, how a vehicle moves on them and through the air, and what counts. No graphics in here, so that scripts/stunts.mjs can try every vehicle. */
import { hold, type Input, type Machine } from './driver.ts'

export type Game = 'jump' | 'bridge' | 'loop'
export type V3 = [number, number, number]
/** What the player holds down. */
export type Pilot = Input & { nitro: boolean }
export type Pad = { s: number; d: number; half: number; long: number }
type Frame = { p: V3; t: V3; u: V3; l: V3 }

const G = 9.81
const TAU = 2 * Math.PI
export const BUS = { deep: 2.6, every: 2.9, top: 3.12, from: 5 } // metres: its width, from one to the next, the roof, and from the ramp to the first
export const FEET = 3.281
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
const smooth = (t: number) => t * t * (3 - 2 * t)
const add = (a: V3, b: V3, k = 1): V3 => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k]
const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
const unit = (a: V3): V3 => {
  const l = Math.hypot(...a) || 1
  return [a[0] / l, a[1] / l, a[2] / l]
}
/** v turned about a unit axis, as the right hand's fingers curl. */
const turned = (v: V3, axis: V3, a: number): V3 => {
  const [c, s] = [Math.cos(a), Math.sin(a)]
  return add(add([v[0] * c, v[1] * c, v[2] * c], cross(axis, v), s), axis, dot(axis, v) * (1 - c))
}

type Piece = {
  /** Radians over its whole length: to the left, up, and how far it leans into the bend in its middle. */
  left?: number
  up?: number
  bank?: number
  /** Metres it moves to the left on the way, so that a loop does not end where it began. */
  shift?: number
  /** And metres it rises. */
  climb?: number
  /** One roll about its own length, round the inside of a tube that wide. */
  barrel?: number
  half?: number
  gap?: boolean
  rail?: boolean
}

/** A ribbon through the sky with a sample every metre. */
export class Course {
  p: V3[] = []
  t: V3[] = []
  u: V3[] = []
  l: V3[] = []
  half: number[] = []
  solid: boolean[] = []
  rail: boolean[] = []
  pads: Pad[] = []
  /** Where time is taken, or where the gaps begin. */
  marks: number[] = []
  press: number[] = [] // how much the ribbon curves up, one over metres
  veer: number[] = [] // and to the left
  lowest = 0
  start = 6 // where the vehicle stands
  private at: V3 = [0, 0, 0]
  private to: V3 = [0, 0, 1]
  private top: V3 = [0, 1, 0]
  private wide = 7

  get length() {
    return this.p.length - 1
  }

  piece(long: number, { left = 0, up = 0, bank = 0, shift = 0, climb = 0, barrel = 0, half = this.wide, gap = false, rail = false }: Piece = {}) {
    const n = Math.max(1, Math.round(long))
    const from = this.wide
    const side = cross(this.top, this.to)
    for (let i = 0; i < n; i++) {
      const t = (i + 0.5) / n
      // bends come and go softly; a loop is tighter at its top, as real ones are
      const loop = Math.abs(up) > 6
      const share = (loop ? 1 - 0.38 * Math.cos(TAU * t) : 1.25 * Math.min(1, 5 * t, 5 * (1 - t))) / n
      const slid = add(add(this.at, side, shift * smooth(i / n)), [0, climb, 0], smooth(i / n))
      let u = this.top
      if (bank) u = turned(u, this.to, -bank * smooth(clamp(Math.min(i / n, 1 - i / n) * 4, 0, 1)))
      let p = slid
      if (barrel) {
        u = turned(this.top, this.to, TAU * smooth(i / n))
        p = add(add(slid, this.top, barrel), u, -barrel)
      }
      this.p.push(p)
      this.u.push(u)
      this.half.push(from + (half - from) * smooth(Math.min(1, (i / n) * 3)))
      this.solid.push(!gap)
      this.rail.push(rail)
      this.at = add(this.at, this.to)
      const l = cross(this.top, this.to)
      if (left) this.to = turned(this.to, this.top, left * share)
      if (up) {
        this.to = turned(this.to, l, -up * share)
        this.top = turned(this.top, l, -up * share)
      }
    }
    this.at = add(add(this.at, side, shift), [0, climb, 0])
    this.wide = half
    return this
  }
  pad(d = 0, back = 0, long = 7) {
    this.pads.push({ s: this.p.length - back, d, half: 1.7, long })
    return this
  }
  mark() {
    this.marks.push(this.p.length)
    return this
  }
  /** After a gap: the course goes on level, that much lower than the edge it was left from. */
  below(drop: number) {
    let i = this.p.length
    while (!this.solid[i - 1]) i--
    const n = this.p.length - i
    const y = this.p[i - 1][1] - drop
    const off = y - this.at[1]
    for (let k = 0; k < n; k++) this.p[i + k] = add(this.p[i + k], [0, off, 0], (k + 1) / n)
    this.at = [this.at[0], y, this.at[2]]
    this.to = unit([this.to[0], 0, this.to[2]])
    this.top = [0, 1, 0]
    return this
  }
  /** Works out the directions once all pieces lie there. */
  done() {
    this.p.push(this.at)
    this.u.push(this.top)
    this.half.push(this.wide)
    this.solid.push(true)
    this.rail.push(false)
    const n = this.p.length
    // an edge points where its own side goes, not across the gap
    const near = (i: number, k: number) => (i + k < 0 || i + k >= n || (this.solid[i] && !this.solid[i + k]) ? i : i + k)
    this.t = this.p.map((_, i) => unit(add(this.p[near(i, 1)], this.p[near(i, -1)], -1)))
    this.l = this.t.map((t, i) => unit(cross(this.u[i], t)))
    this.u = this.t.map((t, i) => cross(t, this.l[i]))
    const bend = (i: number) => {
      const [a, b] = [near(near(i, -1), -1), near(near(i, 1), 1)]
      if (a === b) return [0, 0]
      const d = add(this.t[b], this.t[a], -1)
      return [dot(d, this.u[i]) / (b - a), dot(d, this.l[i]) / (b - a)]
    }
    this.press = this.p.map((_, i) => bend(i)[0])
    this.veer = this.p.map((_, i) => bend(i)[1])
    this.lowest = Math.min(...this.p.map((p) => p[1]))
    return this
  }
  frame(s: number): Frame {
    const i = clamp(Math.floor(s), 0, this.length - 1)
    const f = clamp(s - i, 0, 1)
    const mix = (a: V3[]) => add([a[i][0] * (1 - f), a[i][1] * (1 - f), a[i][2] * (1 - f)], a[i + 1], f)
    const [t, u] = [unit(mix(this.t)), unit(mix(this.u))]
    return { p: mix(this.p), t, u, l: cross(u, t) }
  }
}

const deg = Math.PI / 180
export const RAMP = { long: 34, up: 14 * deg }
export const RUNWAY = 760 // metres before the ramp

function jump() {
  const c = new Course()
  c.piece(RUNWAY, { half: 9 }).piece(RAMP.long, { up: RAMP.up, half: 6 })
  c.marks = [c.p.length - 1]
  // beyond the ramp the strip lies level again, below
  const edge = c.p.length
  c.done()
  const more = 900
  for (let i = 0; i < more; i++) {
    c.p[edge + i] = [0, 0, c.p[edge - 1][2] + 1 + i]
    c.t[edge + i] = [0, 0, 1]
    c.u[edge + i] = [0, 1, 0]
    c.l[edge + i] = [1, 0, 0]
    c.half[edge + i] = 11
    c.solid[edge + i] = true
    c.rail[edge + i] = false
    c.press[edge + i] = c.veer[edge + i] = 0
  }
  c.pads = [{ s: 300, d: -4.5, half: 1.7, long: 7 }, { s: 520, d: 4.5, half: 1.7, long: 7 }]
  return c
}

/** How far a vehicle flies off a lip that steep, onto something that much lower. */
const range = (v: number, a: number, drop: number) => ((v * Math.sin(a) + Math.sqrt((v * Math.sin(a)) ** 2 + 2 * G * drop)) / G) * v * Math.cos(a)
/** The gaps of the sky bridge: metres per second it takes, and metres. */
export const GAPS = Array.from({ length: 32 }, (_, k) => {
  const need = 15 + 3.3 * k
  const lip = Math.min(9.5, k * 0.5) * deg
  return { need, lip, wide: range(need, lip, 1.5) * 0.94, over: range(Math.min(100, need * 2), lip, 1.5) }
})

function bridge() {
  const c = new Course()
  c.piece(130, { half: 8 })
  let side = 1
  GAPS.forEach(({ lip, wide, over }, k) => {
    const half = Math.max(5, 8 - k * 0.14)
    if (k % 3 === 1) c.pad(side * (half - 2.4), 30)
    c.piece(16, { up: lip, half })
    c.mark()
    // through the air, and to one side
    const shift = k < 3 ? 0 : (side *= -1) * Math.min(4, 1 + k * 0.15)
    c.piece(wide, { gap: true, half, shift })
    c.below(1.5)
    c.piece(Math.max(80, 1.15 * (over - wide) + 45), { half })
  })
  return c.done()
}

function loop() {
  const c = new Course()
  const rail = true
  const R = (r: number) => 2 * Math.PI * r
  c.piece(110, { half: 6.5, rail }).pad(0, 60).piece(20, { rail, half: 5.5 })
  c.piece(R(15), { up: TAU, shift: 13, rail }) // the first loop
  c.piece(40, { rail }).mark()
  c.piece(120, { left: -100 * deg, bank: -34 * deg, rail })
  c.piece(30, { rail })
  c.piece(95, { left: 80 * deg, bank: 30 * deg, rail })
  c.piece(50, { rail }).pad(-3, 44).pad(3, 24)
  c.piece(120, { barrel: 7.5, rail }) // the corkscrew
  c.piece(50, { rail }).mark()
  c.piece(50, { up: 17 * deg, rail }).piece(60, { rail }).piece(60, { up: -17 * deg, rail }) // the climb
  c.piece(150, { left: 185 * deg, bank: 48 * deg, rail })
  c.piece(24, { rail })
  c.piece(45, { up: -26 * deg, rail }).piece(46, { rail }).piece(55, { up: 26 * deg, rail }) // the dive
  c.mark()
  c.piece(35, { rail }).pad(0, 28)
  c.piece(R(19), { up: TAU, shift: -13, rail })
  c.piece(26, { rail })
  c.piece(R(15), { up: TAU, shift: -13, rail })
  c.piece(60, { rail }).mark()
  c.piece(130, { left: -150 * deg, bank: -58 * deg, rail }) // the wall
  c.piece(40, { rail }).pad(2.6, 30).pad(-2.6, 12)
  c.piece(24, { up: 5 * deg, rail })
  c.piece(20, { gap: true }).below(1.6)
  c.piece(135, { half: 6.5, rail }).mark()
  c.piece(350, { left: 400 * deg, bank: 40 * deg, climb: 22, rail, half: 5.5 })
  c.piece(60, { rail }).pad(0, 40)
  c.piece(120, { barrel: 7.5, rail })
  c.piece(110, { rail, half: 6.5 }).mark()
  c.piece(130, { rail })
  return c.done()
}

const COURSES = { jump, bridge, loop }
export const course = (game: Game) => COURSES[game]()

export type Event =
  | { kind: 'go'; perfect: boolean }
  | { kind: 'early' }
  | { kind: 'pad' }
  | { kind: 'leap' }
  | { kind: 'land'; hard: number; clean: boolean; flips: number }
  | { kind: 'mark'; n: number; time: number }
  | { kind: 'bus'; n: number }
  | { kind: 'back' }
  | { kind: 'end' }

/** feet and points in the jump, feet and gaps on the bridge, seconds in the loops */
export type Result = { valid: boolean; score: number; feet?: number; buses?: number; reach?: number; flips?: number; gaps?: number; why?: 'wreck' | 'fell' | 'short' }

export const COUNT = 3.6 // seconds before the green light
/** Which lamp is lit that many seconds after the green light: 0 red, 1 yellow, 2 green, none at first. */
export const lamp = (clock: number) => (clock >= 0 ? 2 : clock >= -1.2 ? 1 : clock >= -2.4 ? 0 : -1)
const TANK = 3 // seconds of nitro

/** One vehicle on one course, from the lights to the result. */
export class Stunt {
  state: 'wait' | 'road' | 'air' | 'wreck' | 'end' = 'wait'
  s: number
  d = 0
  speed = 0
  clock = -COUNT // seconds since the green light
  nitro = 1
  boost = 0 // how hard nitro or a pad pushes right now
  steer = 0
  bend = 0
  pull = 0
  scrape = 0 // sparks
  squat = 0
  flips = 0
  gaps = 0
  buses = 0
  reach = 0 // how many of them it could have cleared: a roof is met sooner than the ground
  top = 0
  front = -60 // the sky bridge falls down behind the vehicle, up to here
  p: V3
  f: V3 // forward
  u: V3 // up
  v: V3 = [0, 0, 0]
  result?: Result
  splits: number[] = []
  events: Event[] = []
  /** How many buses stand in a row. */
  row: number
  course: Course
  game: Game
  private car: Machine
  private yaw = 0 // to the left of the ribbon's own direction
  private slide = 0
  private kick = 0
  private spin: V3 = [0, 0, 0] // turning in the air, about its own left, up and forward axes
  private tilt = 0 // radians turned end over end since it left the ground
  private fresh = { gas: false, brake: false }
  private held?: number // since when the gas is held at the lights
  private launched = false
  private passed = 0
  private over = 0 // seconds since it was all over
  private loose = 0

  constructor(game: Game, car: Machine, row = 12, c = course(game)) {
    this.game = game
    this.car = car
    this.row = row
    this.course = c
    this.s = c.start
    const { p, t, u } = c.frame(this.s)
    ;[this.p, this.f, this.u] = [p, t, u]
  }

  /** Where the row of buses begins and ends along the course. */
  get buses_() {
    const from = this.course.marks[0] + BUS.from
    return [from, from + this.row * BUS.every]
  }
  private roof(s: number) {
    if (this.game !== 'jump') return 0
    const [a, b] = this.buses_
    return s >= a && s <= b ? BUS.top : 0
  }
  private solid(s: number) {
    return this.course.solid[clamp(Math.floor(s), 0, this.course.length)] && !(this.game === 'bridge' && s < this.front)
  }

  advance(dt: number, input: Pilot) {
    this.clock += dt
    this.scrape *= Math.exp(-dt * 9)
    this.squat += -this.squat * Math.min(1, dt * 7)
    this.boost += -this.boost * Math.min(1, dt * 6)
    if (this.state === 'wait') {
      if (!input.gas) this.held = undefined
      else this.held ??= this.clock
      if (this.clock < 0) return
      this.state = 'road'
      if (this.held !== undefined && this.held < -0.2) {
        // full gas through the red lights only spins the wheels
        this.launched = true
        this.loose = 0.9
        this.events.push({ kind: 'early' })
      }
    }
    if (this.state === 'end') return
    if (!this.launched && input.gas) {
      this.launched = true
      const perfect = this.clock < 0.3
      if (perfect) this.kick = 0.45
      this.events.push({ kind: 'go', perfect })
    }
    this.loose = Math.max(0, this.loose - dt)
    if (this.state === 'road') this.road(dt, input)
    else if (this.state === 'air') this.air(dt, input)
    else this.tumble(dt)
    this.top = Math.max(this.top, this.speed)
    this.rules(dt)
  }

  private road(dt: number, { steer, gas, brake, nitro }: Pilot) {
    const { course: c, car } = this
    const { hp, kg, drag } = car
    const i = clamp(Math.round(this.s), 0, c.length)
    const { t, u, l } = c.frame(this.s)
    const v = Math.abs(this.speed)
    const press = G * u[1] + v * v * c.press[i]
    // a loop holds a vehicle that is too slow for it, up to a point
    if (press < (c.rail[i] ? -7 : -0.8)) return this.leave()
    const grip = car.grip * clamp(press / G, 0.35, 2.4)

    // steering turns it away from the course's own direction, which it follows by itself
    const quick = (9 - 4 * Math.min(1, v / 60)) * car.grip * dt
    this.steer += clamp(steer - this.steer, -quick, quick)
    const room = Math.min(0.42, 13 / Math.max(v, 8)) // how far it may point aside
    const want = this.steer * room
    this.bend = clamp((want - this.yaw) * 5, -1.6, 1.6)
    this.yaw += this.bend * dt
    const asked = v * v * c.veer[i] + G * l[1] // sideways hold it needs to follow the bend
    const over = Math.abs(asked) - hold(v) * grip * G
    if (over > 0) {
      this.slide -= Math.sign(asked) * over * dt * 1.1
      this.speed -= Math.min(over, 25) * 0.12 * dt
    }
    this.slide *= Math.exp(-dt * 2.6)
    this.d += (this.speed * Math.sin(this.yaw) + this.slide) * dt

    // pads lie flat on the course and push for a moment
    for (const pad of c.pads)
      if (this.s >= pad.s && this.s < pad.s + pad.long && Math.abs(this.d - pad.d) < pad.half + 0.5 && this.kick < 0.5) {
        this.kick = 0.75
        this.nitro = Math.min(1, this.nitro + 0.12)
        this.events.push({ kind: 'pad' })
      }
    const watts = hp * 745.7 * 0.82
    let push = gas * Math.min(grip * G * (this.loose ? 0.25 : 0.62), watts / (kg * Math.max(v, 3)))
    this.kick = Math.max(0, this.kick - dt)
    if (this.kick) push += 21 / (1 + v / 90)
    if (nitro && this.nitro > 0 && this.speed > 2) {
      this.nitro = Math.max(0, this.nitro - dt / TANK)
      push += 8.5
    }
    if (this.kick || (nitro && this.nitro > 0)) this.boost = 1
    const resist = (0.6 * drag * v * v) / kg + 0.12 + (gas ? 0 : 0.5) + 0.25 * Math.abs(this.yaw) * v * 0.05
    const before = this.speed
    let a = push - G * t[1]
    const roofed = this.roof(this.s) > 0
    if (brake && this.speed <= 0.3 && !gas) a = this.speed > -5 ? -brake * 2.4 : 0
    else a -= Math.sign(this.speed) * (brake * grip * G * 0.92 + resist + (roofed ? 15 : 0))
    if (this.result && !roofed) a -= Math.min(16, this.speed * 1.2) // it is over: roll out
    this.speed += a * dt
    if (before * this.speed < 0 || (!gas && !brake && v < 0.1)) this.speed = 0
    this.pull += ((this.speed - before) / dt - this.pull) * Math.min(1, dt * 8)
    if (roofed) {
      this.scrape = 1
      this.squat = Math.max(this.squat, 0.5 * Math.min(1, v / 20) * Math.abs(Math.sin((this.s * Math.PI) / BUS.every)))
    }

    const was = this.roof(this.s)
    this.s = Math.max(1, this.s + this.speed * Math.cos(this.yaw) * dt)
    const j = clamp(Math.round(this.s), 0, c.length)
    const edge = c.half[j] - (car.bike ? 0.5 : 1.05)
    if (Math.abs(this.d) > edge) {
      if (c.rail[j]) {
        const into = Math.abs(this.speed * Math.sin(this.yaw) + this.slide)
        this.d = Math.sign(this.d) * edge
        this.yaw *= 1 - Math.min(1, dt * 14)
        this.slide *= 0.6
        this.speed -= Math.sign(this.speed) * Math.min(4, v + into * 1.6) * dt // but never so hard that it gets stuck
        this.scrape = Math.min(1, 0.35 + into / 8)
      } else if (Math.abs(this.d) > c.half[j] + 0.2) return this.leave()
    }
    const now = this.roof(this.s)
    if (now > was + 0.4) return this.crash()
    this.place()
    if (!this.solid(this.s) || now < was - 0.4 || (this.game === 'jump' && this.s >= c.marks[0] && this.s - this.speed * dt * 1.5 < c.marks[0] && this.speed > 0)) this.leave(was)
  }

  /** Puts it on the surface below s and d. */
  private place() {
    const { p, t, u, l } = this.course.frame(this.s)
    this.u = u
    this.f = add([t[0] * Math.cos(this.yaw), t[1] * Math.cos(this.yaw), t[2] * Math.cos(this.yaw)], l, Math.sin(this.yaw))
    this.p = add(add(p, l, this.d), u, this.roof(this.s))
  }

  /** Off the ground, with the speed it has. */
  private leave(height = this.roof(this.s)) {
    const { course: c } = this
    // the last sample that is still there says where it was pointing
    let last = clamp(Math.floor(this.s), 0, c.length)
    while (last && !c.solid[last]) last--
    const s = this.game === 'jump' && Math.abs(this.s - c.marks[0]) < 4 ? c.marks[0] - 1.01 : c.solid[last + 1] ? this.s : last
    const { p, t, u, l } = c.frame(s)
    const [cos, sin] = [Math.cos(this.yaw), Math.sin(this.yaw)]
    this.f = add([t[0] * cos, t[1] * cos, t[2] * cos], l, sin)
    this.u = u
    this.p = add(add(add(p, l, this.d), t, this.s - s), u, height)
    this.v = add([this.f[0] * this.speed, this.f[1] * this.speed, this.f[2] * this.speed], l, this.slide)
    this.spin = [0, 0, 0]
    this.tilt = 0
    this.fresh = { gas: false, brake: false }
    this.state = 'air'
    this.events.push({ kind: 'leap' })
  }

  private air(dt: number, { steer, gas, brake, nitro }: Pilot) {
    const { course: c, car } = this
    // only what is pressed anew tips it: everybody still holds the gas when leaving the ramp
    if (!gas) this.fresh.gas = true
    if (!brake) this.fresh.brake = true
    const tip = Number(this.fresh.gas && gas > 0) - Number(this.fresh.brake && brake > 0)
    const left = cross(this.u, this.f)
    const speed = Math.hypot(...this.v)
    this.speed = speed
    const course = unit(this.v)
    const quick = car.bike ? 4.6 : 3.9
    // left alone it follows its flight and levels out
    const nose = Math.asin(clamp(dot(cross(this.f, course), left), -1, 1)) // positive: the flight points below the nose
    const level = Math.asin(clamp(left[1], -1, 1))
    const goal: V3 = [tip ? tip * quick : -nose * 2.2, this.steer * 0.35, level * 3 + this.steer * 0.5]
    const [sharp, soft] = [1 - Math.exp(-dt * 7), 1 - Math.exp(-dt * 4)]
    this.spin = [this.spin[0] + (goal[0] - this.spin[0]) * (tip ? sharp : soft), this.spin[1] + (goal[1] - this.spin[1]) * soft, this.spin[2] + (goal[2] - this.spin[2]) * soft]
    this.steer += clamp(steer - this.steer, -dt * 6, dt * 6)
    this.tilt += this.spin[0] * dt
    this.f = unit(turned(turned(this.f, left, -this.spin[0] * dt), this.u, this.spin[1] * dt))
    this.u = unit(turned(turned(this.u, left, -this.spin[0] * dt), this.f, -this.spin[2] * dt))
    this.u = unit(add(this.u, this.f, -dot(this.u, this.f)))
    const flat = unit([this.v[2], 0, -this.v[0]]) // to the left of its flight
    const pushed = nitro && this.nitro > 0
    if (pushed) {
      this.nitro = Math.max(0, this.nitro - dt / TANK)
      this.boost = 1
    }
    this.v = add(add(add(this.v, [0, -G, 0], dt), flat, this.steer * 9 * dt), this.f, pushed ? 8 * dt : 0)
    this.v = add(this.v, this.v, -((0.35 * car.drag * speed) / car.kg) * dt)
    this.p = add(this.p, this.v, dt)

    // which part of the course is below it now
    const before = this.s
    for (let k = 0; k < 3; k++) {
      const f = c.frame(this.s)
      this.s = clamp(this.s + dot(add(this.p, f.p, -1), f.t), 0, c.length)
    }
    this.s = clamp(this.s, before - 3, before + speed * dt * 2 + 1)
    const { p, t, u, l } = c.frame(this.s)
    const rel = add(this.p, p, -1)
    this.d = dot(rel, l)
    const h = dot(rel, u) - this.roof(this.s)
    const drop = dot(this.v, u)
    if (h > 0 || drop > 0 || !this.solid(this.s) || Math.abs(this.d) > c.half[Math.floor(this.s)] + 0.7) return
    const deep = Math.max(1.15, -drop * dt * 1.5)
    if (h < -deep) {
      // too low: it meets the end of the next stretch, or is under it already
      if (h > -4 && !this.solid(before - 1.5)) {
        this.v = add(this.v, t, -1.25 * dot(this.v, t))
        this.crash()
      }
      return
    }
    const flips = Math.floor((Math.abs(this.tilt) + 0.9) / TAU)
    if (dot(this.u, u) < 0.62 || dot(this.f, t) < 0.45) {
      this.p = add(this.p, u, -h)
      return this.crash()
    }
    const neat = dot(this.u, u)
    this.state = 'road'
    this.speed = dot(this.v, t) * (h < -0.35 ? 0.85 : 1) * (1 - 0.5 * (1 - neat))
    this.yaw = clamp(Math.atan2(dot(this.f, l), dot(this.f, t)) * 0.5 + dot(this.v, l) / Math.max(20, speed), -0.4, 0.4)
    this.slide = dot(this.v, l) * 0.3
    this.squat = Math.min(1, -drop / 14)
    const clean = neat > 0.985
    if (clean) this.nitro = Math.min(1, this.nitro + (this.game === 'bridge' ? 0.2 : 0))
    this.flips = flips
    this.events.push({ kind: 'land', hard: -drop, clean, flips })
    this.place()
    if (this.game === 'jump' && !this.result && this.s > c.marks[0]) this.touch(flips)
  }

  /** Down again after the big jump: that is what counts. */
  private touch(flips: number) {
    const [from] = this.buses_
    const metres = this.s - this.course.marks[0]
    const feet = Math.round(metres * FEET)
    this.buses = clamp(Math.floor((this.s - from) / BUS.every), 0, this.row)
    this.result = { valid: true, score: feet + 100 * flips, feet, buses: this.buses, reach: this.reach, flips, why: this.roof(this.s) ? 'short' : undefined }
  }

  private crash() {
    if (this.state !== 'air') {
      const { t, u } = this.course.frame(this.s)
      this.v = add([t[0] * -0.2 * this.speed, t[1] * -0.2 * this.speed, t[2] * -0.2 * this.speed], u, 2 + Math.abs(this.speed) * 0.1)
    } else {
      const { u } = this.course.frame(this.s)
      this.v = add(this.v, u, -1.35 * Math.min(0, dot(this.v, u)))
      this.v = [this.v[0] * 0.8, this.v[1], this.v[2] * 0.8]
    }
    this.spin = [clamp(this.spin[0] * 1.2 + 1.5, -6, 6), 1.2, 2.6]
    this.scrape = 1
    this.state = 'wreck'
    if (this.game !== 'loop') this.result ??= { valid: false, score: 0, why: 'wreck' }
    this.over = 0.001
  }

  /** Head over heels until it lies still. */
  private tumble(dt: number) {
    const left = cross(this.u, this.f)
    this.f = unit(turned(turned(this.f, left, -this.spin[0] * dt), this.u, this.spin[1] * dt))
    this.u = unit(turned(turned(this.u, left, -this.spin[0] * dt), this.f, -this.spin[2] * dt))
    this.u = unit(add(this.u, this.f, -dot(this.u, this.f)))
    this.v = add(this.v, [0, -G, 0], dt)
    this.p = add(this.p, this.v, dt)
    const c = this.course
    const f0 = c.frame(this.s)
    this.s = clamp(this.s + dot(add(this.p, f0.p, -1), f0.t), 0, c.length)
    const { p, u, l } = c.frame(this.s)
    const rel = add(this.p, p, -1)
    const high = 0.35 * (1 - Math.abs(dot(this.u, u))) + 0.15 * Math.max(0, -dot(this.u, u)) // on its side or its roof the middle lies higher
    const h = dot(rel, u) - this.roof(this.s) - high
    const drop = dot(this.v, u)
    if (h < 0 && h > -2.5 && drop < 0 && this.solid(this.s) && Math.abs(dot(rel, l)) < c.half[Math.floor(this.s)] + 0.5) {
      this.p = add(this.p, u, -h)
      this.v = add(this.v, u, -1.35 * drop)
      const k = Math.exp(-dt * 60 * 0.09)
      this.v = [this.v[0] * k, this.v[1], this.v[2] * k]
      this.spin = [this.spin[0] * 0.72, this.spin[1] * 0.6, this.spin[2] * 0.7]
      this.scrape = Math.min(1, Math.hypot(...this.v) / 14)
    }
    this.speed = Math.hypot(...this.v)
  }

  private rules(dt: number) {
    const { course: c, game } = this
    if (game === 'bridge') {
      // it falls down behind the vehicle, faster and faster
      if (this.clock > 2.5) this.front += Math.min(34, 7 + this.clock * 0.32) * dt
      this.front = Math.max(this.front, this.s - 260)
      while (this.state !== 'air' && this.state !== 'wreck' && this.passed < c.marks.length && this.s > c.marks[this.passed] + GAPS[this.passed].wide - 2) {
        this.gaps = ++this.passed
        this.events.push({ kind: 'mark', n: this.gaps, time: this.clock })
      }
    }
    if (game === 'loop')
      while (this.passed < c.marks.length && this.s >= c.marks[this.passed] && this.state !== 'wreck') {
        this.splits.push(this.clock)
        this.events.push({ kind: 'mark', n: ++this.passed, time: this.clock })
        if (this.passed === c.marks.length) this.result = { valid: true, score: Math.round(this.clock * 1000) / 1000 }
      }
    if (game === 'jump' && this.state === 'air' && !this.result) {
      const n = clamp(Math.floor((this.s - this.buses_[0]) / BUS.every), 0, this.row)
      while (this.buses < n) this.events.push({ kind: 'bus', n: ++this.buses })
      if (this.p[1] > BUS.top) this.reach = Math.max(0, Math.floor((this.s - this.buses_[0]) / BUS.every))
    }
    const fell = this.p[1] < c.frame(this.s).p[1] - (game === 'loop' ? 26 : 34)
    if (game === 'loop') {
      if (this.state === 'wreck') this.over += dt
      if (!this.result && (fell || this.over > 1.6)) return this.again()
    } else if (fell && !this.result) this.result = { valid: false, score: 0, why: 'fell' }
    if (game === 'bridge') {
      const far = Math.round(Math.min(this.s, this.passed < c.marks.length ? c.marks[this.passed] + 1 : c.length) * FEET)
      const last = this.passed === c.marks.length && this.s > c.length - 60
      if ((this.result && !this.result.valid) || last) this.result = { valid: true, score: far, feet: far, gaps: this.gaps, why: last ? undefined : 'fell' }
    }
    if (!this.result) return
    this.over += dt
    const still = Math.abs(this.speed) < 0.6
    if (this.over > (game === 'loop' ? 1.1 : game === 'bridge' ? 0.5 : still ? 0.9 : 5)) {
      this.state = 'end'
      this.events.push({ kind: 'end' })
    }
  }

  /** Back onto the loop course where the last time was taken, rolling. */
  private again() {
    const { course: c } = this
    this.s = this.passed ? c.marks[this.passed - 1] + 2 : c.start
    this.d = this.yaw = this.slide = this.steer = this.over = 0
    this.speed = 24
    this.state = 'road'
    this.place()
    this.events.push({ kind: 'back' })
  }

  /** Metres above whatever is below. */
  get height() {
    const { p, u } = this.course.frame(this.s)
    return dot(add(this.p, p, -1), u) - this.roof(this.s)
  }
  /** The surface below, for the shadow. */
  get ground() {
    const f = this.course.frame(this.s)
    return { ...f, p: add(add(f.p, f.l, this.d), f.u, this.roof(this.s)) }
  }
  /** Feet flown past the ramp of the bus jump, once it is on its way. */
  get flown() {
    if (this.game !== 'jump' || !(this.result?.valid || (this.state === 'air' && this.s > this.course.marks[0]))) return 0
    return this.result?.feet ?? Math.round((this.s - this.course.marks[0]) * FEET)
  }
  get turnedBy() {
    return Math.abs(this.tilt)
  }
}
