import * as THREE from 'three'
import { Driver, type Machine } from './driver'
import type { Play } from './records'
import type { Showroom } from './scene'
import { SHADOW } from './shadow'
import { Arena, Flames } from './sky'
import { course, lamp, Stunt, type Course, type Event, type Pilot, type V3 } from './stunt'
import { Track } from './track'

/** Where the wheels and lamps are; scripts/spots.mjs finds them. */
export type Spots = { wheels: number[][]; lamps: number[][] }
export type Stage = 'leaving' | 'dark' | 'track' | 'failed'
/** lap: the finish line was crossed. own: the lap behind it was driven by hand all the way; next: whether the new one starts by hand. */
export type News = Event | { kind: 'lap'; time?: number; own: boolean; next: boolean }
/** What a stunt game needs to know: how many buses, and the lines to draw where others have landed. */
export type Setup = { row: number; lines: { feet: number; name: string; colour: string }[] }

const STILL = /^(paint|glass|privacy|tint|lens|body|fairing|shell|plate|letters|seat|saddle|dash|screen|headliner|carpet|cloth|interior|reflector|lamps|zx10r)/i
const ZOOM = 5.2 // seconds the camera takes to come down
const GREEN = 5.1 // seconds from the first picture of the track to the green light

/** Turns wheels, steers and leans the body, all in the vertex shader; the vehicles come as merged shapes. */
function rolling(mesh: THREE.Mesh, spots: Spots, u: Record<string, THREE.IUniform>, root: THREE.Object3D, bike: boolean) {
  const original = mesh.material as THREE.MeshPhysicalMaterial
  const m = original.clone()
  // the shapes are stored shrunk and shifted, so the wheels are translated into those terms
  const local = root.matrixWorld.clone().invert().multiply(mesh.matrixWorld)
  const size = local.getMaxScaleOnAxis()
  const at = new THREE.Vector3().setFromMatrixPosition(local)
  const marked = !!mesh.geometry.attributes.spin
  const turns = bike ? marked : !STILL.test(original.name)
  const tyre = /^(rubber|tire)/.test(original.name) // its tread may stick out; anything else that far out is a fender
  const wheels = spots.wheels.map(([z, r, half, x]) => ({ value: [new THREE.Vector4((z - at.z) / size, (r - at.y) / size, (r * (tyre ? 1.15 : 0.99)) / size, (half + (tyre ? 0.05 : 0)) / size), x / size] as const }))
  m.onBeforeCompile = (s, renderer) => {
    original.onBeforeCompile(s, renderer)
    Object.assign(s.uniforms, u, {
      wheelF: { value: wheels[0].value[0] }, wheelR: { value: wheels[1].value[0] }, trackX: { value: new THREE.Vector3(wheels[0].value[1], wheels[1].value[1], at.x / size) }, sill: { value: new THREE.Vector3(0, (0.35 - at.y) / size, -at.z / size) },
    })
    s.vertexShader = s.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
        ${marked ? 'attribute float spin;' : ''}
        uniform vec4 wheelF, wheelR; uniform vec3 trackX, sill, roll, sway;
        vec3 turnX(vec3 p, float a) { float c = cos(a), s = sin(a); return vec3(p.x, c * p.y - s * p.z, s * p.y + c * p.z); }
        vec3 turnY(vec3 p, float a) { float c = cos(a), s = sin(a); return vec3(c * p.x + s * p.z, p.y, c * p.z - s * p.x); }
        vec3 turnZ(vec3 p, float a) { float c = cos(a), s = sin(a); return vec3(c * p.x - s * p.y, s * p.x + c * p.y, p.z); }
        vec3 hub; float wheel;
        void findWheel(vec3 p) {
          float x = p.x + trackX.z, side = x < 0.0 ? -1.0 : 1.0;
          vec4 w = p.z > (wheelF.x + wheelR.x) * 0.5 ? wheelF : wheelR;
          wheel = w == wheelF ? 1.0 : 2.0;
          float middle = side * (wheel == 1.0 ? trackX.x : trackX.y);
          hub = vec3(middle - trackX.z, w.y, w.x);
          if (${marked ? 'spin < 0.5' : 'length(p.yz - w.yx) > w.z || abs(x - middle) > w.w'}) wheel = 0.0;
        }
        vec3 posed(vec3 v) {
          ${turns ? 'if (wheel > 0.0) { v = turnX(v, wheel == 1.0 ? roll.x : roll.y); return wheel == 1.0 ? turnY(v, roll.z) : v; }' : ''}
          return turnX(turnZ(v, sway.x), sway.y);
        }`,
      )
      .replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\nfindWheel(position); objectNormal = posed(objectNormal);')
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        findWheel(position);
        { vec3 pivot = ${turns ? 'wheel > 0.0 ? hub : ' : ''}vec3(-trackX.z, sill.y, sill.z); transformed = posed(transformed - pivot) + pivot; }`,
      )
  }
  const key = original.customProgramCacheKey()
  m.customProgramCacheKey = () => `${key} rolling ${turns} ${marked}`
  return m
}

