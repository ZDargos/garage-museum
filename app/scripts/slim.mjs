// Makes the models cheap to draw without a visible difference:
//  1. drops triangles hidden from every place the camera can reach (above the floor, and below it for the reflection)
//     (doors and other moving parts count closed, halfway and open)
//  2. stores coarser index lists over the same vertices, each within a known error in millimetres; scene.ts picks one by pixel size
//  3. writes light.glb next to it: the same vehicle for a quick look and always closed, which the garages keep in memory for the whole collection
// The halls keep every triangle; they are only cut into stretches, so that those out of view can be skipped.
//   node scripts/slim.mjs [name ...]     (vehicle folders, night or warehouse; everything when none is named; for models already done only light.glb is made)
import { spawn } from 'node:child_process'
import { mkdtempSync, readdirSync, readFileSync } from 'node:fs'
import { createServer } from 'node:http'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { NodeIO } from '@gltf-transform/core'
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions'
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer'

// millimetres of error (must match LEVELS in scene.ts), and how far a surface's direction may bend: only matt finishes hide much
const ABOVE = [{ mm: 0 }, { mm: 1, gloss: 0.01, matt: 0.025 }]
const BELOW = [{ mm: 3, gloss: 0.03, matt: 0.08 }]
const THIN = { mm: 0.3, gloss: 0.01, matt: 0.04 } // with --thin, for the heaviest models: the finest level itself
const LIGHT = [{ mm: 4, gloss: 0.04, matt: 0.3, light: true }, { mm: 8, gloss: 0.15, matt: 0.5, light: true }] // above and below, for light.glb: matt parts need no care at a quick look
const sharp = createRequire(new URL('../node_modules/@gltf-transform/cli/package.json', import.meta.url))('sharp')
const root = new URL('../src/vehicles/', import.meta.url)
const HALLS = { night: '../public/night/hall.glb', warehouse: '../public/warehouse/hall.glb' }
const given = process.argv.slice(2).filter((a) => a !== '--thin')
const names = given.length ? given : [...Object.keys(HALLS), ...readdirSync(root)]

await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready])
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder })

/** Runs in the browser: which triangles does each group of eyes see? One byte per triangle and group. */
function look() {
  const N = 2048
  const gl = document.createElement('canvas').getContext('webgl2')
  const prog = gl.createProgram()
  const shader = (type, src) => {
    const s = gl.createShader(type)
    gl.shaderSource(s, src)
    gl.compileShader(s)
    gl.attachShader(prog, s)
  }
  shader(gl.VERTEX_SHADER, `#version 300 es
    in vec3 p; uniform mat4 m; flat out int id;
    void main() { id = gl_VertexID / 3 + 1; gl_Position = m * vec4(p, 1.0); }`)
  shader(gl.FRAGMENT_SHADER, `#version 300 es
    precision highp float; precision highp int; flat in int id; out vec4 c;
    void main() { c = vec4(id & 255, (id >> 8) & 255, (id >> 16) & 255, 255) / 255.0; }`)
  gl.bindAttribLocation(prog, 0, 'p')
  gl.linkProgram(prog)
  gl.useProgram(prog)
  gl.bindFramebuffer(gl.FRAMEBUFFER, gl.createFramebuffer())
  for (const [format, at] of [[gl.RGBA8, gl.COLOR_ATTACHMENT0], [gl.DEPTH_COMPONENT24, gl.DEPTH_ATTACHMENT]]) {
    const b = gl.createRenderbuffer()
    gl.bindRenderbuffer(gl.RENDERBUFFER, b)
    gl.renderbufferStorage(gl.RENDERBUFFER, format, N, N)
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, at, gl.RENDERBUFFER, b)
  }
  gl.viewport(0, 0, N, N)
  gl.enable(gl.DEPTH_TEST)
  gl.enableVertexAttribArray(0)
  const pixels = new Uint8Array(N * N * 4)
  const ids = new Uint32Array(pixels.buffer)
  window.see = async (job) => {
    const { groups, single, both, centre, radius } = await (await fetch(`/${job}.json`)).json()
    const pos = await (await fetch(`/${job}.bin`)).arrayBuffer()
    const buf = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER, buf)
    gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW)
    gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0)
    const total = single + both
    const out = new Uint8Array(total * groups.length)
    for (const [g, eyes] of groups.entries())
      for (const e of eyes) {
        // aimed at the middle of the vehicle and just wide enough for all of it
        const d = e.map((v, i) => centre[i] - v)
        const L = Math.hypot(...d)
        const f = d.map((v) => v / L)
        const h = Math.hypot(f[0], f[2])
        const r = [-f[2] / h, 0, f[0] / h]
        const u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
        const z = 1 / Math.tan(Math.min(1.2, Math.asin(Math.min(0.93, radius / L))))
        const near = Math.max(0.1, L - radius * 1.5)
        const far = L + radius * 1.5
        const a = (far + near) / (near - far)
        const b = (2 * far * near) / (near - far)
        const t = (v) => -(v[0] * e[0] + v[1] * e[1] + v[2] * e[2])
        const m = [0, 1, 2].flatMap((i) => [z * r[i], z * u[i], -a * f[i], f[i]]).concat([z * t(r), z * t(u), -a * t(f) + b, t(f)])
        gl.uniformMatrix4fv(gl.getUniformLocation(prog, 'm'), false, m)
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)
        gl.enable(gl.CULL_FACE)
        gl.drawArrays(gl.TRIANGLES, 0, single * 3)
        gl.disable(gl.CULL_FACE)
        gl.drawArrays(gl.TRIANGLES, single * 3, both * 3)
        gl.readPixels(0, 0, N, N, gl.RGBA, gl.UNSIGNED_BYTE, pixels)
        const base = g * total - 1
        for (let i = 0, last = 0; i < ids.length; i++)
          if (ids[i] !== last) {
            last = ids[i]
            if (last) out[base + (last & 0xffffff)] = 1
          }
      }
    gl.deleteBuffer(buf)
    await fetch(`/${job}`, { method: 'POST', body: out })
    return gl.getError()
  }
}

