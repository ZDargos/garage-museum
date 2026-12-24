/** How a vehicle moves round the track, and the autopilot. No graphics in here, so that scripts/laps.mjs can drive laps by itself. */

/** public/track/track.json, from blender/track.py: X east, Y north, Z up, a sample every few metres. */
export type Layout = { length: number; half: number; line: number[][]; race: number[]; left: number[]; right: number[]; sun: number[] }
export type Machine = { hp: number; kg: number; base: number; drag: number; grip: number; bike: boolean }
/** Each from 0 to 1, steer from -1, right, to 1, left. */
export type Input = { steer: number; gas: number; brake: number }

const G = 9.81
const mod = (a: number, n: number) => ((a % n) + n) % n
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
/** Sideways hold in g for a grip of 1, by speed: more than real tyres have, or it feels sluggish on a phone, and most of it when fast. */
export const hold = (v: number) => 1.55 + 0.75 * clamp((v - 12) / 45, 0, 1)

/** Pounds, about, for vehicles whose specs do not say. */
const WEIGHT: Record<string, number> = {
  'bmw-x5-2012': 4900, 'chevrolet-camaro-ss-1le-2017': 3735, 'dodge-dakota-1999': 4000, 'ford-mustang-gt-2024': 3830, 'gmc-sierra-1500-denali-2026': 5000,
  'harley-super-glide-custom-2009': 650, 'kawasaki-ninja-500-2009': 430, 'mitsubishi-3000gt-1991-beige': 3230, 'mitsubishi-3000gt-sl-1995': 3260, 'mitsubishi-3000gt-vr4-1991': 3800,
  'mitsubishi-eclipse-gt-2003': 3120, 'suzuki-intruder-1400-1998': 560, 'toyota-celica-gts-2000': 2500, 'toyota-sequoia-2003': 5070,
}

/** What the specs panel says, turned into what the physics need. */
export function machine(car: { id: string; category: string; specs: { label: string; value: string }[] }, wheels: number[][]): Machine {
  const number = (label: RegExp) => parseFloat(car.specs.find((s) => label.test(s.label) && /hp|lb/.test(s.value))?.value.replace(',', '').match(/[\d.]+/)?.[0] ?? '')
  const bike = /motorcycle/i.test(car.category)
  const heavy = /pickup|SUV/i.test(car.category)
  const cruiser = /cruiser|chopper/i.test(car.category)
  const rider = bike ? 80 : 0
  const kg = (number(/weight/i) || WEIGHT[car.id] || (bike ? 550 : 3500)) * 0.4536 + rider
  return {
    hp: number(/power/i) || (cruiser ? 70 : 250),
    kg,
    base: wheels[0][0] - wheels[1][0],
    drag: bike ? (cruiser ? 0.7 : 0.36) : heavy ? 1.05 : 0.68,
    // a light car turns in better than a heavy one of its kind
    grip: cruiser ? 0.88 : bike ? 1.2 - (kg - 270) / 1000 : (heavy ? 0.9 : /sports car|muscle/i.test(car.category) ? 1.12 : 1) + clamp((1600 - kg) / 4000, -0.12, 0.1),
    bike,
  }
}

export class Driver {
  x = 0
  y = 0
  z = 0
  heading = 0 // the direction it points, from +Z towards +X
  speed = 0 // metres per second
  steer = 0 // as Input
  bend = 0 // one over the radius it is driving, positive to the left
  pull = 0 // acceleration along the road
  slope = 0
  s = 0 // metres driven from the start line
  d = 0 // metres left of the middle
  bump = 0 // how hard it has just touched a barrier
  rough = false // off the road
  clock = 0
  crossed?: { time?: number } // set when it crosses the finish line, with the time of the lap behind it; whoever reads it clears it
  private begun?: number
  private gone = 0 // metres since the line, over all laps, less what it drove backwards
  private next = 0 // when that much is reached, a lap begins
  private i = 0
  private n: number
  private step: number
  private dirs: number[][]
  private target: number[]

  private layout: Layout
  private car: Machine

