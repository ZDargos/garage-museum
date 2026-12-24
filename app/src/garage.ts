import * as THREE from 'three'
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js'
import cards from './cards.json'
import cardsUrl from './cards.webp'
import { bakedMap, dispose, gltf, loadVehicle, MIRROR, PROFILE, SHADOW_SIZE, Showroom, VIEW, type VehicleAssets } from './scene'

const PITCH = 6.4 // metres between bays; this and YAW must match blender/garage.py
export const YAW = 0.72 // parking angle
const HALL = 3 * PITCH // one baked hall section
export const AZIMUTH = -0.22 // the camera looks along the row
export const DIST = 1.14 // further back than in the single showroom
const GLIDE = 0.42 // seconds; larger is lazier

export const STYLES = {
  night: { wall: 5.4, front: 10, mirror: 'mirrored(2.2, 0.7) * (0.30 + 0.60 * pow(1.0 - v.y, 3.0))', lamp: 0xbfeaff, glow: 0.34, fog: 0x060708 },
  warehouse: { wall: 9, front: 10, mirror: 'mirrored(9.0, 2.6) * (0.07 + 0.42 * pow(1.0 - v.y, 4.0))', lamp: 0xffdfae, glow: 0.75, fog: 0x0a0807 },
}
export type Style = keyof typeof STYLES

type Entry = VehicleAssets & { id: string }
type Bay = { spin: THREE.Group; card?: THREE.Mesh; model?: THREE.Object3D; pending?: Promise<void>; yaw: number }

/**
 * Every vehicle parked in one endless row. Bay s holds vehicle s modulo the collection, so the row wraps round.
 * Only vehicles beside the selected one are loaded; anything the camera flies past is a picture on a card.
 */
export class Garage extends Showroom {
  protected row = true
  private halls: THREE.Group[] = []
  private bays = new Map<number, Bay>()
  private slot = 0
  private dir = 1
  private x = 0
  private speed = 0
  private pictures?: THREE.Texture
  private style: Style
  private list: Entry[]
  private still = matchMedia('(prefers-reduced-motion: reduce)').matches

  constructor(canvas: HTMLCanvasElement, style: Style, list: Entry[]) {
    super(canvas)
    this.style = style
    this.list = list
    this.steepest = 0.27 // below the lamps
    this.scene.background = new THREE.Color(STYLES[style].fog)
    this.scene.fog = new THREE.Fog(STYLES[style].fog, 15, 40)
  }

  async loadRoom() {
    const dir = `${import.meta.env.BASE_URL}${this.style}/`
    const [hall, hdr, pictures, ...maps] = await Promise.all([
      gltf.loadAsync(dir + 'hall.glb'),
      new HDRLoader().loadAsync(dir + 'env.hdr'),
      bakedMap(cardsUrl),
      ...['wall', 'struct', 'props', 'ceiling', 'light', 'tile'].map((n) => bakedMap(`${dir}${n}.webp`)),
    ])
    if (this.gone) return
    this.reflect(hdr)
    this.pictures = pictures
    const [wall, struct, props, ceiling, light, tile] = maps
    for (const t of [wall, struct, props, tile]) t.anisotropy = PROFILE[this.quality].aniso
    const { lamp, glow } = STYLES[this.style]
    const basic = (p: THREE.MeshBasicMaterialParameters) => new THREE.MeshBasicMaterial(p)
    const byName: Record<string, THREE.Material> = {
      wall: basic({ map: wall }),
      struct: basic({ map: struct }),
      props: basic({ map: props }),
      ceiling: basic({ map: ceiling }),
      floor: this.polished(light, tile),
      lights_white: basic({ color: new THREE.Color(4, 3.95, 3.85) }),
      lights_cool: basic({ color: new THREE.Color(2.6, 3.7, 4.1) }),
      lights_warm: basic({ color: new THREE.Color(5, 4.4, 3.5) }),
      glow: basic({ map: softSpot(), color: lamp, opacity: glow, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false }),
    }
    const floors = (this.floor = new THREE.Group())
    for (let i = 0; i < 3; i++) {
      const g = new THREE.Group()
      for (const o of hall.scene.children) {
        const part = o.clone()
        part.traverse((c) => {
          if ((c as THREE.Mesh).isMesh) (c as THREE.Mesh).material = byName[o.name]
        })
        if (o.name !== 'floor') g.add(part)
        else floors.add(part)
      }
      this.halls.push(g)
      this.scene.add(g)
    }
    this.scene.add(floors)
    this.setQuality(this.quality)
  }

