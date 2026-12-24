// Sends every vehicle through the three stunt games, without graphics, and checks them: node scripts/stunts.mjs [--quiet]
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { machine } from '../src/driver.ts'
import { COUNT, course, lamp, Stunt } from '../src/stunt.ts'

const DT = 1 / 120
const quiet = process.argv.includes('--quiet')
const read = (id, f) => JSON.parse(fs.readFileSync(`src/vehicles/${id}/${f}.json`))
const cars = fs.readdirSync('src/vehicles').map((id) => ({ id, m: machine({ id, ...read(id, 'vehicle') }, read(id, 'drive').wheels) }))
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))
const COURSES = { jump: course('jump'), bridge: course('bridge'), loop: course('loop') }

// no stretch of a course may run through another one
for (const game of ['bridge', 'loop']) {
  const c = COURSES[game]
  let worst = Infinity, where
  for (let i = 0; i < c.p.length; i += 2)
    for (let j = i + 24; j < c.p.length; j += 2) {
      if (!c.solid[i] || !c.solid[j]) continue
      const d = [0, 1, 2].map((k) => c.p[j][k] - c.p[i][k])
      const dot = (a) => d[0] * a[0] + d[1] * a[1] + d[2] * a[2]
      if (Math.abs(dot(c.t[i])) > 2.5) continue
      const aside = Math.abs(dot(c.l[i])) - c.half[i] - c.half[j]
      const above = Math.abs(dot(c.u[i])) - 4.2
      const room = Math.max(aside, above)
      if (room < worst) [worst, where] = [room, [i, j]]
    }
  console.log(game, `${c.length} m, lowest ${Math.min(...c.p.map((p) => p[1])).toFixed(0)}, highest ${Math.max(...c.p.map((p) => p[1])).toFixed(0)}, least room ${worst.toFixed(1)} m between`, where?.join(' and '))
  if (worst < 0.2) process.exitCode = 1
}

/** Someone who plays reasonably well. */
function pilot(g) {
  const { course: c, game } = g
  const v = Math.max(g.speed, 5)
  const pad = c.pads.find((p) => p.s + p.long > g.s && p.s - g.s < 110)
  const aim = pad?.d ?? 0
  const near = clamp(((aim - g.d) / Math.max(12, v * 0.9)) * 3.2, -1, 1)
  let steer = near
  if (g.state === 'air') {
    // towards the middle of where it will come down
    let i = Math.floor(g.s)
    while (i < c.length && !c.solid[i]) i++
    const { p, l } = c.frame(Math.max(i, g.s))
    const side = [0, 1, 2].reduce((n, k) => n + (g.p[k] - p[k]) * l[k], 0), drift = [0, 1, 2].reduce((n, k) => n + g.v[k] * l[k], 0)
    steer = clamp(-(side + drift * 0.7) * 0.5, -1, 1)
  }
  let [gas, brake] = [1, 0]
  if (game === 'loop' && g.state === 'road') {
    // slow down for what comes
    for (let a = 0; a < (v * v) / 14 + 10; a += 4) {
      const i = Math.min(c.length, Math.round(g.s + a))
      const { l, u } = c.frame(i)
      const can = Math.sqrt(Math.max(60, (2.0 * 9.81 * g.car.grip * clamp(u[1] + (v * v * c.press[i]) / 9.81, 0.6, 2.2) + 9.81 * Math.abs(l[1])) / Math.max(1e-4, Math.abs(c.veer[i]))))
      if (v > Math.sqrt(can * can + 14 * a)) [gas, brake] = [0, 1]
    }
  }
  return { steer, gas: g.clock < 0 ? 0 : gas, brake, nitro: g.clock > (game === 'jump' ? 4 : 2) && gas > 0 && g.state === 'road' }
}
function play(game, m, drive = pilot, row) {
  const g = new Stunt(game, m, row, COURSES[game])
  let t = 0
  const seen = []
  for (; g.state !== 'end' && t < 400; t += DT) {
    g.advance(DT, drive(g))
    seen.push(...g.events.splice(0))
    assert([...g.p, ...g.f, ...g.u, g.speed].every(Number.isFinite), `${game}: lost its numbers`)
  }
  assert(g.state === 'end', `${game} never ends: ${g.state} at ${g.s.toFixed(0)} m, ${g.speed.toFixed(1)} m/s`)
  return { g, seen, t }
}

