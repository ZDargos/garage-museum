// Packs the race track for the web: node scripts/track.mjs [shape] [light] [tiles] [trees] [sky]     (everything without a name)
// Reads what blender/track.py and blender/trees.py wrote to blender/out and the originals in assets/original/track; writes public/track.
import fs from 'node:fs'
import sharp from 'sharp'
import { NodeIO } from '@gltf-transform/core'
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions'
import { dedup, prune, quantize, reorder, weld } from '@gltf-transform/functions'
import { MeshoptEncoder } from 'meshoptimizer'
import { DataUtils } from 'three'
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js'

const OUT = 'public/track/', TMP = '../blender/out/', SRC = '../assets/original/track/'
const names = process.argv.slice(2)
const size = (f) => console.log(f.padEnd(16), Math.round(fs.statSync(OUT + f).size / 1024), 'KB')
fs.mkdirSync(OUT, { recursive: true })

const jobs = {
  async shape() {
    await MeshoptEncoder.ready
    const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder })
    const doc = await io.read(TMP + 'track.glb')
    await doc.transform(weld(), dedup(), quantize({ quantizePosition: 16, quantizeTexcoord: 12, quantizeColor: 8, pattern: /^(POSITION|TEXCOORD|COLOR)/ }), reorder({ encoder: MeshoptEncoder }), prune())
    doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER })
    await io.write(OUT + 'track.glb', doc)
    size('track.glb')
    let n = 0
    for (const m of doc.getRoot().listMeshes()) for (const p of m.listPrimitives()) n += p.getIndices().getCount() / 3
    console.log('triangles', n)
  },
  async light() {
    await sharp(TMP + 'track_light.png').resize(2080, 1280).webp({ quality: 90 }).toFile(OUT + 'light.webp')
    await sharp(TMP + 'track_ground.png').webp({ quality: 88, smartSubsample: true }).toFile(OUT + 'ground.webp')
    size('light.webp')
    size('ground.webp')
  },
  async tiles() {
    const put = async (from, to, px, q = 82) => {
      await sharp(SRC + from).resize(px, px).webp({ quality: q }).toFile(OUT + to)
      size(to)
    }
    await put('asphalt_track/asphalt_track_diff_2k.jpg', 'asphalt.webp', 1024)
    await put('asphalt_track/asphalt_track_nor_gl_2k.jpg', 'bumps.webp', 512, 88)
    await put('Grass004/Grass004_2K-JPG_Color.jpg', 'grass.webp', 1024)
    await put('sandy_gravel/sandy_gravel_diff_2k.jpg', 'gravel.webp', 512)
  },
  async trees() {
    const list = [['fir_tree_01', 0], ['fir_tree_01', 1], ['fir_tree_01', 2], ['jacaranda_tree', 0], ['tree_small_02', 0]]
    const [W, H] = [512, 640]
    for (const kind of ['colour', 'normal']) {
      const cells = []
      for (const [i, [name, n]] of list.entries()) {
        const { data } = await sharp(`${TMP}trees/${name}_${n}_${kind}.png`).ensureAlpha().raw().toBuffer({ resolveWithObject: true })
        // leaves would get dark rims where they are blended with the empty picture round them: spread their colour outwards first
        let blur = Buffer.from(data)
        for (let p = 0; p < blur.length; p += 4) for (let c = 0; c < 3; c++) blur[p + c] = (data[p + c] * data[p + 3]) / 255
        blur = await sharp(blur, { raw: { width: W, height: H, channels: 4 }, }).removeAlpha().blur(14).raw().toBuffer()
        const cover = Buffer.alloc(W * H)
        for (let p = 0; p < cover.length; p++) cover[p] = data[p * 4 + 3]
        const soft = await sharp(cover, { raw: { width: W, height: H, channels: 1 } }).blur(14).toColourspace('b-w').raw().toBuffer()
        for (let p = 0; p < cover.length; p++) {
          const a = data[p * 4 + 3] / 255
          for (let c = 0; c < 3; c++) {
            const around = soft[p] > 3 ? Math.min(255, (blur[p * 3 + c] * 255) / soft[p]) : kind === 'normal' ? 128 : [70, 84, 44][c]
            data[p * 4 + c] = data[p * 4 + c] * a + around * (1 - a)
          }
          if (kind === 'normal') data[p * 4 + 3] = 255
        }
        cells.push({ input: data, raw: { width: W, height: H, channels: 4 }, left: i * W, top: 0 })
      }
      const file = kind === 'colour' ? 'trees.webp' : 'leaves.webp'
      const whole = await sharp({ create: { width: W * list.length, height: H, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } } }).composite(cells).png().toBuffer()
      const pic = kind === 'colour' ? sharp(whole) : sharp(whole).removeAlpha().resize((W * list.length) / 2, H / 2)
      await pic.webp({ quality: 84, alphaQuality: 90, exact: true }).toFile(OUT + file)
      size(file)
    }
  },
  async sky() {
    const MAX = 8 // must match src/track.ts
    const b = fs.readFileSync(SRC + 'sky/table_mountain_2_puresky_4k.hdr')
    const { width, height, data } = new HDRLoader().parse(b.buffer.slice(b.byteOffset, b.byteOffset + b.length))
    const at = (x, y, c) => DataUtils.fromHalfFloat(data[(y * width + x) * 4 + c])
    let best = 0, column = 0, row = 0
    for (let y = 0; y < height / 2; y++) for (let x = 0; x < width; x++) if (at(x, y, 0) + at(x, y, 1) + at(x, y, 2) > best) (best = at(x, y, 0) + at(x, y, 1) + at(x, y, 2)), (column = x), (row = y)
    // turned so that its sun stands where track.json says
    const [sx, , sz] = JSON.parse(fs.readFileSync(OUT + 'track.json')).sun
    const shift = column - Math.round((Math.atan2(sz, sx) / (2 * Math.PI) + 0.5) * width)
    const rows = height / 2 // from straight up to the horizon
    const px = Buffer.alloc(width * rows * 3)
    for (let y = 0; y < rows; y++) for (let x = 0; x < width; x++) for (let c = 0; c < 3; c++) px[(y * width + x) * 3 + c] = 255 * Math.sqrt(Math.min(1, at((x + shift + width) % width, y, c) / MAX))
    await sharp(px, { raw: { width, height: rows, channels: 3 } }).webp({ quality: 92, smartSubsample: true }).toFile(OUT + 'sky.webp')
    console.log('sun stood', (90 - (row / height) * 180).toFixed(1), 'degrees high, brightness', best.toFixed(0))
    size('sky.webp')
  },
}
for (const n of names.length ? names : Object.keys(jobs)) await jobs[n]()
