import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { Machine } from './driver'
import type { Play } from './records'
import type { Setup, Spots, Stage, Trip } from './trip'
import type { Picture, Unpacked } from './unpack'

export type Quality = 'high' | 'saver'
export type VehicleAssets = { model: string; shadow: string; shadowSize?: number; yaw?: number; dist?: number; aim?: number }

const base = import.meta.env.BASE_URL + 'showroom/'
export const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
const bitmaps = new THREE.ImageBitmapLoader()

// Vehicles are unpacked in a worker (unpack.ts), so that loading one never holds up the picture.
const worker = new Worker(new URL('./unpack.ts', import.meta.url), { type: 'module' })
const waiting = new Map<number, { resolve: (u: Unpacked) => void; reject: (e: Error) => void }>()
let calls = 0
worker.onmessage = ({ data: { id, done, error } }) => {
  if (done) waiting.get(id)!.resolve(done)
  else waiting.get(id)!.reject(new Error(error))
  waiting.delete(id)
}
worker.onerror = (e) => {
  for (const w of waiting.values()) w.reject(new Error(e.message))
  waiting.clear()
}
function unpack(v: VehicleAssets) {
  const full = (url: string) => new URL(url, location.href).href
  return new Promise<Unpacked>((resolve, reject) => {
    waiting.set(++calls, { resolve, reject })
    worker.postMessage({ id: calls, model: full(v.model), shadow: full(v.shadow), shadowSize: v.shadowSize })
  })
}

/** Builds a vehicle from what the worker unpacked. */
const assembler = new GLTFLoader().register((parser) => {
  const { views, pictures } = (parser.json as { unpacked: Unpacked }).unpacked
  const made: THREE.Texture[] = []
  Object.assign(parser, {
    loadBufferView: async (i: number) => views[i],
    loadImageSource: async (i: number) => (made[i] = made[i]?.clone() ?? empty(pictures[i])),
  })
  return { name: 'unpacked' }
})

/** A texture without its pixels; Showroom.deliver sends those in portions. */
function empty(p: Picture) {
  const t: THREE.Texture = new THREE.DataTexture(null, p.width, p.height)
  t.source.data = p
  t.source.dataReady = false
  t.needsUpdate = true
  return t
}

const BUDGET = 4 // megabytes for the graphics chip, or work that takes as long, per sixtieth of a second
let line = Promise.resolve()
let left = 0
let refilled = 0
/** Waits until a frame has room for this much work, whatever else is loading. */
const pay = (cost: number) =>
  (line = line.then(async () => {
    if (left <= 0) {
      const now = await new Promise(requestAnimationFrame)
      left = BUDGET * Math.min(1, (now - refilled) / 16)
      refilled = now
    }
    left -= cost
  }))

export const PROFILE = {
  high: { ratio: 2, mirror: 0.5, aniso: 8 },
  saver: { ratio: 1.25, mirror: 0.25, aniso: 2 },
}
export const VIEW = { yaw: 0.92, pitch: 0.12, dist: 9.2, aim: 0.88 }
const LIMIT = { pitch: [0.03, 0.42], dist: [0.46, 1.065] } // dist: times the starting distance
export const SHADOW_SIZE = 8 // metres covered by a vehicle's baked floor shadow; must match blender/vehicle.py

/** Unpacks a picture off the main thread; an ordinary image would be unpacked while it is sent to the graphics chip, and stall that frame. */
async function picture(url: string) {
  const t = new THREE.Texture(await bitmaps.loadAsync(url))
  t.flipY = false
  t.needsUpdate = true
  return t
}

export async function bakedMap(url: string) {
  const t = await picture(url)
  t.colorSpace = THREE.SRGBColorSpace
  return t
}

/** Reads the ambient occlusion that vehicle.py bakes into vertex colours, for diffuse and reflections alike. */
function useVertexAO(m: THREE.Material) {
  m.onBeforeCompile = (s) => {
    s.fragmentShader = s.fragmentShader
      .replace('#include <color_fragment>', '')
      .replace(
        '#include <aomap_fragment>',
        `#ifdef USE_COLOR
          float vao = vColor.r;
          reflectedLight.indirectDiffuse *= vao;
          reflectedLight.indirectSpecular *= smoothstep(0.0, 0.75, vao);
          #ifdef USE_CLEARCOAT
            clearcoatSpecularIndirect *= smoothstep(0.0, 0.75, vao);
          #endif
        #endif`,
      )
  }
  m.customProgramCacheKey = () => 'vertex-ao'
}

/** Plain alpha blending fades reflections along with the tint; real glass keeps them at full strength. */
function useGlassBlend(m: THREE.Material) {
  m.onBeforeCompile = (s) => {
    s.fragmentShader = s.fragmentShader.replace(
      '#include <opaque_fragment>',
      `vec3 shine = max(outgoingLight - totalDiffuse, 0.0);
      float tint = diffuseColor.a;
      diffuseColor.a = tint + (1.0 - tint) * clamp(max(shine.r, max(shine.g, shine.b)), 0.0, 1.0);
      outgoingLight = (totalDiffuse * tint + shine) / max(diffuseColor.a, 0.001);
      #include <opaque_fragment>`,
    )
  }
  m.customProgramCacheKey = () => 'glass-blend'
}

