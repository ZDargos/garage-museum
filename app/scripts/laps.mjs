// Drives a lap with every vehicle, without graphics, and checks the driving: node scripts/laps.mjs
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { Driver, machine } from '../src/driver.ts'

const layout = JSON.parse(fs.readFileSync('public/track/track.json'))
const DT = 1 / 60
const read = (id, f) => JSON.parse(fs.readFileSync(`src/vehicles/${id}/${f}.json`))
const ids = fs.readdirSync('src/vehicles')
for (const id of ids) {
  const { wheels } = read(id, 'drive')
  const m = machine({ id, ...read(id, 'vehicle') }, wheels)
  const car = new Driver(layout, m)
  let [t, run, top, off, bumps, last] = [0, 0, 0, 0, 0, car.s]
  while (run < layout.length && t < 240) {
    car.advance(DT, car.auto())
    run += ((car.s - last + layout.length * 1.5) % layout.length) - layout.length / 2
    last = car.s
    t += DT
    top = Math.max(top, car.speed)
    if (Math.abs(car.d) > layout.half) off += DT
    if (car.bump > 0.01) bumps++
    assert(Number.isFinite(car.x + car.z + car.y + car.heading + car.speed), id)
  }
  console.log(id.padEnd(31), `${m.hp} hp ${Math.round(m.kg)} kg  lap ${t.toFixed(1)} s, top ${Math.round(top * 2.237)} mph, off the road ${off.toFixed(1)} s, touched ${bumps}`)
  assert(t < 240, `${id} does not get round`)
  assert(off < 0.3 && !bumps, `${id} leaves the road`)
}

// steering left turns left, and a barrier holds whatever the angle
const { wheels } = read(ids[1], 'drive')
const car = new Driver(layout, machine({ id: ids[1], ...read(ids[1], 'vehicle') }, wheels))
for (let i = 0; i < 120; i++) car.advance(DT, { steer: 0, gas: 1, brake: 0 })
const before = car.d
for (let i = 0; i < 40; i++) car.advance(DT, { steer: 0.5, gas: 1, brake: 0 })
assert(car.d > before + 0.5, 'left is left')
for (const steer of [1, -1, 0.2, -0.2, 0]) {
  car.place(-9)
  for (let i = 0; i < 60 * 40; i++) {
    car.advance(DT, { steer, gas: 1, brake: 0 })
    assert(car.d < 36 && car.d > -36, `kept inside, steering ${steer}`)
  }
}
car.place(-9)
for (let i = 0; i < 60; i++) car.advance(DT, { steer: 0, gas: 0, brake: 1 })
assert(car.speed < -1, 'the brake reverses at a standstill')

// the lap clock starts anew at the line, whatever the frame rate, and going back over it gains nothing
const laps = (dt) => {
  car.place(-9)
  const times = []
  for (let t = 0; t < 230 && times.length < 3; t += dt) {
    car.advance(dt, car.auto())
    if (car.crossed) times.push(car.crossed.time)
    car.crossed = undefined
  }
  return times
}
const [fine, coarse] = [laps(1 / 120), laps(1 / 60)]
assert(fine[0] === undefined && fine[1] > 50 && fine[2] > 50 && fine[2] < fine[1] + 3, `laps ${fine}`)
assert(Math.abs(fine[2] - coarse[2]) < 0.4, `the frame rate changes the lap: ${fine} and ${coarse}`)
assert(car.lap < 0.1, 'the clock starts anew')
let crossed = 0
for (const [gas, brake, seconds] of [[0, 1, 14], [1, 0, 12]])
  for (let i = 0; i < seconds * 60; i++) {
    car.advance(DT, { steer: car.auto().steer * (gas ? 1 : 0), gas, brake })
    if (car.crossed) crossed++
    car.crossed = undefined
  }
assert(crossed === 0, 'back and forth over the line is no lap')
console.log('all checks passed')