const jobs = new Map()
const server = createServer(async (req, res) => {
  const [job, kind] = req.url.slice(1).split('.')
  const j = jobs.get(job)
  if (req.method === 'POST') {
    const parts = []
    for await (const p of req) parts.push(p)
    j.seen = Buffer.concat(parts)
    return res.end()
  }
  if (j) return res.end(kind === 'bin' ? Buffer.from(j.pos.buffer) : JSON.stringify(j.info))
  res.setHeader('content-type', 'text/html')
  res.end(`<script>(${look})()</script>`)
})
await new Promise((r) => server.listen(0, '127.0.0.1', r))
const home = `http://127.0.0.1:${server.address().port}/`
const edge = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', [
  '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${mkdtempSync(join(tmpdir(), 'slim-'))}`, '--no-first-run', home,
], { stdio: ['ignore', 'ignore', 'pipe'] })
const port = await new Promise((r) => edge.stderr.on('data', (d) => /127\.0\.0\.1:(\d+)/.test(d) && r(RegExp.$1)))
let page
while (!page) {
  await new Promise((r) => setTimeout(r, 200))
  page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.url === home)
}
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((r) => (ws.onopen = r))
let calls = 0
const waiting = new Map()
ws.onmessage = (m) => {
  const d = JSON.parse(m.data)
  waiting.get(d.id)?.(d.result ?? d.error)
}
const cmd = (method, params = {}) => new Promise((r) => (waiting.set(++calls, r), ws.send(JSON.stringify({ id: calls, method, params }))))
const run = async (expression) => {
  const r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description)
  return r.result.value
}
while (!(await run('!!window.see'))) await new Promise((r) => setTimeout(r, 100))

/** Gives a part its new index lists, one after the other, and only the vertices they use. */
function compact(doc, prim, lists) {
  // vertices go in order of first use, which also compresses best
  const to = new Map()
  for (const l of lists) for (const i of l) if (!to.has(i)) to.set(i, to.size)
  const index = lists.flatMap((l) => Array.from(l, (i) => to.get(i)))
  const array = to.size < 65535 ? new Uint16Array(index) : new Uint32Array(index)
  prim.setIndices(doc.createAccessor().setType('SCALAR').setArray(array).setBuffer(doc.getRoot().listBuffers()[0]))
  for (const name of prim.listSemantics()) {
    const a = prim.getAttribute(name)
    const size = a.getElementSize()
    const old = a.getArray()
    const arr = new old.constructor(to.size * size)
    for (const [i, j] of to) arr.set(old.subarray(i * size, (i + 1) * size), j * size)
    prim.setAttribute(name, a.clone().setArray(arr))
  }
}