  constructor(layout: Layout, car: Machine) {
    this.layout = layout
    this.car = car
    const { line, race } = layout
    this.n = line.length
    this.step = layout.length / this.n
    this.dirs = line.map((_, i) => {
      const [a, b] = [line[mod(i - 1, this.n)], line[(i + 1) % this.n]]
      const l = Math.hypot(b[0] - a[0], b[1] - a[1])
      return [(b[0] - a[0]) / l, (b[1] - a[1]) / l, (b[2] - a[2]) / l]
    })
    // how fast the race line can be driven: by grip in the bends, then backwards for the braking before them
    const place = (i: number) => {
      const k = mod(i, this.n)
      return [line[k][0] - this.dirs[k][1] * race[k], line[k][1] + this.dirs[k][0] * race[k]]
    }
    this.target = line.map((_, i) => {
      const [a, b, c] = [place(i - 3), place(i), place(i + 3)]
      const [abx, aby, bcx, bcy] = [b[0] - a[0], b[1] - a[1], c[0] - b[0], c[1] - b[1]]
      const k = Math.abs(2 * (abx * bcy - aby * bcx)) / (Math.hypot(abx, aby) * Math.hypot(bcx, bcy) * Math.hypot(c[0] - a[0], c[1] - a[1]))
      const limit = (v: number) => Math.sqrt((0.66 * hold(v) * car.grip * G) / Math.max(k, 1e-4))
      return Math.min(95, limit(limit(limit(30))))
    })
    for (let r = 0; r < 2; r++)
      for (let i = this.n - 1; i >= 0; i--) this.target[i] = Math.min(this.target[i], Math.sqrt(this.target[(i + 1) % this.n] ** 2 + 2 * 0.55 * car.grip * G * this.step))
    this.place(-24)
  }

  /** Stands it on the track, that far from the start line. */
  place(s: number, d = 2.4) {
    const { x, z } = this.at(s, d)
    Object.assign(this, { x, z, speed: 0, steer: 0, bend: 0, pull: 0, bump: 0, i: Math.floor(mod(s, this.layout.length) / this.step) })
    const [dx, dy] = this.dirs[this.i]
    this.heading = Math.atan2(dx, -dy)
    this.locate()
    const { length } = this.layout
    Object.assign(this, { begun: undefined, crossed: undefined, next: 0, gone: this.s > length / 2 ? this.s - length : this.s })
    if (this.gone > 0) this.next = length
  }
  /** Seconds since it last crossed the finish line. */
  get lap() {
    return this.begun === undefined ? undefined : this.clock - this.begun
  }

  /** A place on the track in the app's coordinates. */
  at(s: number, d: number) {
    const f = mod(s, this.layout.length) / this.step
    const [a, t] = [Math.floor(f) % this.n, f % 1]
    const b = (a + 1) % this.n
    const mix = (u: number, v: number) => u + (v - u) * t
    const { line } = this.layout
    const [dx, dy] = [mix(this.dirs[a][0], this.dirs[b][0]), mix(this.dirs[a][1], this.dirs[b][1])]
    return { x: mix(line[a][0], line[b][0]) - dy * d, y: mix(line[a][2], line[b][2]), z: -(mix(line[a][1], line[b][1]) + dx * d), heading: Math.atan2(dx, -dy) }
  }

  raceAt(s: number) {
    const f = mod(s, this.layout.length) / this.step
    const a = Math.floor(f) % this.n
    const { race } = this.layout
    return race[a] + (race[(a + 1) % this.n] - race[a]) * (f % 1)
  }

  /** Finds out where along the track it is, from where it was. */
  private locate() {
    const { line, half } = this.layout
    const [px, py] = [this.x, -this.z]
    let best = Infinity
    let at = this.i
    for (let k = -6; k <= 6; k++) {
      const j = mod(this.i + k, this.n)
      const far = (line[j][0] - px) ** 2 + (line[j][1] - py) ** 2
      if (far < best) [best, at] = [far, j]
    }
    this.i = at
    const [dx, dy, dz] = this.dirs[at]
    const [ox, oy] = [px - line[at][0], py - line[at][1]]
    const on = ox * dx + oy * dy
    this.s = mod(at * this.step + on, this.layout.length)
    const middle = this.at(this.s, 0)
    this.d = (px - middle.x) * -dy + (py + middle.z) * dx
    this.y = middle.y + 0.045 * Math.max(0, 1 - (this.d / half) ** 2)
    this.slope = dz
    this.rough = Math.abs(this.d) > half + 1.6
  }

  /** What a driver who knows the track would do now. */
  auto(): Input {
    const ahead = 7 + this.speed * 0.42
    const aim = this.at(this.s + ahead, this.raceAt(this.s + ahead))
    const [dx, dz] = [aim.x - this.x, aim.z - this.z]
    const off = Math.atan2(Math.sin(Math.atan2(dx, dz) - this.heading), Math.cos(Math.atan2(dx, dz) - this.heading))
    const want = (2 * Math.sin(off)) / Math.hypot(dx, dz)
    const goal = this.target[Math.floor(mod(this.s + this.speed * 0.12, this.layout.length) / this.step) % this.n]
    const more = goal - this.speed
    return { steer: clamp(want / this.sharpest(), -1, 1), gas: clamp(more * 0.6 + 0.15, 0, 1), brake: clamp(-more * 0.35 - 0.1, 0, 1) }
  }