/** Tells the shapes of a motorcycle which of their vertices turn: forks and chains reach into its wheels. */
async function mark(meshes: THREE.Mesh[], id: string) {
  if (meshes.some((m) => m.geometry.attributes.spin)) return // from an earlier drive
  const r = await fetch(`${import.meta.env.BASE_URL}track/${id}.bin`)
  if (!r.ok) throw new Error(`${r.status} for the wheels of ${id}`)
  const bits = new Uint8Array(await r.arrayBuffer())
  const count = meshes.reduce((n, m) => n + m.geometry.attributes.position.count, 0)
  if (Math.ceil(count / 8) !== bits.length) return console.warn(`the wheels of ${id} do not match its model: run scripts/spots.mjs`)
  let n = 0
  for (const { geometry } of meshes) {
    const spin = Uint8Array.from({ length: geometry.attributes.position.count }, () => (bits[n >> 3] >> (n++ & 7)) & 1)
    if (spin.includes(1)) geometry.setAttribute('spin', new THREE.BufferAttribute(spin, 1))
  }
}

function spot(colour: string) {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const g = c.getContext('2d')!
  const r = g.createRadialGradient(64, 64, 0, 64, 64, 64)
  r.addColorStop(0, 'rgba(255,255,255,1)')
  r.addColorStop(0.1, 'rgba(255,255,255,0.85)')
  r.addColorStop(0.22, colour.replace('A', '0.34'))
  r.addColorStop(0.5, colour.replace('A', '0.08'))
  r.addColorStop(1, colour.replace('A', '0'))
  g.fillStyle = r
  g.fillRect(0, 0, 128, 128)
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.SRGBColorSpace
  return t
}

/** The glow of the lamps, and what the headlamps throw on the floor. */
class Lamps {
  group = new THREE.Group()
  on = 0 // from 0 to 1
  brake = 0
  private glows: { s: THREE.Sprite; ahead: number; size: number }[] = []
  private pool: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>

  constructor(spots: Spots) {
    const [white, red] = [spot('rgba(200,224,255,A)'), spot('rgba(255,30,14,A)')]
    spots.lamps.forEach(([x, y, z, size, left = -x], i) => {
      const ahead = i ? -1 : 1
      for (const at of new Set([x, left || 0])) {
        const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: i ? red : white, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, fog: false, toneMapped: false }))
        s.position.set(at, y, z + ahead * 0.08)
        s.renderOrder = 4
        this.glows.push({ s, ahead, size: 0.35 + size * (i ? 5 : 11) })
        this.group.add(s)
      }
    })
    const front = spots.lamps[0]
    this.pool = new THREE.Mesh(
      new THREE.PlaneGeometry(4.6, 7).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ map: spot('rgba(255,240,214,A)'), blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, fog: false }),
    )
    this.pool.position.set(0, 0.03, front[2] + 3.6)
    this.pool.renderOrder = 3
    this.group.add(this.pool)
  }

  update(camera: THREE.Camera, day: boolean) {
    const eye = this.group.worldToLocal(camera.position.clone())
    for (const { s, ahead, size } of this.glows) {
      const to = eye.clone().sub(s.position).normalize()
      const seen = THREE.MathUtils.smoothstep(to.z * ahead, -0.05, 0.6)
      const power = ahead > 0 ? this.on * (day ? 0.8 : 1) : this.on * (0.4 + 0.6 * this.brake)
      s.material.opacity = power * seen
      s.visible = s.material.opacity > 0.01
      s.scale.setScalar(size * (0.75 + 0.35 * power))
    }
    this.pool.material.opacity = this.on * (day ? 0 : 0.85)
    this.pool.visible = !day && this.on > 0.01
  }

  dispose() {
    for (const { s } of this.glows) {
      s.material.map!.dispose()
      s.material.dispose()
    }
    this.pool.material.map!.dispose()
    this.pool.material.dispose()
    this.pool.geometry.dispose()
  }
}