/** Cuts the big parts of a hall section into four stretches along the row. */
function cut(doc) {
  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh()
    for (const prim of mesh?.listPrimitives() ?? []) {
      const idx = prim.getIndices().getArray()
      if (idx.length < 3000) continue
      const [m, a, stretches] = [node.getWorldMatrix(), prim.getAttribute('POSITION'), [[], [], [], []]]
      for (let i = 0; i < idx.length; i += 3) {
        const [x, y, z] = a.getElement(idx[i], [])
        const at = (m[0] * x + m[4] * y + m[8] * z + m[12]) / 4.8 + 2
        stretches[Math.max(0, Math.min(3, Math.floor(at)))].push(idx[i], idx[i + 1], idx[i + 2])
      }
      for (const s of stretches) {
        if (!s.length) continue
        const part = prim.clone()
        mesh.addPrimitive(part)
        compact(doc, part, [s])
      }
      prim.dispose()
    }
  }
}

function read(doc) {
  const prims = []
  for (const node of doc.getRoot().listNodes())
    for (const prim of node.getMesh()?.listPrimitives() ?? []) {
      const m = node.getWorldMatrix()
      const a = prim.getAttribute('POSITION')
      const pos = new Float32Array(a.getCount() * 3)
      const e = []
      for (let i = 0; i < a.getCount(); i++) {
        a.getElement(i, e)
        for (let k = 0; k < 3; k++) pos[i * 3 + k] = m[k] * e[0] + m[4 + k] * e[1] + m[8 + k] * e[2] + m[12 + k]
      }
      const mat = prim.getMaterial()
      prims.push({
        prim, pos,
        part: node.getExtras().swing ? node.getExtras() : null,
        idx: new Uint32Array(prim.getIndices().getArray()),
        glass: mat.getAlphaMode() === 'BLEND',
        both: mat.getDoubleSided(),
        gloss: mat.getRoughnessFactor() < 0.6 || mat.getMetallicFactor() > 0.5 || !!mat.getExtension('KHR_materials_clearcoat'),
        weld: MeshoptSimplifier.generatePositionRemap(pos, 3),
      })
      prims.at(-1).lock = creases(prims.at(-1))
    }
  return prims
}

/** Everywhere the camera can be, as the limits in scene.ts and garage.ts allow; further away stands for the neighbouring bays. */
function eyes({ dist = 9.2, aim = 0.88 }) {
  const ring = (pitches, dists, turns, side) =>
    dists.flatMap((k) =>
      pitches.flatMap((p, j) =>
        Array.from({ length: turns }, (_, i) => {
          const yaw = ((i + j / pitches.length) / turns) * 2 * Math.PI
          const r = k * dist
          return [Math.sin(yaw) * Math.cos(p) * r, side * (aim + Math.sin(p) * r), Math.cos(yaw) * Math.cos(p) * r]
        }),
      ),
    )
  return [
    [...ring([0.03, 0.12, 0.2, 0.3, 0.42], [0.46, 1.1], 40, 1), ...ring([0.05, 0.15], [1.8], 40, 1)],
    ring([0.03, 0.12, 0.27, 0.42], [0.46, 1.1], 36, -1),
  ]
}

/** Sets keep: the triangles each group of eyes sees, with two rings around them so that nothing a sample missed is lost. */
async function visible(id, prims, groups, poses) {
  const count = (l) => l.reduce((n, p) => n + p.idx.length / 3, 0)
  const solid = prims.filter((p) => !p.glass).sort((a, b) => a.both - b.both)
  const total = count(solid)
  const single = count(solid.filter((p) => !p.both))
  const seen = new Uint8Array(total * groups.length)
  for (const open of poses) {
    const pos = new Float32Array(total * 9)
    const lo = [1e9, 1e9, 1e9]
    const hi = [-1e9, -1e9, -1e9]
    let o = 0
    for (const p of solid) {
      const at = p.part && open ? swung(p.pos, p.part, open) : p.pos
      for (const i of p.idx)
        for (let k = 0; k < 3; k++) {
          const v = (pos[o++] = at[i * 3 + k])
          lo[k] = Math.min(lo[k], v)
          hi[k] = Math.max(hi[k], v)
        }
    }
    const centre = lo.map((v, k) => (v + hi[k]) / 2)
    const job = { pos, info: { groups, single, both: total - single, centre, radius: Math.hypot(...lo.map((v, k) => hi[k] - v)) / 2 } }
    jobs.set(id, job)
    if (await run(`see('${id}')`)) throw new Error('GL error')
    jobs.delete(id)
    job.seen.forEach((v, i) => (seen[i] |= v))
  }
  for (const p of prims) p.keep = groups.map(() => p.idx)
  groups.forEach((_, g) => {
    let at = g * total
    for (const p of solid) {
      const n = p.idx.length / 3
      let on = seen.subarray(at, at + n)
      at += n
      const corner = (t, c) => p.weld[p.idx[t * 3 + c]]
      for (let ring = 0; ring < 2; ring++) {
        const near = new Uint8Array(p.weld.length)
        for (let t = 0; t < n; t++) if (on[t]) near[corner(t, 0)] = near[corner(t, 1)] = near[corner(t, 2)] = 1
        on = Uint8Array.from({ length: n }, (_, t) => near[corner(t, 0)] | near[corner(t, 1)] | near[corner(t, 2)])
      }
      p.keep[g] = p.idx.filter((_, i) => on[Math.floor(i / 3)])
    }
  })
}