  /** One bay's surface, repeated, times the baked light of the section, plus the mirrored view. */
  private polished(light: THREE.Texture, tile: THREE.Texture) {
    const { wall, front, mirror } = STYLES[this.style]
    tile.wrapS = THREE.RepeatWrapping
    const m = new THREE.MeshBasicMaterial({ map: light })
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, { tMirror: this.floorUniforms.tMirror, screen: this.floorUniforms.screen, tTile: { value: tile } })
      s.vertexShader = s.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vWorld;')
        .replace('#include <project_vertex>', '#include <project_vertex>\nvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;')
      s.fragmentShader = s.fragmentShader
        .replace('#include <common>', `#include <common>\nvarying vec3 vWorld;\nuniform sampler2D tTile;\n${MIRROR}`)
        .replace(
          '#include <map_fragment>',
          `#include <map_fragment>
          vec3 surface = texture2D(tTile, vec2(vWorld.x / ${PITCH.toFixed(2)} + 0.5, (vWorld.z + ${wall.toFixed(2)}) / ${(wall + front).toFixed(2)})).rgb;
          vec3 v = normalize(cameraPosition - vWorld);
          vec3 refl = min(${mirror}, vec3(3.0));
          diffuseColor.rgb = diffuseColor.rgb * 4.0 * surface + refl * mix(1.0, 0.55, smoothstep(0.1, 0.5, surface.r));`, // paint is duller
        )
    }
    return m
  }

  private bay(slot: number) {
    let bay = this.bays.get(slot)
    if (bay) return bay
    bay = { spin: new THREE.Group(), yaw: YAW }
    const v = this.list[mod(slot, this.list.length)]
    bay.spin.position.x = slot * PITCH
    bay.spin.rotation.y = YAW
    this.scene.add(bay.spin)
    const cell = (cards.ids as string[]).indexOf(v.id)
    if (cell >= 0) {
      const col = cell % cards.cols
      const row = Math.floor(cell / cards.cols)
      const plane = new THREE.PlaneGeometry(cards.width, cards.height)
      const uv = plane.attributes.uv
      for (let i = 0; i < 4; i++) uv.setXY(i, (col + uv.getX(i)) / cards.cols, (row + 1 - uv.getY(i)) / cards.rows)
      // no depth test: the picture's near wheels reach below its own footprint on the floor
      const m = new THREE.MeshBasicMaterial({ map: this.pictures, transparent: true, depthWrite: false, depthTest: false, toneMapped: false })
      bay.card = new THREE.Mesh(plane, m)
      bay.card.position.set(slot * PITCH, VIEW.aim, 0)
      bay.card.rotation.set(-VIEW.pitch, AZIMUTH, 0, 'YXZ')
      // The near wheels stand in front of the picture, more so towards the nose, so its reflection starts lower there.
      const angle = YAW - AZIMUTH
      const fall = 2 * (Math.sin(VIEW.pitch) + (v.aim ?? VIEW.aim) / ((v.dist ?? VIEW.dist) * DIST)) // twice the camera's height over its distance
      const lean = fall / Math.tan(angle)
      const lift = (fall * (v.dist ? 0.1 : 0.8)) / Math.sin(angle) // half the track; motorcycles are the ones seen from nearer
      bay.card.onBeforeRender = function (_renderer, _scene, camera) {
        if (camera.position.y > 0) return // only the view from below, for the floor
        this.matrixWorld.elements[1] += lean
        this.matrixWorld.elements[13] += lift
      }
      this.scene.add(bay.card)
    }
    this.bays.set(slot, bay)
    return bay
  }

  private load(slot: number) {
    const bay = this.bay(slot)
    return (bay.pending ??= this.fetch(slot, bay).catch((e) => {
      bay.pending = undefined
      throw e
    }))
  }

  private async fetch(slot: number, bay: Bay) {
    const { model, shadow } = await loadVehicle(this.list[mod(slot, this.list.length)], PROFILE[this.quality].aniso)
    shadow.colorSpace = THREE.SRGBColorSpace
    const patch = new THREE.Mesh(
      new THREE.PlaneGeometry(SHADOW_SIZE, SHADOW_SIZE).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ map: shadow, transparent: true, depthWrite: false, blending: THREE.MultiplyBlending, premultipliedAlpha: true, toneMapped: false, fog: false, opacity: 0.85 }),
    )
    const uv = patch.geometry.attributes.uv
    for (let i = 0; i < 4; i++) uv.setY(i, 1 - uv.getY(i))
    patch.position.y = 0.004
    model.add(patch)
    const gone = () => this.bays.get(slot) !== bay
    if (!gone()) {
      await this.prepare(model)
      // one texture per frame, so that no single frame stalls
      for (const t of texturesOf(model)) {
        if (gone()) break
        this.renderer.initTexture(t)
        await new Promise(requestAnimationFrame)
      }
    }
    if (gone()) return dispose(model)
    bay.model = model
    bay.spin.add(model)
    if (bay.card) bay.card.visible = false
    this.mirrorKey = ''
    this.wake()
  }

  /** Glides to a vehicle, the short way round. */
  async show(v: VehicleAssets, index: number) {
    const n = this.list.length
    const first = !this.bays.size
    const ahead = mod(index - this.slot, n)
    const steps = ahead > n / 2 ? ahead - n : ahead
    if (steps) this.dir = Math.sign(steps)
    if (!first) this.bay(this.slot).yaw = YAW + Math.atan2(Math.sin(this.now.yaw - YAW), Math.cos(this.now.yaw - YAW))
    const slot = (this.slot += steps)
    if (first || this.still) this.x = slot * PITCH
    const { dist = VIEW.dist, aim = VIEW.aim } = v
    this.home = { yaw: YAW, pitch: VIEW.pitch, dist: dist * DIST, aim }
    this.now.yaw = this.bay(slot).yaw
    if (first) Object.assign(this.now, { dist: this.home.dist * 1.1, aim })
    Object.assign(this.goal, this.home)
    this.wake()
    await this.load(slot)
    void this.fill(slot)
  }

  /** The bays beside it, and on the better setting one more in the direction of travel. */
  private get wanted() {
    const { slot, dir } = this
    return [slot, slot + dir, slot - dir, slot + 2 * dir].slice(0, this.quality === 'high' ? 4 : 3)
  }

  private async fill(slot: number) {
    for (const s of this.wanted) {
      while (slot === this.slot && Math.abs(s - slot) > 1 && Math.abs(this.x - slot * PITCH) > 0.2) await new Promise((r) => setTimeout(r, 100))
      if (slot !== this.slot) return
      await this.load(s).catch(() => {}) // offline and not saved yet: its picture stays
    }
  }

  protected advance(dt: number) {
    let moving = super.advance(dt)
    if (!this.bays.size) return moving // nothing chosen yet
    // a critically damped spring keeps its speed when the selection changes midway
    const goal = this.slot * PITCH
    const w = 2 / GLIDE
    const c = this.x - goal
    const pull = (this.speed + w * c) * dt
    this.x = goal + (c + pull) * Math.exp(-w * dt)
    this.speed = (this.speed - w * pull) * Math.exp(-w * dt)
    if (Math.abs(this.x - goal) > 0.001 || Math.abs(this.speed) > 0.01) moving = true
    else {
      this.x = goal
      this.speed = 0
    }

    const near = Math.round(this.x / PITCH)
    for (let s = near - 2; s <= near + 2; s++) this.bay(s)
    const { wanted } = this
    for (const [s, bay] of this.bays) {
      if (Math.abs(s - near) > 2 && !wanted.includes(s)) this.clear(s, bay)
      else if (s === this.slot) bay.yaw = this.now.yaw
      else if (Math.abs(bay.yaw - YAW) > 0.001) {
        bay.yaw += (YAW - bay.yaw) * (1 - Math.exp(-dt * 5))
        moving = true
      }
      bay.spin.rotation.y = bay.yaw
    }
    return moving
  }

  protected get turning() {
    return [...this.bays].filter(([s, bay]) => s === this.slot || Math.abs(bay.yaw - YAW) > 0.001).map(([, bay]) => bay.spin)
  }

  private clear(slot: number, bay: Bay) {
    this.mirrorKey = ''
    this.bays.delete(slot)
    dispose(bay.spin)
    this.scene.remove(bay.spin)
    if (!bay.card) return
    this.scene.remove(bay.card)
    bay.card.geometry.dispose()
    ;(bay.card.material as THREE.Material).dispose() // the picture itself is shared
  }

  protected pose() {
    const { pitch, dist, aim } = this.now
    this.target.set(this.x, aim, 0)
    const flat = Math.cos(pitch) * dist
    this.camera.position.set(this.x + Math.sin(AZIMUTH) * flat, aim + Math.sin(pitch) * dist, Math.cos(AZIMUTH) * flat)
    const middle = Math.round(this.x / HALL)
    this.halls.forEach((g, i) => {
      g.position.x = (middle + i - 1) * HALL
      this.floor!.children[i].position.x = g.position.x
    })
  }

  dispose() {
    for (const [s, bay] of this.bays) this.clear(s, bay)
    this.pictures?.dispose()
    super.dispose()
  }
}

const mod = (a: number, n: number) => ((a % n) + n) % n

function texturesOf(root: THREE.Object3D) {
  const found = new Set<THREE.Texture>()
  root.traverse((o) => {
    const m = (o as THREE.Mesh).material
    if (m) for (const value of Object.values(m)) if (value instanceof THREE.Texture) found.add(value)
  })
  return found
}

/** Light scattered around a lamp. */
function softSpot() {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const g = c.getContext('2d')!
  const r = g.createRadialGradient(64, 64, 0, 64, 64, 64)
  for (let i = 0; i <= 8; i++) r.addColorStop(i / 8, `rgba(255,255,255,${(1 - i / 8) ** 2.6})`)
  g.fillStyle = r
  g.fillRect(0, 0, 128, 128)
  return new THREE.CanvasTexture(c)
}