/** One drive: out of the garage, round the track or through one of the stunt games for as long as you like, and back. */
export class Trip {
  onTrack = false
  auto = true
  input: Pilot = { steer: 0, gas: 0, brake: 0, nitro: false }
  play: Play
  hear?: (news: News) => void
  driver?: Driver // on the race track
  stunt?: Stunt // in the other games
  private track?: Track
  private arena?: Arena
  private course?: Course
  private flames?: Flames
  private setup: Setup
  private own = false
  private tempo = 1
  private rockets = 0 // seconds of fireworks left
  private ready = false
  private failed = false
  private age = 0
  private rolled = 0 // metres driven in the garage
  private pace = 0
  private lit = 0 // seconds since the engine started
  private dark = 0
  private zoom = 0
  private sunlit = 1
  private lamps: Lamps
  private uniforms = { roll: { value: new THREE.Vector3() }, sway: { value: new THREE.Vector3() } }
  private looks = new Map<THREE.Mesh, THREE.Material | THREE.Material[]>()
  private place: THREE.Object3D // what stands in the garage and is moved
  private home: THREE.Vector3
  private rig = new THREE.Group() // what drives on the track, level with the road
  private body = new THREE.Group() // the vehicle on it, which may lean
  private patch?: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial> // the soft shade below it, baked for the garage floor
  private box = new THREE.Box3()
  private round: number // how far out the tyres of a motorcycle are round
  private lag = 0
  private shake = 0
  private swing = 0
  private gone = false
  private room: Showroom
  private model: THREE.Object3D
  private id: string
  private spots: Spots
  private machine: Machine
  private tell: (stage: Stage) => void

  constructor(room: Showroom, model: THREE.Object3D, id: string, spots: Spots, machine: Machine, play: Play, setup: Setup, tell: (stage: Stage) => void) {
    this.room = room
    this.play = play
    this.setup = setup
    this.model = model
    this.id = id
    this.spots = spots
    this.machine = machine
    this.tell = tell
    this.place = model.parent!
    this.home = this.place.position.clone()
    this.lamps = new Lamps(spots)
    model.updateWorldMatrix(true, true)
    model.traverse((o) => {
      const mesh = o as THREE.Mesh
      if (!mesh.isMesh) return
      if ((mesh.material as THREE.Material).blending === THREE.MultiplyBlending) return void (this.patch = mesh as typeof this.patch)
      this.looks.set(mesh, mesh.material)
    })
    this.rig.rotation.order = 'YXZ'
    this.round = machine.bike ? (spots.wheels[0][2] + spots.wheels[1][2]) / 2 - 0.02 : 0
    tell('leaving')
    void this.prepare()
  }

  /** Everything slow happens behind the closing doors: shaders for the turning wheels, then the track itself. */
  private async prepare() {
    const { renderer, scene, camera, mirror } = this.room.stage
    try {
      const mine = new Map<THREE.Mesh, THREE.Material>()
      if (this.machine.bike) await mark([...this.looks.keys()], this.id)
      if (this.gone) return
      for (const mesh of this.looks.keys()) mine.set(mesh, rolling(mesh, this.spots, this.uniforms, this.model, this.machine.bike))
      const put = () => mine.forEach((m, mesh) => (mesh.material = m))
      const back = () => mine.forEach((_, mesh) => (mesh.material = this.looks.get(mesh)!))
      // compileAsync looks at the materials at once, and only waits for the graphics chip afterwards
      put()
      const built = [renderer.compileAsync(this.model, camera, scene)]
      renderer.setRenderTarget(mirror)
      built.push(renderer.compileAsync(this.model, camera, scene))
      renderer.setRenderTarget(null)
      back()
      await Promise.all(built)
      if (this.gone) return mine.forEach((m) => m.dispose())
      put()
      this.model.add(this.lamps.group)
      this.room.changed()
      if (this.play === 'race') {
        const track = (this.track = new Track())
        await track.load(renderer, this.room.stage.quality)
        if (this.gone) return
        await renderer.compileAsync(this.model, track.camera, track.scene)
        this.driver = new Driver(track.layout, this.machine)
      } else {
        this.auto = false
        this.course = course(this.play)
        const arena = (this.arena = new Arena(this.play, this.course))
        await arena.load(renderer, this.room.stage.quality)
        if (this.gone) return
        await renderer.compileAsync(this.model, arena.camera, arena.scene)
        this.again(this.setup)
      }
      this.ready = true
    } catch (e) {
      console.error(e)
      this.failed = true
    }
  }