const lines = []
const wrong = []
for (const { id, m } of cars) {
  const a = play('jump', m)
  const again = play('jump', m, pilot, a.g.result.reach)
  const b = play('bridge', m)
  const l = play('loop', m)
  const backs = l.seen.filter((e) => e.kind === 'back').length
  lines.push([a, b, l])
  if (!quiet)
    console.log(
      id.slice(0, 26).padEnd(27) + `${m.hp} hp`.padStart(7),
      `| jump ${a.g.result.feet} ft at ${Math.round(a.g.top * 2.237)} mph in ${a.t.toFixed(0)} s; next row ${again.g.row}: ${again.g.buses} ${again.g.result.why ?? 'clear'}`.padEnd(64),
      `| bridge ${b.g.gaps} gaps ${b.g.result.feet} ft ${b.t.toFixed(0)} s`.padEnd(36),
      `| loops ${l.g.result?.score?.toFixed(1)} s, set back ${backs}`,
    )
  if (!a.g.result.valid || a.g.result.feet < 150) wrong.push(`${id} cannot jump: ${JSON.stringify(a.g.result)}`)
  if (again.g.result.why || play('jump', m, pilot, a.g.result.reach + 2).g.result.why !== 'short') wrong.push(`${id}: a row it can just clear is off`)
  if (!b.g.result.valid || b.g.gaps < 5) wrong.push(`${id} clears too few gaps`)
  if (!l.g.result?.valid || backs) wrong.push(`${id} has trouble with the loops`)
}
assert.deepEqual(wrong, [])
assert(new Set(lines.map((x) => x[0].g.result.feet)).size > 25, 'the jump tells vehicles apart')
assert(new Set(lines.map((x) => x[1].g.gaps)).size > 5, 'the bridge tells vehicles apart')

// rules
assert.deepEqual([-COUNT, -2.3, -1.1, 0].map(lamp), [-1, 0, 1, 2], 'red, yellow, green')
const { m } = cars.find((c) => c.id.includes('camaro'))
assert(play('jump', m, (g) => ({ ...pilot(g), gas: 1 })).seen.some((e) => e.kind === 'early'), 'holding the gas at red spins the wheels')
assert(play('jump', m).seen.some((e) => e.kind === 'go' && e.perfect), 'a perfect start')
let flown = 0
const flip = play('jump', m, (g) => {
  const p = pilot(g)
  if (g.state !== 'air' || g.result) flown = 0
  else p.gas = Number(++flown > 6 && g.turnedBy < 5.6)
  return p
})
console.log('flip:', JSON.stringify(flip.g.result))
assert(flip.g.result.flips === 1 && flip.g.result.score === flip.g.result.feet + 100, 'a flip counts')
const nose = play('jump', m, (g) => ({ ...pilot(g), gas: Number(g.state !== 'air'), brake: Number(g.state === 'air' && g.v[1] < -12) }))
console.log('nose first:', JSON.stringify(nose.g.result))
assert(!nose.g.result.valid, 'landing on the nose does not count')
const idle = play('bridge', m, () => ({ steer: 0, gas: 0, brake: 0, nitro: false }))
assert(idle.g.gaps === 0, 'whoever waits falls with the bridge')
console.log('left all the way to the wall:', play('loop', m, (g) => ({ ...pilot(g), steer: g.s < 1640 ? 1 : pilot(g).steer })).g.result.score)
const slow = play('loop', m, (g) => ({ steer: 0, gas: g.speed < 24 ? 1 : 0, brake: 0, nitro: false }))
console.log('dawdling:', slow.g.result.score, 'set back', slow.seen.filter((e) => e.kind === 'back').length)
console.log('all checks passed')
