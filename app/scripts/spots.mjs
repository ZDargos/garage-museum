// Finds where the wheels and lamps of every vehicle are, so that it can be driven, and writes src/vehicles/<id>/drive.json:
//   wheels: [z, radius, half width, x] per axle, front first (x is 0 on a motorcycle)
//   lamps:  [x, y, z, size] of the right headlamp and the right tail lamp, in metres (x is 0 for a single one in the middle; a fifth number is
//           the x of the left one where it is no mirror image). Pop-up headlamps count as raised.
// For motorcycles also public/track/<id>.bin: one bit per vertex, in the order of the model, set for what turns with a wheel.
// node scripts/spots.mjs [id ...]        FIX holds what the shapes alone do not tell, z of a lamp always comes from the shape; still lists wheels with a hole that only their fender hides
import fs from 'node:fs'
import { NodeIO } from '@gltf-transform/core'
import { ALL_EXTENSIONS } from '@gltf-transform/extensions'
import { MeshoptDecoder } from 'meshoptimizer'

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder })
const FIX = JSON.parse(fs.readFileSync(new URL('./spots.json', import.meta.url), 'utf8'))
const only = process.argv.slice(2)
const mid = (v) => [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)]
const round = (v) => v.map((n) => Math.round(n * 1000) / 1000)

/** Where a straight line along the vehicle, from outside, first meets it at x, y; end is 1 from the front, -1 from behind. */
function surface(shapes, x, y, end) {
  let z = null
  for (const { points, index } of shapes)
    for (let i = 0; i < index.length; i += 3) {
      const [a, b, c] = [points[index[i]], points[index[i + 1]], points[index[i + 2]]]
      const d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
      if (!d) continue
      const u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
      const v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
      if (u < 0 || v < 0 || u + v > 1) continue
      const hit = u * a[2] + v * b[2] + (1 - u - v) * c[2]
      if (z === null || hit * end > z * end) z = hit
    }
  return z
}

/** The loose pieces of a shape: lists of vertex numbers, joined where triangles or positions meet. */
function pieces(points, index) {
  const up = points.map((_, i) => i)
  const top = (i) => {
    while (up[i] !== i) i = up[i] = up[up[i]]
    return i
  }
  const at = new Map()
  points.forEach((p, i) => {
    const k = p.map((n) => Math.round(n * 5000)).join()
    if (at.has(k)) up[top(i)] = top(at.get(k))
    else at.set(k, i)
  })
  for (let i = 0; i < index.length; i += 3) for (const k of [1, 2]) up[top(index[i + k])] = top(index[i])
  const out = new Map()
  points.forEach((_, i) => {
    const t = top(i)
    if (!out.has(t)) out.set(t, [])
    out.get(t).push(i)
  })
  return [...out.values()]
}

/** Which vertices turn with a wheel: pieces centred on its axle, or repeated evenly around it. Forks, chains and calipers are neither. */
function turning({ points, index }, wheels) {
  const yes = new Uint8Array(points.length)
  const all = pieces(points, index)
  for (const [z, r, half] of wheels) {
    const inside = []
    for (const list of all) {
      let [far, y0, z0, x0] = [0, 0, 0, 0]
      let wide = 0
      for (const i of list) {
        const [px, py, pz] = points[i]
        far = Math.max(far, Math.hypot(py - r, pz - z))
        wide = Math.max(wide, Math.abs(px))
        x0 += px / list.length
      }
      if (far > r * 1.05 || wide > half + 0.08) continue
      const box = [1, 2].map((k) => list.reduce(([a, b], i) => [Math.min(a, points[i][k]), Math.max(b, points[i][k])], [Infinity, -Infinity]))
      y0 = (box[0][0] + box[0][1]) / 2 - r
      z0 = (box[1][0] + box[1][1]) / 2 - z
      inside.push({ list, off: Math.hypot(y0, z0), angle: Math.atan2(y0, z0), x0 })
    }
    for (const p of inside) {
      const alike = inside.filter((q) => Math.abs(q.off - p.off) < r * 0.06 && Math.abs(q.x0 - p.x0) < 0.02 && Math.abs(q.list.length - p.list.length) <= Math.max(6, p.list.length * 0.3))
      const lean = Math.hypot(...[Math.cos, Math.sin].map((f) => alike.reduce((n, q) => n + f(q.angle), 0))) / alike.length
      if (p.off < r * 0.1 || (alike.length > 2 && lean < 0.3)) for (const i of p.list) yes[i] = 1
    }
  }
  return yes
}