  /** In the garage: start the engine, light up, roll out. True while there is more to come, which is always. */
  leave(dt: number, still: boolean) {
    this.age += dt
    const started = this.model.children.includes(this.lamps.group) && this.age > (still ? 0 : 0.75)
    if (started) this.lit += dt
    const t = this.lit
    // the lamps flicker once as the engine catches, and the body shudders
    this.lamps.on = t < 0.09 ? 0.55 : t < 0.2 ? 0.12 : THREE.MathUtils.smoothstep(t, 0.2, 0.55)
    this.lamps.brake = t < 1.1 ? 1 : 0
    const { bike } = this.machine
    const shudder = Math.exp(-t * 3.2) * Math.min(1, t * 20) * (bike ? 0 : 1)
    this.uniforms.sway.value.set(Math.sin(t * 46) * 0.006 * shudder, 0, 0)
    if (t > 1 && !still) {
      this.pace = Math.min(5.5, this.pace + dt * (0.6 + this.rolled * 0.9))
      this.rolled += this.pace * dt
      const yaw = this.place.rotation.y
      this.place.position.set(this.home.x + Math.sin(yaw) * this.rolled, this.home.y, this.home.z + Math.cos(yaw) * this.rolled)
      this.uniforms.sway.value.y = bike ? 0 : -0.011 * Math.min(1, this.pace) * Math.exp(-this.rolled * 0.5)
      this.spin(this.pace * dt)
    }
    this.lamps.update(this.room.stage.camera, false)
    if (!this.dark && (still ? t > 0.6 : this.rolled > 7.5)) {
      this.dark = this.age
      this.tell('dark')
    }
    if (this.failed && this.dark) {
      this.failed = false
      this.tell('failed')
    }
    if (this.dark && this.age - this.dark > 0.45 && this.ready) this.arrive(still)
    return true
  }

  /** A new attempt at a stunt game. */
  again(setup: Setup) {
    this.setup = setup
    if (this.play === 'race') return
    this.stunt = new Stunt(this.play, this.machine, setup.row, this.course)
    Object.assign(this.input, { steer: 0, gas: 0, brake: 0, nitro: false })
    this.tempo = 1
    this.rockets = 0
    this.arena!.reset()
    if (this.play !== 'jump') return
    this.arena!.setRow(setup.row)
    this.arena!.records(setup.lines)
  }
  /** Fireworks for a record. */
  celebrate() {
    this.rockets = 2.6
  }

  private spin(metres: number) {
    const { roll } = this.uniforms
    this.spots.wheels.forEach(([, r], i) => {
      const a = roll.value.getComponent(i) + metres / r
      roll.value.setComponent(i, a % (2 * Math.PI))
    })
  }

  private arrive(still: boolean) {
    this.onTrack = true
    this.place.position.copy(this.home)
    this.rig.add(this.body.add(this.model))
    this.rig.updateMatrixWorld(true)
    for (const o of this.looks.keys()) this.box.union(o.geometry.boundingBox!.clone().applyMatrix4(o.matrixWorld))
    if (this.patch) {
      this.rig.attach(this.patch) // it stays on the road when a motorcycle leans
      this.patch.position.y = 0.012
      this.patch.updateMatrix()
      Object.assign(this.patch.material, { polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -30, needsUpdate: true })
    }
    ;(this.track ?? this.arena)!.scene.add(this.rig)
    if (this.arena) {
      if (this.patch) {
        // the course draws it itself, on whatever is below
        this.patch.visible = false
        this.arena.uniforms.tPatch.value = this.patch.material.map
      }
      const [, rear] = this.spots.lamps
      const z = this.box.min.z + 0.06
      const side = Math.min(0.62, Math.abs(rear[0]) * 0.75)
      this.flames = new Flames(this.machine.bike ? [[-0.17, 0.5, z + 0.35]] : [[side, 0.3, z], [-side, 0.3, z]])
      this.body.add(this.flames.group)
    }
    this.model.traverse((o) => {
      const m = (o as THREE.Mesh).material as THREE.Material | undefined
      if (this.looks.has(o as THREE.Mesh) && m && !m.transparent) o.layers.enable(SHADOW)
      o.layers.enable(0)
    })
    this.room.alone(true)
    this.pace = 0
    this.zoom = still ? ZOOM : 0
    if (this.driver) this.lag = this.driver.heading
    this.frame(1 / 60)
    this.tell('track')
  }

