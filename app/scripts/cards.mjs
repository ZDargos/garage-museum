// Photographs every vehicle for the cards the garages show while the camera flies past or a model still loads.
// Run it after adding or changing vehicles, with the dev server up:  node scripts/cards.mjs [port]
import { spawn } from 'node:child_process'
import { mkdtempSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const port = process.argv[2] ?? 9355
const sharp = createRequire(new URL('../node_modules/@gltf-transform/cli/package.json', import.meta.url))('sharp')
const src = new URL('../src/', import.meta.url)
const [W, H, COLS, WIDTH] = [408, 227, 5, 5.8] // pixels per card, cards per row, metres across
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const edge = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', [
  '--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), 'cards-'))}`, '--no-first-run', '--window-size=900,600', 'about:blank',
], { stdio: 'ignore' })
let page
for (let i = 0; i < 80 && !page; i++) {
  await sleep(250)
  page = await fetch(`http://127.0.0.1:${port}/json`).then((r) => r.json()).then((l) => l.find((t) => t.type === 'page')).catch(() => 0)
}
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((r) => (ws.onopen = r))
let id = 0
const waiting = new Map()
ws.onmessage = (m) => {
  const d = JSON.parse(m.data)
  waiting.get(d.id)?.(d.result ?? d.error)
}
const cmd = (method, params = {}) => new Promise((r) => (waiting.set(++id, r), ws.send(JSON.stringify({ id, method, params }))))
const run = async (expression) => {
  const r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description)
  return r.result.value
}
await cmd('Page.enable')
await cmd('Page.addScriptToEvaluateOnNewDocument', { source: "localStorage.setItem('garage','night')" })
await cmd('Page.navigate', { url: 'http://localhost:5173/' })
for (let i = 0; i < 100; i++) {
  await sleep(300)
  if (await run("!!window.showroom?.halls?.length && !document.querySelector('.curtain.closed')").catch(() => 0)) break
}
const ids = await run(`(async () => {
  const list = (await import('/src/vehicles.ts')).vehicles, s = window.showroom
  const { loadVehicle, dispose, VIEW } = await import('/src/scene.ts')
  const { YAW, AZIMUTH: A, DIST } = await import('/src/garage.ts')
  s.loadId++; s.wake = () => {}; cancelAnimationFrame(s.raf); s.idle = false
  const spin = [...s.bays.values()][0].spin.clone(false)
  for (const o of s.scene.children) o.visible = false
  s.scene.background = null; s.scene.fog = null; spin.position.set(0, 0, 0); spin.visible = true; s.scene.add(spin)
  const cam = s.camera.clone(), D = VIEW.dist * DIST, P = VIEW.pitch
  cam.position.set(Math.sin(A) * Math.cos(P) * D, VIEW.aim + Math.sin(P) * D, Math.cos(A) * Math.cos(P) * D)
  cam.lookAt(0, VIEW.aim, 0); cam.aspect = ${W / H}; cam.fov = 2 * Math.atan(${(WIDTH * H) / W / 2} / D) * 180 / Math.PI; cam.updateProjectionMatrix()
  s.renderer.setPixelRatio(1); s.renderer.setSize(${W * 2}, ${H * 2}, false)
  window.card = async (i) => {
    const { model } = await loadVehicle(list[i] && { model: list[i].modelUrl, shadow: list[i].shadowUrl }, 8)
    await s.deliver(model, [], () => false, true)
    spin.rotation.y = YAW; spin.add(model)
    const shots = [0x000000, 0xffffff].map((c) => { s.renderer.setClearColor(c, 1); s.renderer.render(s.scene, cam); return s.renderer.domElement.toDataURL('image/png') })
    spin.remove(model); dispose(model)
    return shots
  }
  return list.map((v) => v.id)
})()`)
const tiles = []
for (let i = 0; i < ids.length; i++) {
  // the same picture on black and on white gives the transparency of every pixel
  const [b, w] = await Promise.all((await run(`window.card(${i})`)).map((u) => sharp(Buffer.from(u.split(',')[1], 'base64')).removeAlpha().raw().toBuffer()))
  const out = Buffer.alloc((b.length / 3) * 4)
  for (let p = 0, q = 0; p < b.length; p += 3, q += 4) {
    const a = 255 - Math.max(0, Math.min(255, w[p + 1] - b[p + 1]))
    for (let k = 0; k < 3; k++) out[q + k] = a ? Math.min(255, (b[p + k] * 255) / a) : 0
    out[q + 3] = a
  }
  const input = await sharp(out, { raw: { width: W * 2, height: H * 2, channels: 4 } }).resize(W, H).png().toBuffer()
  tiles.push({ input, left: (i % COLS) * W, top: Math.floor(i / COLS) * H })
}
const rows = Math.ceil(ids.length / COLS)
await sharp({ create: { width: COLS * W, height: rows * H, channels: 4, background: '#0000' } }).composite(tiles).webp({ quality: 86, alphaQuality: 90 }).toFile(new URL('cards.webp', src).pathname.slice(1).replaceAll('%20', ' '))
writeFileSync(new URL('cards.json', src), JSON.stringify({ cols: COLS, rows, width: WIDTH, height: (WIDTH * H) / W, ids }, null, 1) + '\n')
console.log(`${ids.length} cards`)
await Promise.race([cmd('Browser.close'), sleep(1000)])
edge.kill()
process.exit(0)