/** Millimetres of error in the index lists that scripts/slim.mjs stores: seen from above the floor, then from below it. */
const LEVELS = { above: [0, 1], below: [3] }
const FINEST = 0.4 // pixels a surface may be off

/** Before each pass, picks the coarsest list whose error stays below what a pixel can show. */
function useLevels(mesh: THREE.Mesh) {
  const { geometry } = mesh
  const levels: number[] | undefined = geometry.userData.levels
  if (!levels) return
  const { center, radius } = geometry.boundingSphere!
  const { below } = LEVELS
  const above = LEVELS.above.slice(0, levels.length - below.length) // the light version has only one
  const middle = new THREE.Vector3()
  mesh.onBeforeRender = (_renderer, _scene, camera) => {
    middle.copy(center).applyMatrix4(mesh.matrixWorld)
    const near = Math.max(0.5, middle.distanceTo(camera.position) - radius * mesh.matrixWorld.getMaxScaleOnAxis())
    const allowed = near * (camera.userData.pixel ?? 0) * FINEST
    const under = camera.position.y < 0
    const errors = under ? below : above
    const pick = Math.max(0, errors.findLastIndex((e) => e <= allowed)) + (under ? above.length : 0)
    let start = 0
    for (let i = 0; i < pick; i++) start += levels[i]
    geometry.setDrawRange(start, levels[pick])
  }
}

/** A door, lid or pair of pop-up headlamps of a loaded vehicle; at runs from 0, closed, to 1. blender/moving.py makes them. */
type Part = { swing: string; hinge: number[]; axis: 'x' | 'y'; turn: number; pieces: { o: THREE.Object3D; closed: THREE.Matrix4 }[]; panes: THREE.Mesh[]; open: boolean; at: number }
const SWING = 0.7 // seconds
const AXES = { x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 1, 0) }

function swing({ hinge: [x, y, z], axis, turn, pieces, panes, at }: Part) {
  const m = new THREE.Matrix4().makeRotationAxis(AXES[axis], turn * THREE.MathUtils.smoothstep(at, 0, 1))
  m.premultiply(new THREE.Matrix4().makeTranslation(x, y, z)).multiply(new THREE.Matrix4().makeTranslation(-x, -y, -z))
  for (const { o, closed } of pieces) o.matrix.multiplyMatrices(m, closed)
  for (const p of panes) p.visible = at > 0
}

/** Loads a vehicle and its floor shadow, with the app's own shading applied. */
export async function loadVehicle(v: VehicleAssets, aniso: number) {
  const unpacked = await unpack(v)
  const model = await assembler.parseAsync({ ...unpacked.json, unpacked } as never, '')
  const shadow = empty(unpacked.shadow)
  shadow.magFilter = shadow.minFilter = THREE.LinearFilter
  const parts: Part[] = (model.scene.userData.parts = [])
  model.scene.traverse((o) => {
    o.updateMatrix()
    o.matrixAutoUpdate = false // nothing moves inside a vehicle but its parts, see swing
    if (o.userData.swing) {
      let part = parts.find((p) => p.swing === o.userData.swing)
      if (!part) parts.push((part = { ...(o.userData as Part), pieces: [], panes: [], open: false, at: 0 }))
      part.pieces.push({ o, closed: o.matrix.clone() })
    }
    const mesh = o as THREE.Mesh
    if (!mesh.isMesh) return
    useLevels(mesh)
    const m = mesh.material as THREE.MeshPhysicalMaterial
    if (m.map) m.map.anisotropy = aniso
    if (m.transparent) {
      useGlassBlend(m)
      m.side = THREE.FrontSide
      m.depthWrite = false
      mesh.renderOrder = 2
    } else if (mesh.geometry.hasAttribute('color')) useVertexAO(m)
  })
  // windows of what opens can be seen from inside as well, though only then
  const inner = new Map<THREE.Material, THREE.Material>()
  for (const part of parts)
    for (const { o } of part.pieces) {
      const mesh = o as THREE.Mesh
      const m = mesh.material as THREE.Material | undefined
      if (!m?.transparent) continue
      if (!inner.has(m)) {
        const back = m.clone()
        useGlassBlend(back)
        back.side = THREE.BackSide
        inner.set(m, back)
      }
      const pane = new THREE.Mesh(mesh.geometry, inner.get(m))
      pane.visible = pane.matrixAutoUpdate = false
      pane.renderOrder = 2
      o.add(pane)
      part.panes.push(pane)
    }
  return { model: model.scene, shadow }
}