  /** Out there: one picture. */
  frame(dt: number) {
    if (this.stunt) return this.perform(dt)
    const { machine } = this
    const [track, driver] = [this.track!, this.driver!]
    const { renderer, size } = this.room.stage
    this.zoom += dt
    const go = this.zoom > GREEN
    track.setLights(lamp(this.zoom - GREEN))
    const input = !go && this.auto ? { steer: 0, gas: 0, brake: 0 } : this.auto ? driver.auto() : this.input
    // small steps, so that a late frame does not change the driving
    for (let left = dt; left > 1e-6; left -= 1 / 120) {
      driver.advance(Math.min(left, 1 / 120), input)
      if (this.auto) this.own = false
      if (!driver.crossed) continue
      this.hear?.({ kind: 'lap', time: driver.crossed.time, own: this.own, next: !this.auto })
      driver.crossed = undefined
      this.own = !this.auto
    }
    this.spin(driver.speed * dt)

    const { rig, uniforms } = this
    const side = driver.bend * driver.speed ** 2
    rig.position.set(driver.x, driver.y, driver.z)
    const ease = 1 - Math.exp(-dt * 7)
    this.swing += (side - this.swing) * ease
    const buzz = (driver.rough ? 0.012 : 0.0012) * Math.min(1, Math.abs(driver.speed) / 12)
    const jitter = Math.sin(this.zoom * 61) * buzz
    rig.rotation.set(-Math.atan(driver.slope), driver.heading, 0)
    const lean = machine.bike ? -1.02 * Math.tanh(this.swing / 15) : 0
    this.body.rotation.z = lean
    this.body.position.set(this.round * Math.sin(lean), this.round * (1 - Math.cos(lean)), 0) // rolls over its round tyres instead of sinking in
    uniforms.roll.value.z = machine.bike ? 0 : THREE.MathUtils.clamp(Math.atan(driver.bend * machine.base) * 1.25, -0.5, 0.5)
    uniforms.sway.value.set(machine.bike ? 0 : this.swing * 0.0042 + jitter, machine.bike ? 0 : -THREE.MathUtils.clamp(driver.pull, -10, 6) * 0.0028 + jitter * 0.6, 0)
    this.lamps.brake += ((input.brake > 0.05 && driver.speed > 0.5 ? 1 : 0) - this.lamps.brake) * (1 - Math.exp(-dt * 25))
    this.lamps.on = 1

    this.chase(dt)
    rig.updateMatrixWorld(true)
    this.lamps.update(track.camera, true)
    this.sunlit += (track.sunAt(driver.x, driver.z) - this.sunlit) * (1 - Math.exp(-dt * 9))
    track.follow(rig.position, this.sunlit)
    const { min, max } = this.box
    const middle = new THREE.Vector3(0, max.y / 2, (min.z + max.z) / 2).applyMatrix4(this.body.matrixWorld)
    track.shadow.cast(renderer, track.scene, rig.matrixWorld, middle, max.z - min.z, max.y)
    const { camera } = track
    camera.aspect = size.w / size.h
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()
    camera.userData.pixel = 2000 / (camera.projectionMatrix.elements[5] * renderer.domElement.height)
    const { toneMappingExposure } = renderer
    renderer.toneMappingExposure = 1.75
    renderer.render(track.scene, camera)
    renderer.toneMappingExposure = toneMappingExposure
  }