/** Positions turned about a part's hinge, as swing in scene.ts does it. */
function swung(pos, { hinge, axis, turn }, open) {
  const [c, s] = [Math.cos(turn * open), Math.sin(turn * open)]
  const [a, b] = axis === 'x' ? [1, 2] : [2, 0]
  const out = pos.slice()
  for (let i = 0; i < pos.length; i += 3) {
    const [u, v] = [pos[i + a] - hinge[a], pos[i + b] - hinge[b]]
    out[i + a] = hinge[a] + u * c - v * s
    out[i + b] = hinge[b] + u * s + v * c
  }
  return out
}

/** Marks the vertices on real edges, where the surface turns by more than 15 degrees or its picture jumps; the simplifier may only blend across the others. */
function creases({ prim, weld }) {
  const sharp = new Set()
  for (const [name, limit] of [['NORMAL', 0.26], ['TEXCOORD_0', 0.0005]]) {
    const a = prim.getAttribute(name)
    const first = []
    for (let i = 0; a && i < weld.length; i++) {
      const e = a.getElement(i, [])
      const f = (first[weld[i]] ??= e)
      if (Math.hypot(...e.map((v, k) => v - f[k])) > limit) sharp.add(weld[i])
    }
  }
  return Uint8Array.from(weld, (w) => (sharp.has(w) ? 2 : 0))
}

/** Moves no surface by more than the given millimetres, and no shade or picture noticeably. */
function coarser(p, idx, { mm, gloss, matt, light }) {
  if (!idx.length || !mm) return idx
  const tol = p.gloss ? gloss : matt
  const err = mm / 1000
  const attrs = [['NORMAL', 3, tol], ['COLOR_0', 1, tol], ['TEXCOORD_0', 2, mm / 3000]].filter(([name]) => p.prim.getAttribute(name))
  const stride = attrs.reduce((n, [, size]) => n + size, 0)
  const data = new Float32Array((p.pos.length / 3) * stride)
  const e = []
  let at = 0
  for (const [name, size] of attrs) {
    const a = p.prim.getAttribute(name)
    for (let i = 0; i < a.getCount(); i++) {
      a.getElement(i, e)
      for (let k = 0; k < size; k++) data[i * stride + at + k] = e[k]
    }
    at += size
  }
  const weights = attrs.flatMap(([, size, t]) => Array(size).fill(err / t))
  return MeshoptSimplifier.simplifyWithAttributes(idx, p.pos, 3, data, stride, weights, light && !p.gloss ? null : p.lock, 0, err, ['ErrorAbsolute', 'Permissive', ...(light ? ['Prune'] : [])])[0]
}

/** The same triangles in an order the graphics chip's vertex cache likes. */
function ordered(idx) {
  if (!idx.length) return idx
  const out = idx.slice()
  const [remap] = MeshoptEncoder.reorderMesh(out, true, false)
  const back = new Uint32Array(remap.length)
  remap.forEach((to, from) => to !== 0xffffffff && (back[to] = from))
  return out.map((i) => back[i])
}

/** The model without what is never seen, at every level of detail. Returns the triangles of each level. */
async function thin(doc, id) {
  const prims = read(doc)
  if (process.argv.includes('--thin')) for (const p of prims) p.idx = coarser(p, p.idx, THIN)
  const info = JSON.parse(readFileSync(new URL(`${id}/vehicle.json`, root), 'utf8'))
  await visible(id, prims, eyes(info), prims.some((p) => p.part) ? [0, 0.5, 1] : [0])
  const sums = [...ABOVE, ...BELOW].fill(0)
  for (const p of prims) {
    const lists = [...ABOVE.map((l) => [p.keep[0], l]), ...BELOW.map((l) => [p.keep[1], l])].map((a) => ordered(coarser(p, ...a)))
    lists.forEach((l, i) => (sums[i] += l.length / 3))
    if (!lists.some((l) => l.length)) {
      p.prim.dispose()
      continue
    }
    compact(doc, p.prim, lists)
    p.prim.setExtras({ levels: lists.map((l) => l.length) })
  }
  return sums
}

