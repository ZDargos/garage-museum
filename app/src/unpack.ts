import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'

// Runs as a worker: fetches a vehicle and unpacks it completely, so the thread that draws only has to hand it on.

/** Rows of pixels, top to bottom, in portions small enough to send to the graphics chip within one frame. */
export type Picture = { width: number; height: number; rows: number; strips: (Uint8Array | ImageBitmap)[] }
export type Unpacked = { json: Record<string, any>; views: ArrayBuffer[]; pictures: Picture[]; shadow: Picture }

const PORTION = 2 ** 20 // bytes
const RAW: ImageBitmapOptions = { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }

async function get(url: string) {
  // straight from the saved vehicles: not every browser lets the service worker answer a worker
  const r = (await self.caches?.match(url, { ignoreVary: true }).catch(() => undefined)) ?? (await fetch(url))
  if (!r.ok) throw new Error(`${r.status} for ${url}`)
  return r
}

async function picture(blob: Blob, resizeWidth?: number): Promise<Picture> {
  const whole = await createImageBitmap(blob, { ...RAW, resizeWidth, resizeQuality: 'high' })
  const { width, height } = whole
  const rows = Math.max(1, Math.floor(PORTION / 4 / width))
  const starts = Array.from({ length: Math.ceil(height / rows) }, (_, i) => i * rows)
  const g = self.OffscreenCanvas && new OffscreenCanvas(width, height).getContext('2d', { willReadFrequently: true })
  if (g) {
    g.drawImage(whole, 0, 0)
    const { data } = g.getImageData(0, 0, width, height)
    let opaque = true
    for (let i = 3; opaque && i < data.length; i += 4) opaque = data[i] === 255
    if (opaque) {
      whole.close()
      return { width, height, rows, strips: starts.map((y) => new Uint8Array(data.buffer, y * width * 4, Math.min(rows, height - y) * width * 4)) }
    }
  }
  // a canvas would damage the colours of see-through pixels
  const strips = await Promise.all(starts.map((y) => createImageBitmap(whole, 0, y, width, Math.min(rows, height - y), RAW)))
  whole.close()
  return { width, height, rows, strips }
}

async function unpack(model: string, shadow: string, shadowSize?: number): Promise<Unpacked> {
  const [glb, shade] = await Promise.all([get(model).then((r) => r.arrayBuffer()), get(shadow).then((r) => r.blob())])
  const length = new DataView(glb).getUint32(12, true)
  const json = JSON.parse(new TextDecoder().decode(new Uint8Array(glb, 20, length)))
  const bin = 28 + length
  const pictures: Picture[] = []
  for (const { bufferView, mimeType } of json.images ?? []) {
    const { byteOffset = 0, byteLength } = json.bufferViews[bufferView]
    pictures.push(await picture(new Blob([new Uint8Array(glb, bin + byteOffset, byteLength)], { type: mimeType })))
  }
  const images = new Set((json.images ?? []).map((i: { bufferView: number }) => i.bufferView))
  await MeshoptDecoder.ready
  const views = json.bufferViews.map((view: any, i: number) => {
    if (images.has(i)) return new ArrayBuffer(0)
    const packed = view.extensions?.EXT_meshopt_compression
    const { byteOffset = 0, byteLength } = packed ?? view
    if (!packed) return glb.slice(bin + byteOffset, bin + byteOffset + byteLength)
    const out = new Uint8Array(packed.count * packed.byteStride)
    MeshoptDecoder.decodeGltfBuffer(out, packed.count, packed.byteStride, new Uint8Array(glb, bin + byteOffset, byteLength), packed.mode, packed.filter)
    delete view.extensions
    return out.buffer
  })
  for (const list of ['extensionsUsed', 'extensionsRequired']) json[list] = json[list]?.filter((e: string) => e !== 'EXT_meshopt_compression')
  return { json, views, pictures, shadow: await picture(shade, shadowSize) }
}

self.onmessage = async ({ data: { id, model, shadow, shadowSize } }) => {
  try {
    const done = await unpack(model, shadow, shadowSize)
    const strips = [...done.pictures, done.shadow].flatMap((p) => p.strips)
    const move = new Set([...done.views, ...strips.map((s) => (s instanceof Uint8Array ? s.buffer : s))])
    postMessage({ id, done }, { transfer: [...move] as Transferable[] })
  } catch (e) {
    postMessage({ id, error: String(e) })
  }
}
