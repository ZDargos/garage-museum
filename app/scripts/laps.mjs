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
console.log('all checks passed')