function tidy(doc) {
  const model = doc.getRoot()
  for (const a of model.listAccessors()) if (a.listParents().every((x) => x === model)) a.dispose()
  for (const n of model.listNodes()) if (n.getMesh() && !n.getMesh().listPrimitives().length) n.dispose()
  for (const m of model.listMeshes()) if (!m.listPrimitives().length) m.dispose()
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER })
}

/** Writes light.glb from a finished model.glb: one list seen from above the floor, one from below, and pictures a quarter the size. */
async function light(id) {
  const doc = await io.read(fileURLToPath(new URL(`${id}/model.glb`, root)))
  let [triangles, bytes] = [0, 0]
  const prims = read(doc)
  for (const p of prims) {
    const levels = p.prim.getExtras().levels
    p.lists = [p.idx.slice(0, levels[0]), p.idx.slice(-levels.at(-1) || p.idx.length)]
  }
  if (prims.some((p) => p.part)) {
    // it never opens, so what only shows then can go
    const info = JSON.parse(readFileSync(new URL(`${id}/vehicle.json`, root), 'utf8'))
    for (const [g, from] of eyes(info).entries()) {
      for (const p of prims) p.idx = p.lists[g]
      await visible(id, prims, [from], [0])
      for (const p of prims) p.lists[g] = p.keep[0]
    }
  }
  for (const p of prims) {
    const lists = p.lists.map((l, i) => ordered(coarser(p, l, LIGHT[i])))
    if (!lists.some((l) => l.length)) {
      p.prim.dispose()
      continue
    }
    compact(doc, p.prim, lists)
    p.prim.setExtras({ levels: lists.map((l) => l.length) })
    triangles += lists[0].length / 3
    for (const a of [p.prim.getIndices(), ...p.prim.listAttributes()]) bytes += a.getArray().byteLength
  }
  for (const t of doc.getRoot().listTextures()) {
    const [w, h] = t.getSize().map((v) => Math.max(Math.min(v, 64), v / 4))
    t.setImage(await sharp(t.getImage()).resize(w, h).webp({ quality: 88 }).toBuffer()).setMimeType('image/webp')
    bytes += (w * h * 4 * 4) / 3
  }
  tidy(doc)
  const file = fileURLToPath(new URL(`${id}/light.glb`, root))
  await io.write(file, doc)
  const kb = readFileSync(file).length / 1024
  console.log(id.padEnd(34), 'light:', triangles, 'triangles,', kb | 0, 'KB,', (bytes / 1024) | 0, 'KB in memory')
  lights.push([triangles, kb, bytes / 1024])
}

const lights = []
const sizes = [0, 0]
for (const id of names) {
  const hall = HALLS[id]
  const file = fileURLToPath(hall ? new URL(hall, import.meta.url) : new URL(`${id}/model.glb`, root))
  const before = readFileSync(file).length
  const doc = await io.read(file)
  const model = doc.getRoot()
  if (model.getExtras().slim) {
    if (!hall) await light(id)
    continue
  }
  model.setExtras({ slim: true })
  const count = () => model.listMeshes().flatMap((m) => m.listPrimitives()).reduce((n, p) => n + p.getIndices().getCount() / 3, 0)
  const full = count()
  // an open door shows surfaces from behind
  if (model.listNodes().some((n) => n.getExtras().swing)) for (const m of model.listMaterials()) m.setDoubleSided(true)
  const sums = hall ? (cut(doc), [count()]) : await thin(doc, id)
  tidy(doc)
  await io.write(file, doc)
  const after = readFileSync(file).length
  sizes[0] += before
  sizes[1] += after
  console.log(id.padEnd(34), full, '->', sums.map(Math.round).join(' '), `| ${(before / 1024) | 0} -> ${(after / 1024) | 0} KB`)
  if (!hall) await light(id)
}
if (lights.length) console.log('light versions:', ...[0, 1, 2].map((k) => Math.round(lights.reduce((n, l) => n + l[k], 0) / (k ? 1024 : 1))), '(triangles, MB, MB in memory)')
console.log((sizes[0] / 1e6).toFixed(1), '->', (sizes[1] / 1e6).toFixed(1), 'MB')
await Promise.race([cmd('Browser.close'), new Promise((r) => setTimeout(r, 1000))])
process.exit(0)