  /** The tightest bend at this speed: what the wheels can turn, or what the tyres hold. */
  private sharpest() {
    const lock = Math.tan(0.62) / this.car.base
    return Math.min(lock, (this.grip * hold(Math.abs(this.speed)) * G) / Math.max(this.speed ** 2, 1))
  }
  private get grip() {
    return this.car.grip * (this.rough ? 0.55 : 1)
  }

  advance(dt: number, { steer, gas, brake }: Input) {
    const { hp, kg, drag, base } = this.car
    const v = Math.abs(this.speed)
    const quick = (9 - 4 * Math.min(1, v / 60)) * this.car.grip * dt // from straight to full lock in a ninth of a second when slow, a fifth when fast
    this.steer += clamp(steer - this.steer, -quick, quick)
    this.bend = this.steer * this.sharpest() * Math.min(1, v / 1.5 + 0.15)

    const watts = hp * 745.7 * 0.82
    const push = Math.min(this.grip * G * 0.62, watts / (kg * Math.max(v, 3)))
    const resist = (0.6 * drag * v * v) / kg + (this.rough ? 1.6 + v * 0.05 : 0.12) + (gas ? 0 : 0.5) + 0.05 * Math.abs(this.bend) * v * v // hard cornering costs speed
    let a = gas * push - G * this.slope
    if (brake && this.speed <= 0.3 && !gas) a = -brake * 2.4 * (this.speed > -5 ? 1 : 0) // at a standstill the brake reverses
    else a -= Math.sign(this.speed) * (brake * this.grip * G * 0.92 + resist)
    const before = this.speed
    this.speed += a * dt
    if (before * this.speed < 0 || (!gas && !brake && Math.abs(this.speed) < 0.1)) this.speed = 0
    this.pull += ((this.speed - before) / dt - this.pull) * Math.min(1, dt * 8)

    this.heading += this.speed * this.bend * dt
    // the rear axle follows the front one, so the middle moves a little sideways
    const slip = this.bend * base * 0.5 * Math.sign(this.speed)
    this.x += Math.sin(this.heading - slip * 0.2) * this.speed * dt
    this.z += Math.cos(this.heading - slip * 0.2) * this.speed * dt
    const from = this.s
    this.locate()
    this.time(dt, from)
    this.walls()
    this.bump *= Math.exp(-dt * 6)
  }

  /** The clock starts anew at the finish line, to the thousandth; turning round there gains nothing. */
  private time(dt: number, from: number) {
    const { length } = this.layout
    this.clock += dt
    const on = mod(this.s - from + length / 2, length) - length / 2
    this.gone += on
    if (on <= 0 || this.gone < this.next) return
    const at = this.clock - (dt * (this.gone - this.next)) / on
    this.crossed = { time: this.begun === undefined ? undefined : at - this.begun }
    this.begun = at
    this.next += length
  }

  /** Barriers let it slide along but not through. */
  private walls() {
    const { left, right } = this.layout
    const f = this.s / this.step
    const [a, b] = [Math.floor(f) % this.n, (Math.floor(f) + 1) % this.n]
    const side = Math.sign(this.d) || 1
    const wall = side > 0 ? left : right
    const limit = wall[a] + (wall[b] - wall[a]) * (f % 1) - (this.car.bike ? 0.7 : 1.35)
    const over = this.d * side - limit
    if (over <= 0) return
    const spot = this.at(this.s, limit * side)
    this.x = spot.x
    this.z = spot.z
    this.d = limit * side
    // positive when it points at the wall; the barrier itself may lean by `drift`
    const drift = Math.atan2((wall[b] - wall[a]) * side, this.step)
    const off = Math.atan2(Math.sin(this.heading - spot.heading - drift), Math.cos(this.heading - spot.heading - drift))
    const into = Math.sin(off) * side * Math.sign(this.speed)
    if (into <= 0) return
    this.bump = Math.max(this.bump, Math.min(1, (into * Math.abs(this.speed)) / 12))
    this.heading -= off * (Math.abs(off) < 1.4 ? Math.min(1, 0.25 + into) : 0.1)
    this.speed *= 1 - 0.7 * into
  }
}