  /** In a stunt game: one picture. */
  private perform(dt: number) {
    const { rig, body, uniforms, machine } = this
    const [arena, stunt] = [this.arena!, this.stunt!]
    const { renderer, size } = this.room.stage
    this.zoom += dt
    // the big jump runs in slow motion
    const slow = this.play === 'jump' && stunt.state === 'air' && !stunt.result ? 0.6 : 1
    this.tempo += (slow - this.tempo) * (1 - Math.exp(-dt * 7))
    dt *= this.tempo
    for (let left = dt; left > 1e-6; left -= 1 / 120) stunt.advance(Math.min(left, 1 / 120), this.input)
    const { p, f, u, speed, state } = stunt
    this.spin((state === 'wreck' ? speed * 0.3 : speed) * dt)

    // it turns about its middle, not about its tyres
    const [up, ahead] = [new THREE.Vector3(...u), new THREE.Vector3(...f)]
    rig.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(new THREE.Vector3().crossVectors(up, ahead), up, ahead))
    rig.position.set(...p).addScaledVector(new THREE.Vector3(...stunt.ground.u), 0.55).addScaledVector(up, -0.55)
    const { bike, base } = machine
    const firm = state === 'road' || state === 'wait'
    const side = firm ? stunt.steer * Math.min(1, Math.abs(speed) / 14) : 0
    this.swing += (side - this.swing) * (1 - Math.exp(-dt * 8))
    const lean = bike ? -0.55 * this.swing : 0
    body.rotation.z = lean
    body.position.set(this.round * Math.sin(lean), this.round * (1 - Math.cos(lean)) - (bike ? 0 : 0.035 * stunt.squat), 0)
    uniforms.roll.value.z = bike ? 0 : THREE.MathUtils.clamp(stunt.steer * 0.42 * Math.min(1, 14 / Math.max(6, Math.abs(speed))) * Math.min(1, base / 2.6), -0.45, 0.45)
    const jitter = Math.sin(this.zoom * 61) * (0.0012 + 0.006 * stunt.scrape) * Math.min(1, Math.abs(speed) / 12)
    uniforms.sway.value.set(bike ? 0 : this.swing * 0.05 + jitter, bike ? 0 : (firm ? -THREE.MathUtils.clamp(stunt.pull, -10, 9) * 0.0028 : 0) + jitter * 0.6, 0)
    this.lamps.brake += ((this.input.brake > 0.05 || state === 'wait' ? 1 : 0) - this.lamps.brake) * (1 - Math.exp(-dt * 25))
    this.lamps.on = 1
    this.flames!.update(dt, stunt.boost)
    rig.updateMatrixWorld(true)

    for (const e of stunt.events.splice(0)) {
      if (e.kind === 'land') {
        arena.shake = Math.max(arena.shake, Math.min(1, e.hard / 13))
        if (e.hard > 5) this.sparks(26, 5)
      }
      if (e.kind === 'pad') arena.burst(p, [stunt.v[0], 2, stunt.v[2]], 30, '#3fd8ff', 7, 0.6)
      if (e.kind === 'back') arena.reset()
      this.hear?.(e)
    }
    if (state === 'wreck' && stunt.scrape > 0.9) arena.shake = Math.max(arena.shake, 0.6)
    if (stunt.scrape > 0.25 && Math.abs(speed) > 4) this.sparks(Math.random() < stunt.scrape ? 3 : 1, 3)
    if (this.rockets > 0) {
      const before = Math.floor(this.rockets * 4)
      this.rockets -= dt
      if (Math.floor(this.rockets * 4) !== before) {
        const { t, l } = stunt.course.frame(stunt.s)
        const [far, aside, high] = [16 + Math.random() * 24, (Math.random() - 0.5) * 34, 9 + Math.random() * 11]
        arena.burst([0, 1, 2].map((i) => p[i] + t[i] * far + l[i] * aside + (i === 1 ? high : 0)) as V3, [0, 2, 0], 70, ['#ffb347', '#ff4c3b', '#5fd4ff', '#fff2c8'][before % 4], 13, 1.5)
      }
    }