for (const id of fs.readdirSync('src/vehicles')) {
  if (only.length && !only.includes(id)) continue
  const doc = await io.read(`src/vehicles/${id}/model.glb`)
  const by = {}
  const all = [Infinity, -Infinity]
  const shapes = []
  const raised = []
  for (const node of doc.getRoot().listNodes())
    for (const p of node.getMesh()?.listPrimitives() ?? []) {
      const list = (by[p.getMaterial().getName()] ??= [])
      const a = p.getAttribute('POSITION')
      const m = node.getWorldMatrix()
      const e = []
      const from = list.length
      const { swing, hinge, axis, turn } = { ...node.getParentNode()?.getExtras(), ...node.getExtras() }
      const up = swing === 'lamps'
      if (up && axis !== 'x') throw new Error(`${id}: lamps that turn about ${axis}`)
      for (let i = 0; i < a.getCount(); i++) {
        a.getElement(i, e)
        const v = [0, 1, 2].map((k) => m[k] * e[0] + m[4 + k] * e[1] + m[8 + k] * e[2] + m[12 + k])
        if (up) {
          const [y, z, c, s] = [v[1] - hinge[1], v[2] - hinge[2], Math.cos(turn), Math.sin(turn)]
          v[1] = hinge[1] + c * y - s * z
          v[2] = hinge[2] + s * y + c * z
          if (/lens|reflector|glass|light/i.test(p.getMaterial().getName()) && v[0] > 0) raised.push(v)
        }
        list.push(v)
        all[0] = Math.min(all[0], v[2])
        all[1] = Math.max(all[1], v[2])
      }
      shapes.push({ name: p.getMaterial().getName(), points: list.slice(from), index: p.getIndices().getArray() })
    }
  const pick = (test) => Object.entries(by).flatMap(([n, v]) => (test.test(n) ? v : []))
  const tyres = pick(/^(rubber|tire)/)
  const wide = Math.max(...tyres.map((v) => Math.abs(v[0])), 0)
  const bike = wide < 0.4
  const wheels = [1, -1].map((end) => {
    const low = tyres.filter((v) => v[1] < 0.06 && v[2] * end > 0)
    if (!low.length) return null
    const z0 = mid(low.map((v) => v[2]))
    const mine = tyres.filter((v) => Math.abs(v[2] - z0) < 0.5)
    const waist = mine.filter((v) => v[1] > 0.18 && v[1] < 0.42)
    const z = (Math.max(...waist.map((v) => v[2])) + Math.min(...waist.map((v) => v[2]))) / 2
    const r = Math.max(...mine.filter((v) => Math.abs(v[2] - z) < 0.05).map((v) => v[1])) / 2
    const xs = mine.map((v) => Math.abs(v[0]))
    const [out, inn] = [Math.max(...xs), bike ? 0 : Math.min(...xs)]
    return round(bike ? [z, r, out + 0.02, 0] : [z, r, (out - inn) / 2 + 0.02, (out + inn) / 2])
  })
  // the lamp is the middle of the lens on the right-hand side, near that end of the vehicle
  const lamp = (tests, end) => {
    for (const test of tests) {
      const lens = pick(test).filter((v) => (end > 0 ? v[2] > all[1] - (bike ? 0.75 : 0.95) : v[2] < all[0] + (bike ? 0.6 : 0.75)) && v[1] > (bike ? 0.5 : 0.45) && v[0] >= (bike ? 0 : 0.25))
      if (lens.length < 12) continue
      const x = mid(lens.map((v) => v[0])), y = mid(lens.map((v) => v[1]))
      const near = lens.filter((v) => Math.hypot(v[0] - x, v[1] - y) < 0.25)
      const z = end > 0 ? Math.max(...near.map((v) => v[2])) : Math.min(...near.map((v) => v[2]))
      const size = Math.min(0.2, Math.max(0.06, (Math.max(...near.map((v) => v[1])) - Math.min(...near.map((v) => v[1]))) / 2))
      return round([bike && x < 0.05 ? 0 : x, y, z, size])
    }
    return null
  }
  const found = {
    wheels,
    lamps: [lamp([/^lamps$/, /reflector/, /lens_clear/i, /light/i], 1), lamp([/lens_red/, /tail|brake/i, /light/i], -1)],
  }
  const fix = FIX[id] ?? {}
  fix.wheels?.forEach((w, i) => w && (found.wheels[i] = w))
  if (raised.length) {
    const [[x0, x1], [y0, y1]] = [0, 1].map((k) => [Math.min(...raised.map((v) => v[k])), Math.max(...raised.map((v) => v[k]))])
    found.lamps[0] = [(x0 + x1) / 2, (y0 + y1) / 2, 0, (y1 - y0) / 2]
  }
  fix.lamps?.forEach((w, i) => w && (found.lamps[i] = w))
  found.lamps = found.lamps.map((l, i) => l && round([l[0], l[1], surface(shapes, l[0], l[1], i ? -1 : 1) ?? l[2], Math.min(l[3], bike ? 0.09 : 0.2), ...l.slice(4)]))
  console.log(id.padEnd(31), JSON.stringify(found))
  if ([...found.wheels, ...found.lamps].includes(null)) console.log('  MISSING something: add it to scripts/spots.json')
  fs.writeFileSync(`src/vehicles/${id}/drive.json`, JSON.stringify(found) + '\n')
  if (!bike) continue
  const marks = shapes.map((s) => turning(s, found.wheels.filter((_, i) => !fix.still?.includes(i))))
  const bits = new Uint8Array(Math.ceil(marks.reduce((n, m) => n + m.length, 0) / 8))
  let n = 0
  for (const m of marks) for (const on of m) (bits[n >> 3] |= on << (n & 7)), n++
  fs.writeFileSync(`public/track/${id}.bin`, bits)
  console.log('  turns:', shapes.map((s, i) => [s.name, Math.round((100 * marks[i].reduce((a, b) => a + b, 0)) / marks[i].length)]).filter(([, p]) => p).map(([a, p]) => `${a} ${p}%`).join(', '))
}