/** GLSL for a polished floor: the mirrored view, blurred through mip levels. */
export const MIRROR = `
  uniform sampler2D tMirror;
  uniform vec2 screen;
  vec3 mirrored(float spread, float level) {
    vec2 uv = vec2(gl_FragCoord.x, screen.y - gl_FragCoord.y) / screen;
    vec3 sum = vec3(0.0);
    for (int i = -2; i <= 2; i++) {
      float o = float(i);
      sum += textureLod(tMirror, uv + vec2(o * 0.24, o) * spread / screen, level).rgb * (0.30 - 0.05 * abs(o));
    }
    return sum / 1.2;
  }`

const PLAIN = new THREE.MeshBasicMaterial()
const SPOT = new THREE.WebGLRenderTarget(9, 9)
const FINGER = 22 // pixels a tap may cover

/** What a pass draws. Everything is on EVERY; the rest matters only while the camera stands still. */
const LAYER = { mirrorRest: 0, mirrorMoving: 1, floor: 2, rest: 3, moving: 4 }
const EVERY = [LAYER.mirrorRest, LAYER.mirrorMoving]

export class Showroom {
  private around?: { texture: THREE.Texture; dispose(): void } // what the surroundings reflect
  protected renderer: THREE.WebGLRenderer
  protected scene = new THREE.Scene()
  protected camera = new THREE.PerspectiveCamera(28, 2, 0.1, 40)
  private mirrorCam = new THREE.PerspectiveCamera()
  protected mirror = new THREE.WebGLRenderTarget(4, 4, {
    type: THREE.HalfFloatType,
    generateMipmaps: true,
    minFilter: THREE.LinearMipmapLinearFilter,
  })
  private rest = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType }) // the part of the mirrored view that stands still
  private backdrop = new THREE.Mesh(
    new THREE.PlaneGeometry(2, 2),
    new THREE.ShaderMaterial({
      uniforms: { tRest: { value: new THREE.FramebufferTexture(4, 4) } },
      vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: 'uniform sampler2D tRest; void main() { gl_FragColor = texelFetch(tRest, ivec2(gl_FragCoord.xy), 0); }',
      transparent: true, premultipliedAlpha: true, depthTest: false, depthWrite: false,
    }),
  ) // the same for the picture itself
  private restReady = false
  private backdropReady = false
  protected row = false // several vehicles in view, so that reusing what stands still pays off
  protected mirrorKey = '' // what the last mirrored view showed; empty it when anything but a turning vehicle changes
  protected floor?: THREE.Object3D
  private floorEnd = 0
  private cover = { top: 0, bottom: 0 }
  private car = new THREE.Group()
  protected floorUniforms = {
    tMirror: { value: this.mirror.texture },
    tShadow: { value: null as THREE.Texture | null },
    screen: { value: new THREE.Vector2(1, 1) },
    carYaw: { value: 0 },
    carAt: { value: new THREE.Vector2() },
    presence: { value: 0 },
  }
  protected now = { ...VIEW, dist: VIEW.dist + 1.6, inset: 0, lift: 0 }
  protected goal = { ...VIEW, inset: 0, lift: 0 }
  protected home = VIEW
  protected target = new THREE.Vector3()
  protected steepest = LIMIT.pitch[1]
  private spin = 0
  private idle = true
  private size = { w: 1, h: 1 }
  protected quality: Quality = 'high'
  private raf = 0
  private last = 0
  protected loadId = 0
  autoRotate = false
  protected still = matchMedia('(prefers-reduced-motion: reduce)').matches
  private swinging = new Set<Part>()

  constructor(canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.15
    this.scene.background = new THREE.Color(0x050505)
    this.scene.add(this.car)
    for (const l of EVERY) this.camera.layers.enable(l)
    for (const l of EVERY) this.mirrorCam.layers.enable(l)
    this.backdrop.layers.set(LAYER.floor)
    this.backdrop.renderOrder = 9
    this.backdrop.frustumCulled = false
    this.scene.add(this.backdrop)
    // iOS drops the GL context when the app is backgrounded for long. Three sends again what it still has;
    // the reflections in the paint were drawn, and the vehicles are not kept.
    canvas.addEventListener('webglcontextrestored', () => {
      if (this.gone) return
      if (this.trip) this.tell?.('failed')
      if (this.sky) this.reflect(this.sky)
      this.mirrorKey = ''
      this.reload()
      this.wake()
    })
  }

  private sky?: THREE.DataTexture
  private shown?: VehicleAssets
  /** Brings the vehicles back after the graphics chip has lost them. */
  protected reload() {
    if (!this.shown) return
    this.clearCar()
    this.floorUniforms.presence.value = 0
    void this.show(this.shown, 0).catch(() => {})
  }

  protected gone = false // disposed while still loading: must not touch the canvas again, its successor may be using it

  async loadRoom() {
    const [room, hdr, ...maps] = await Promise.all([
      gltf.loadAsync(base + 'room.glb'),
      new HDRLoader().loadAsync(base + 'env.hdr'),
      ...['wall', 'floor', 'struct', 'shell'].map((n) => bakedMap(`${base}${n}.webp`)),
    ])
    if (this.gone) return
    this.reflect(hdr)

    const [wall, floor, struct, shell] = maps
    const byName: Record<string, THREE.Material> = {
      wall: new THREE.MeshBasicMaterial({ map: wall }),
      floor: this.floorMaterial(floor),
      struct: new THREE.MeshBasicMaterial({ map: struct }),
      shell: new THREE.MeshBasicMaterial({ map: shell }),
      lights: new THREE.MeshBasicMaterial({ color: new THREE.Color(4, 3.95, 3.85) }),
    }
    for (const o of [...room.scene.children] as THREE.Mesh[]) {
      o.material = byName[o.name]
      if (o.name === 'floor') this.floor = o
      this.scene.add(o)
    }
    this.setQuality(this.quality)
  }

  protected reflect(hdr: THREE.DataTexture) {
    this.sky = hdr
    const pmrem = new THREE.PMREMGenerator(this.renderer)
    hdr.mapping = THREE.EquirectangularReflectionMapping
    this.around = pmrem.fromEquirectangular(hdr)
    this.scene.environment = this.around.texture
    hdr.dispose()
    pmrem.dispose()
  }

  private floorMaterial(map: THREE.Texture) {
    const m = new THREE.MeshBasicMaterial({ map })
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, this.floorUniforms)
      s.vertexShader = s.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vWorld;')
        .replace('#include <project_vertex>', '#include <project_vertex>\nvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;')
      s.fragmentShader = s.fragmentShader
        .replace(
          '#include <common>',
          `#include <common>
          varying vec3 vWorld;
          uniform sampler2D tShadow;
          uniform float carYaw, presence;
          uniform vec2 carAt;
          ${MIRROR}`,
        )
        .replace(
          '#include <map_fragment>',
          `#include <map_fragment>
          // the vehicle's baked shadow turns with it
          float cs = cos(carYaw), sn = sin(carYaw);
          vec2 at = vWorld.xz - carAt;
          vec2 p = vec2(cs * at.x - sn * at.y, sn * at.x + cs * at.y);
          vec2 suv = p / ${SHADOW_SIZE.toFixed(1)} + 0.5;
          float inside = step(0.0, min(min(suv.x, suv.y), min(1.0 - suv.x, 1.0 - suv.y)));
          float shade = mix(1.0, texture2D(tShadow, suv).r, inside * presence);
          // polished concrete: the reflection is broken up by the surface itself
          float grain = clamp(diffuseColor.g * 5.0, 0.0, 1.0);
          vec3 refl = mirrored(5.0, 1.6);
          vec3 v = normalize(cameraPosition - vWorld);
          float fres = 0.10 + 0.55 * pow(1.0 - v.y, 4.0);
          diffuseColor.rgb = diffuseColor.rgb * pow(shade, 1.5) * 0.55 + min(refl, vec3(3.0)) * fres * mix(1.0, 0.72, grain);`,
        )
    }
    return m
  }

  /** Loads one vehicle and frees the previous one, so only the selected model is ever in memory. */
  async show(v: VehicleAssets, _index: number) {
    const id = ++this.loadId
    this.shown = v
    const { model, shadow } = await loadVehicle(v, PROFILE[this.quality].aniso)
    const stale = () => id !== this.loadId
    await this.deliver(model, [shadow], stale, true)
    if (stale()) {
      shadow.dispose()
      return dispose(model)
    }
    this.clearCar()
    this.floorUniforms.tShadow.value = shadow
    this.floorUniforms.presence.value = 1
    this.car.add(model)
    this.mirrorKey = ''
    const { yaw = VIEW.yaw, dist = VIEW.dist, aim = VIEW.aim } = v
    this.home = { ...VIEW, yaw, dist, aim }
    Object.assign(this.now, { yaw: yaw - 0.7, dist: dist * 1.13, aim })
    Object.assign(this.goal, this.home)
    await Promise.all([this.prepare(this.scene, null), this.prepare(this.scene, this.mirror)])
    this.wake()
  }

  /** Builds the shaders in the background; the mirrored view needs its own, and would otherwise stall the first frame. */
  private async prepare(root: THREE.Object3D, target: THREE.WebGLRenderTarget | null) {
    this.renderer.setRenderTarget(target)
    const built = this.renderer.compileAsync(root, this.camera, this.scene)
    this.renderer.setRenderTarget(null)
    await built
  }

  /** Hands a vehicle to the graphics chip in small portions, a few per frame, so that no frame runs late. */
  protected async deliver(model: THREE.Object3D, more: THREE.Texture[], stale: () => boolean, hidden = false) {
    const { renderer } = this
    const jobs: [number, () => void][] = [] // cost in the units of BUDGET, and the work
    const built: Promise<void>[] = [] // shaders, made in the background
    const textures = new Set(more)
    const plain = new THREE.Scene()
    model.traverse((o) => {
      const { isMesh, geometry, material } = o as THREE.Mesh
      if (!isMesh) return
      for (const value of Object.values(material)) if (value instanceof THREE.Texture) textures.add(value)
      for (const target of [null, this.mirror]) jobs.push([0.5, () => built.push(this.prepare(o, target))])
      // drawing a single triangle of it sends the whole shape
      const shape = [geometry.index!, ...Object.values(geometry.attributes)]
      const bytes = shape.reduce((n, a) => n + a.array.byteLength, 0)
      jobs.push([0.2 + bytes / 2 ** 20, () => {
        const part = new THREE.Mesh(geometry, PLAIN)
        part.frustumCulled = false
        plain.clear().add(part)
        geometry.setDrawRange(0, 3)
        renderer.setRenderTarget(SPOT)
        renderer.render(plain, this.camera)
        renderer.setRenderTarget(null)
        geometry.setDrawRange(0, Infinity)
        // the chip has it now, and reload() fetches it again should the chip lose it
        for (const a of shape) (a instanceof THREE.InterleavedBufferAttribute ? a.data : a).array = null!
      }])
    })
    for (const t of textures) {
      const { width, height, rows, strips } = t.source.data as Picture
      const { generateMipmaps } = t
      jobs.push([0.2, () => renderer.initTexture(t)])
      strips.forEach((s, i) =>
        jobs.push([(width * rows * 4) / 2 ** 20, () => {
          const strip = s instanceof Uint8Array ? new THREE.DataTexture(s, width, Math.min(rows, height - i * rows)) : new THREE.Texture(s)
          t.generateMipmaps = generateMipmaps && i === strips.length - 1
          renderer.copyTextureToTexture(strip, t, null, new THREE.Vector2(0, i * rows))
        }]),
      )
      jobs.push([0, () => (t.source.data = { width, height })]) // the chip has them now
    }
    for (const [cost, job] of jobs) {
      await pay(hidden ? cost / 8 : cost)
      if (stale()) return
      job()
    }
    await Promise.all(built)
  }

  private clearCar() {
    dispose(this.car)
    this.car.clear()
    this.floorUniforms.tShadow.value?.dispose()
  }

  rotate(dx: number, dy: number) {
    this.goal.yaw += dx * 0.0075
    this.goal.pitch = THREE.MathUtils.clamp(this.goal.pitch + dy * 0.0028, LIMIT.pitch[0], this.steepest)
    this.spin = dx * 0.0075
    this.wake()
  }
  release() {
    this.goal.yaw += THREE.MathUtils.clamp(this.spin, -0.1, 0.1) * 6
    this.spin = 0
    this.wake()
  }
  zoom(factor: number) {
    this.goal.dist = THREE.MathUtils.clamp(this.goal.dist * factor, LIMIT.dist[0] * this.home.dist, LIMIT.dist[1] * this.home.dist)
    this.wake()
  }
  reset() {
    const turns = Math.round((this.goal.yaw - this.home.yaw) / (2 * Math.PI))
    Object.assign(this.goal, this.home, { yaw: this.home.yaw + turns * 2 * Math.PI })
    this.wake()
  }

  protected get selected(): THREE.Object3D | undefined {
    return this.car.children[0]
  }

  private get parts(): Part[] {
    return this.selected?.userData.parts ?? []
  }

  private move(part: Part, open: boolean) {
    part.open = open
    this.swinging.add(part)
    this.wake()
  }

  /** Opens everything on the selected vehicle, or closes it when something is open. */
  toggleAll() {
    const open = !this.parts.some((p) => p.open)
    for (const p of this.parts) this.move(p, open)
  }

  /** Closes everything on the selected vehicle. */
  close() {
    for (const p of this.parts) if (p.open) this.move(p, false)
  }

  /** The drive to the race track, while there is one. */
  trip?: Trip
  private tell?: (stage: Stage) => void

  /** Closes the selected vehicle, starts it and drives it off to the race track or a stunt game; tell hears how far it has got. */
  async drive(id: string, spots: Spots, machine: Machine, play: Play, setup: Setup, tell: (stage: Stage) => void) {
    const { Trip } = await import('./trip')
    for (let i = 0; i < 100 && !this.selected && !this.gone; i++) await new Promise((r) => setTimeout(r, 100)) // still arriving
    const { selected, parts, goal, home } = this
    if (this.trip || this.gone || !selected) return tell('failed')
    const lamps = parts.find((p) => p.swing === 'lamps')
    for (const p of parts) if (p.open !== (p === lamps)) this.move(p, p === lamps) // pop-up headlamps rise with the lights
    const yaw = this.row ? home.yaw : 0.75
    Object.assign(goal, home, { yaw: yaw + Math.round((this.now.yaw - yaw) / (2 * Math.PI)) * 2 * Math.PI })
    this.tell = tell
    this.trip = new Trip(this, selected, id, spots, machine, play, setup, tell)
    this.wake()
  }

  /** Back in the garage, where it stood. */
  comeBack() {
    this.trip?.end()
    this.trip = undefined
    this.close()
    this.reset()
    this.wake()
  }

  /** For the drive: what it draws with. */
  get stage() {
    const { renderer, scene, camera, mirror, quality, size } = this
    return { renderer, scene, camera, mirror, quality, size }
  }
  /** Tells that a vehicle has gained or lost pieces. */
  changed() {
    this.mirrorKey = ''
  }
  /** Frees the memory of whatever is not driving, or brings it back. */
  alone(_yes: boolean) {}

  /** A tap at a point of the canvas, in fractions from its top left; true when it hit something that reacts. */
  tap(x: number, y: number) {
    const { parts, selected } = this
    if (!parts.length) return false
    const at = new THREE.Vector2(x * 2 - 1, 1 - y * 2)
    const hit = this.pick(at, selected!, parts)
    if (!hit) return false
    let part = parts[hit - 1]
    const lamps = parts.find((p) => p.swing === 'lamps')
    if (!part && lamps) {
      // the lids are small, so the whole front of the car counts
      const [, up, ahead] = lamps.hinge
      const ray = new THREE.Raycaster()
      ray.setFromCamera(at, this.camera)
      ray.ray.applyMatrix4(selected!.matrixWorld.clone().invert())
      const front = new THREE.Box3(new THREE.Vector3(-1, 0, -2.1), new THREE.Vector3(1, up + 0.15, ahead + 0.6))
      if ((ray.ray.intersectBox(front, new THREE.Vector3())?.z ?? -9) > ahead - 0.6) part = lamps
    }
    if (part) this.move(part, !part.open)
    return !!part
  }

  /** What is seen at a point, or else the part nearest to it under the finger: its number from 1, 255 for the rest of the vehicle, or 0.
   *  The shapes are only on the graphics chip, so it draws that spot. */
  private pick(at: THREE.Vector2, model: THREE.Object3D, parts: Part[]) {
    const { renderer, size } = this
    const [w, h] = [size.w / FINGER, size.h / FINGER]
    const camera = this.camera.clone()
    camera.layers.enableAll()
    camera.projectionMatrix.premultiply(new THREE.Matrix4().set(w, 0, 0, -at.x * w, 0, h, 0, -at.y * h, 0, 0, 1, 0, 0, 0, 0, 1))
    const looks = new Map<THREE.Mesh, THREE.Material | THREE.Material[]>()
    const colour = (o: THREE.Object3D, n: number) => {
      const m = PLAIN.clone()
      m.color.setRGB(n / 255, 0, 0)
      o.traverse((c) => {
        const mesh = c as THREE.Mesh
        if (!mesh.isMesh) return
        if (!looks.has(mesh)) looks.set(mesh, mesh.material)
        mesh.material = m
      })
    }
    colour(model, 255)
    parts.forEach((p, i) => p.pieces.forEach(({ o }) => colour(o, i + 1)))
    renderer.setRenderTarget(SPOT)
    renderer.render(model, camera)
    const { width } = SPOT
    const pixels = new Uint8Array(4 * width * width)
    renderer.readRenderTargetPixels(SPOT, 0, 0, width, width, pixels)
    renderer.setRenderTarget(null)
    for (const [mesh, look] of looks) mesh.material = look
    const middle = (width - 1) / 2
    const seen = Array.from({ length: width * width }, (_, i) => ({ n: pixels[i * 4], far: Math.hypot((i % width) - middle, Math.floor(i / width) - middle) })).sort((a, b) => a.far - b.far)
    return seen.find(({ n }) => n && n < 255)?.n ?? seen[0].n
  }

  /** Shifts the vehicle out from behind the panels: fractions of the canvas covered on the right and bottom. */
  setInset(right: number, vertical: number) {
    this.goal.inset = right / 2
    this.goal.lift = vertical / 2
    this.wake()
  }

  /** Pixels at the top and bottom that lie behind solid bars and need no drawing. */
  setCover(top: number, bottom: number) {
    this.cover = { top, bottom }
    this.mirrorKey = ''
    this.wake()
  }

  setQuality(q: Quality) {
    this.quality = q
    this.resize(this.size.w, this.size.h)
  }

  resize(w: number, h: number) {
    this.size = { w, h }
    const p = PROFILE[this.quality]
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, p.ratio))
    this.renderer.setSize(w, h, false)
    const buf = this.renderer.getDrawingBufferSize(new THREE.Vector2())
    this.floorUniforms.screen.value.copy(buf)
    for (const t of [this.mirror, this.rest]) {
      t.setSize(Math.max(4, Math.round(buf.x * p.mirror)), Math.max(4, Math.round(buf.y * p.mirror)))
      t.scissorTest = true
    }
    const { tRest } = this.backdrop.material.uniforms
    tRest.value.dispose()
    tRest.value = new THREE.FramebufferTexture(buf.x, buf.y)
    this.mirrorKey = ''
    if (this.floor) this.floorEnd = new THREE.Box3().setFromObject(this.floor).min.z
    this.camera.aspect = w / h
    // on squarer screens widen the view so the whole vehicle still fits
    this.camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(14)) * Math.max(1, 2.1 / (w / h))))
    this.wake()
  }

  /** Draws only while something moves, so a resting showroom costs no battery. */
  wake() {
    if (!this.idle) return
    this.idle = false
    this.last = 0
    this.raf = requestAnimationFrame(this.frame)
  }

  private frame = (t: number) => {
    const dt = this.last ? Math.min((t - this.last) / 1000, 0.05) : 1 / 60
    this.last = t
    if (this.trip?.onTrack) {
      this.trip.frame(dt)
      this.raf = requestAnimationFrame(this.frame)
      return
    }
    const moving = this.advance(dt)
    if (!this.trip?.onTrack) this.draw() // it may just have got there
    if (moving) this.raf = requestAnimationFrame(this.frame)
    else this.idle = true
  }

  /** Moves everything on by one frame; true while there is more to come. */
  protected advance(dt: number) {
    if (this.autoRotate) this.goal.yaw += dt * 0.22
    const k = 1 - Math.exp(-dt * 6)
    let moving = this.autoRotate
    for (const key of Object.keys(this.now) as (keyof typeof this.now)[]) {
      const d = this.goal[key] - this.now[key]
      if (Math.abs(d) > 0.0004) {
        moving = true
        this.now[key] += d * k
      } else this.now[key] = this.goal[key]
    }
    for (const part of this.swinging) {
      const { open, at } = part
      part.at = this.still ? Number(open) : THREE.MathUtils.clamp(at + (open ? dt : -dt) / SWING, 0, 1)
      swing(part)
      if (part.at === Number(open)) this.swinging.delete(part)
      moving = true
    }
    if (this.trip) moving = this.trip.leave(dt, this.still)
    return moving
  }

  /** Puts the vehicle and the camera in place. */
  protected pose() {
    const { yaw, pitch, dist, aim } = this.now
    this.car.rotation.y = yaw
    this.floorUniforms.carYaw.value = yaw
    this.floorUniforms.carAt.value.set(this.car.position.x, this.car.position.z)
    this.target.set(0, aim, 0)
    this.camera.position.set(0, aim + Math.sin(pitch) * dist, Math.cos(pitch) * dist)
  }

  /** What may turn while the camera stands still. */
  protected get turning(): THREE.Object3D[] {
    return [this.car]
  }

  /** The highest row of the picture, counted from the bottom, in which the floor can show. */
  private floorTop(height: number) {
    let top = -1
    const p = new THREE.Vector3()
    for (let x = -30; x <= 30; x++) {
      p.set(this.camera.position.x + x, 0, this.floorEnd).project(this.camera)
      if (p.z < 1 && Math.abs(p.x) < 1.2) top = Math.max(top, p.y)
    }
    return (Math.min(top, 1) * 0.5 + 0.5) * height
  }

  /** While only a vehicle turns, everything else in the mirrored view is copied from the last time. */
  private drawMirror() {
    const { renderer, scene, mirrorCam, mirror, rest, turning } = this
    const key = [...turning.map((o) => o.id), ...mirrorCam.matrixWorld.elements, ...mirrorCam.projectionMatrix.elements].join()
    renderer.setRenderTarget(mirror)
    if (key !== this.mirrorKey) {
      this.mirrorKey = key
      this.restReady = this.backdropReady = false
      return renderer.render(scene, mirrorCam)
    }
    if (!this.restReady) {
      const sort = (o: THREE.Object3D, moving: boolean) =>
        o.traverse((c) => {
          const m = (c as THREE.Mesh).material as THREE.Material | undefined
          if (!m || c === this.backdrop) return
          // see-through things come last, so in the mirror they are drawn anew every time
          c.layers.set(moving || m.transparent ? LAYER.mirrorMoving : LAYER.mirrorRest)
          c.layers.enable(m.blending === THREE.MultiplyBlending ? LAYER.floor : moving ? LAYER.moving : LAYER.rest)
        })
      sort(scene, false)
      for (const o of turning) sort(o, true)
      this.floor!.traverse((c) => c.layers.set(LAYER.floor))
      for (const l of EVERY) this.floor!.traverse((c) => c.layers.enable(l))
      mirrorCam.layers.set(LAYER.mirrorRest)
      renderer.setRenderTarget(rest)
      renderer.render(scene, mirrorCam)
      renderer.setRenderTarget(mirror)
      this.restReady = true
    }
    const gl = renderer.getContext() as WebGL2RenderingContext
    const { __webglFramebuffer } = renderer.properties.get(rest) as { __webglFramebuffer: WebGLFramebuffer }
    renderer.state.bindFramebuffer(gl.READ_FRAMEBUFFER, __webglFramebuffer)
    gl.blitFramebuffer(0, 0, rest.width, rest.height, 0, 0, rest.width, rest.height, gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT, gl.NEAREST)
    renderer.setRenderTarget(mirror)
    mirrorCam.layers.set(LAYER.mirrorMoving)
    this.over(mirrorCam)
    for (const l of EVERY) mirrorCam.layers.enable(l)
  }

  /** Draws on top of what is there. */
  private over(camera: THREE.Camera) {
    const { renderer, scene } = this
    const { background } = scene
    scene.background = null
    renderer.autoClear = false
    renderer.render(scene, camera)
    renderer.autoClear = true
    scene.background = background
  }

  /**
   * The same picture as drawing everything, while only one vehicle turns: the floor, then a copy of all that rests on it, then the vehicle.
   * That order is safe because nothing stands between the camera and the vehicle it looks at, nor below the floor.
   */
  private drawTurning() {
    const { renderer, scene, camera, backdrop } = this
    if (!this.backdropReady) {
      renderer.setClearAlpha(0)
      renderer.clear()
      camera.layers.set(LAYER.rest)
      this.over(camera)
      renderer.setClearAlpha(1)
      renderer.copyFramebufferToTexture(backdrop.material.uniforms.tRest.value)
      this.backdropReady = true
    }
    camera.layers.set(LAYER.floor)
    renderer.render(scene, camera)
    camera.layers.set(LAYER.moving)
    this.over(camera)
    for (const l of EVERY) camera.layers.enable(l)
    camera.layers.disable(LAYER.moving)
  }

  private draw() {
    const { inset, lift } = this.now
    const { renderer, scene, camera, mirrorCam, mirror, rest, floor, target, cover, size } = this
    const { x: width, y: height } = this.floorUniforms.screen.value
    this.pose()
    camera.lookAt(target)
    camera.updateProjectionMatrix()
    camera.projectionMatrix.elements[8] += inset * 2
    camera.projectionMatrix.elements[9] -= lift * 2
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert()
    camera.updateMatrixWorld()
    camera.userData.pixel = 2000 / (camera.projectionMatrix.elements[5] * height) // millimetres one pixel covers, a metre away

    if (floor) {
      // The floor is y = 0, so its mirror image is just the view from below, flipped vertically in the shader.
      mirrorCam.position.copy(camera.position).setY(-camera.position.y)
      mirrorCam.lookAt(target.x, -target.y, target.z)
      mirrorCam.near = camera.near
      mirrorCam.far = camera.far
      mirrorCam.projectionMatrix.copy(camera.projectionMatrix)
      mirrorCam.projectionMatrix.elements[9] *= -1
      mirrorCam.projectionMatrixInverse.copy(mirrorCam.projectionMatrix).invert()
      mirrorCam.updateMatrixWorld()
      mirrorCam.userData.pixel = (camera.userData.pixel * height) / mirror.height
      // only the rows that the floor shows, and what its blur reaches beyond them
      const scale = mirror.height / height
      const from = Math.max(0, Math.floor((height - this.floorTop(height) - 64) * scale))
      const to = Math.min(mirror.height, Math.ceil((height - (cover.bottom * height) / size.h + 64) * scale))
      for (const t of [mirror, rest]) t.scissor.set(0, from, mirror.width, Math.max(0, to - from))
      floor.visible = false
      this.drawMirror()
      renderer.setRenderTarget(null)
      floor.visible = true
      scene.matrixWorldAutoUpdate = false // just done
    }
    renderer.setScissorTest(cover.top + cover.bottom > 0)
    renderer.setScissor(0, cover.bottom, width, size.h - cover.top - cover.bottom)
    if (this.row && this.restReady && this.turning.length === 1) this.drawTurning()
    else renderer.render(scene, camera)
    renderer.setScissorTest(false)
    scene.matrixWorldAutoUpdate = true
  }

  get stats() {
    const { render, memory } = this.renderer.info
    return { calls: render.calls, triangles: render.triangles, geometries: memory.geometries, textures: memory.textures }
  }

  dispose() {
    this.gone = true
    this.trip?.end()
    cancelAnimationFrame(this.raf)
    this.loadId++
    this.clearCar()
    dispose(this.scene)
    this.around?.dispose() // the texture alone would leave its buffers behind
    this.mirror.dispose()
    this.rest.dispose()
    this.backdrop.material.uniforms.tRest.value.dispose()
    this.renderer.dispose()
    if (import.meta.env.PROD) this.renderer.forceContextLoss() // phones allow few contexts and free the memory late
  }
}

/** Frees the memory below root. Materials are not disposed: that would throw away their shaders, which the next vehicle needs again. */
export function dispose(root: THREE.Object3D) {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh
    if (!mesh.isMesh) return
    mesh.geometry.dispose()
    for (const m of [mesh.material].flat()) for (const value of Object.values(m)) if (value instanceof THREE.Texture) value.dispose()
  })
}