    arena.update(renderer, dt, stunt, body.matrixWorld, this.box)
    arena.chase(dt, stunt, machine, size.w / size.h)
    const { camera } = arena
    this.lamps.update(camera, true)
    camera.userData.pixel = 2000 / (camera.projectionMatrix.elements[5] * renderer.domElement.height)
    const { toneMappingExposure } = renderer
    renderer.toneMappingExposure = arena.exposure
    renderer.render(arena.scene, camera)
    renderer.toneMappingExposure = toneMappingExposure
  }

  private sparks(n: number, wide: number) {
    const { p, f, u, speed, d, course: c, s } = this.stunt!
    // at the side that touches the edge, otherwise below it
    const { l } = c.frame(s)
    const at = Math.abs(d) > c.half[Math.min(c.length, Math.max(0, Math.floor(s)))] - 1.4 ? Math.sign(d) * 0.9 : (Math.random() - 0.5) * 1.4
    this.arena!.burst([0, 1, 2].map((i) => p[i] + l[i] * at + u[i] * 0.08 - f[i] * Math.random() * 1.5) as V3, [0, 1, 2].map((i) => f[i] * speed * 0.55 + u[i] * 2) as V3, n, '#ffa63d', wide, 0.55)
  }

  /** The camera: down from the sky at first, then behind the vehicle. */
  private chase(dt: number) {
    const { machine } = this
    const [track, driver] = [this.track!, this.driver!]
    const { camera } = track
    const off = Math.atan2(Math.sin(driver.heading - this.lag), Math.cos(driver.heading - this.lag))
    this.lag += off * (1 - Math.exp(-dt * 4.2))
    const fast = Math.min(1, Math.abs(driver.speed) / 60)
    const long = machine.base > 3 ? 1.22 : 1
    const wait = 1 - THREE.MathUtils.smootherstep((this.zoom - GREEN) / 1.6, 0, 1) // further back until the start, so that the lights are in the picture
    const near = (machine.bike ? 4.6 : 7 * long) + 0.9 * fast + 5 * wait
    const t = Math.min(1, this.zoom / ZOOM)
    const e = 1 - (1 - t) ** 3 * (1 + 3 * t * 0.35)
    const dist = Math.exp(THREE.MathUtils.lerp(Math.log(210), Math.log(near), e))
    const pitch = THREE.MathUtils.lerp(0.62, (machine.bike ? 0.16 : 0.145) - 0.1 * wait, e ** 1.4)
    const yaw = this.lag + Math.PI + 1.9 * (1 - e) ** 1.3
    const aim = new THREE.Vector3(driver.x, driver.y + (machine.bike ? 0.85 : 0.78 * long) + 1.6 * wait * e, driver.z)
    aim.x += Math.sin(driver.heading) * 0.8 * e
    aim.z += Math.cos(driver.heading) * 0.8 * e
    this.shake = Math.max(this.shake * Math.exp(-dt * 5), driver.bump, driver.rough ? 0.12 * fast : 0)
    const quiver = (this.shake * 0.09 + fast * fast * 0.006) * e
    camera.position.set(aim.x + Math.sin(yaw) * Math.cos(pitch) * dist, aim.y + Math.sin(pitch) * dist + Math.sin(this.zoom * 47) * quiver, aim.z + Math.cos(yaw) * Math.cos(pitch) * dist)
    camera.position.x += Math.sin(this.zoom * 39) * quiver * 0.6
    camera.up.set(0, 1, 0)
    camera.lookAt(aim)
    const { size } = this.room.stage
    // wider on squarer screens, and with speed
    const wide = Math.max(1, 1.9 / (size.w / size.h))
    camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(17.5 + 7 * fast)) * wide))
    camera.near = dist > 40 ? 2 : 0.3
  }

  get bike() {
    return this.machine.bike
  }
  get speed() {
    return (this.driver ?? this.stunt)?.speed ?? 0
  }

  /** Puts the vehicle back where it was. */
  end(alive = true) {
    this.gone = true
    if (alive) {
      this.model.remove(this.lamps.group)
      if (this.patch) {
        this.model.add(this.patch)
        this.patch.visible = true
        this.patch.position.set(0, 0.004, 0)
        this.patch.rotation.set(0, 0, 0)
        this.patch.updateMatrix()
        Object.assign(this.patch.material, { polygonOffset: false, needsUpdate: true })
      }
      this.place.position.copy(this.home)
      this.place.add(this.model)
      for (const [mesh, look] of this.looks) {
        if (mesh.material !== look) (mesh.material as THREE.Material).dispose()
        mesh.material = look
        mesh.layers.set(0)
      }
    }
    this.lamps.dispose()
    this.track?.dispose()
    this.arena?.dispose()
    this.flames?.dispose()
    if (this.onTrack) this.room.alone(false)
    this.room.changed()
  }
}
