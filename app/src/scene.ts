import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'

export type Quality = 'high' | 'saver'
export type VehicleAssets = { model: string; shadow: string; yaw?: number; dist?: number; aim?: number }

const base = import.meta.env.BASE_URL + 'showroom/'
MeshoptDecoder.useWorkers?.(2) // unpacks models off the main thread, so loading does not stall the picture
export const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
const textures = new THREE.TextureLoader()

export const PROFILE = {
  high: { ratio: 2, mirror: 0.5, aniso: 8 },
  saver: { ratio: 1.25, mirror: 0.25, aniso: 2 },
}
export const VIEW = { yaw: 0.92, pitch: 0.12, dist: 9.2, aim: 0.88 }
const LIMIT = { pitch: [0.03, 0.42], dist: [0.46, 1.065] } // dist: times the starting distance
export const SHADOW_SIZE = 8 // metres covered by a vehicle's baked floor shadow; must match blender/vehicle.py

export async function bakedMap(url: string) {
  const t = await textures.loadAsync(url)
  t.colorSpace = THREE.SRGBColorSpace
  t.flipY = false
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

/** Loads a vehicle and its floor shadow, with the app's own shading applied. */
export async function loadVehicle(v: VehicleAssets, aniso: number) {
  const [model, shadow] = await Promise.all([gltf.loadAsync(v.model), textures.loadAsync(v.shadow)])
  shadow.flipY = false
  shadow.generateMipmaps = false
  shadow.minFilter = THREE.LinearFilter
  model.scene.traverse((o) => {
    const mesh = o as THREE.Mesh
    if (!mesh.isMesh) return
    const m = mesh.material as THREE.MeshPhysicalMaterial
    if (m.map) m.map.anisotropy = aniso
    if (m.transparent) {
      useGlassBlend(m)
      m.side = THREE.FrontSide
      m.depthWrite = false
      mesh.renderOrder = 2
    } else if (mesh.geometry.hasAttribute('color')) useVertexAO(m)
  })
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

export class Showroom {
  protected renderer: THREE.WebGLRenderer
  protected scene = new THREE.Scene()
  protected camera = new THREE.PerspectiveCamera(28, 2, 0.1, 40)
  private mirrorCam = new THREE.PerspectiveCamera()
  protected mirror = new THREE.WebGLRenderTarget(4, 4, {
    type: THREE.HalfFloatType,
    generateMipmaps: true,
    minFilter: THREE.LinearMipmapLinearFilter,
  })
  protected floor?: THREE.Object3D
  private car = new THREE.Group()
  protected floorUniforms = {
    tMirror: { value: this.mirror.texture },
    tShadow: { value: null as THREE.Texture | null },
    screen: { value: new THREE.Vector2(1, 1) },
    carYaw: { value: 0 },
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

  constructor(canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.15
    this.scene.background = new THREE.Color(0x050505)
    this.scene.add(this.car)
    // iOS drops the GL context when the app is backgrounded for long; three restores it, we just redraw.
    canvas.addEventListener('webglcontextrestored', () => this.wake())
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
    const pmrem = new THREE.PMREMGenerator(this.renderer)
    hdr.mapping = THREE.EquirectangularReflectionMapping
    this.scene.environment = pmrem.fromEquirectangular(hdr).texture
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
          ${MIRROR}`,
        )
        .replace(
          '#include <map_fragment>',
          `#include <map_fragment>
          // the vehicle's baked shadow turns with it
          float cs = cos(carYaw), sn = sin(carYaw);
          vec2 p = vec2(cs * vWorld.x - sn * vWorld.z, sn * vWorld.x + cs * vWorld.z);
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
    const { model, shadow } = await loadVehicle(v, PROFILE[this.quality].aniso)
    if (id !== this.loadId) {
      shadow.dispose()
      return dispose(model)
    }
    this.clearCar()
    this.floorUniforms.tShadow.value = shadow
    this.floorUniforms.presence.value = 1
    this.car.add(model)
    const { yaw = VIEW.yaw, dist = VIEW.dist, aim = VIEW.aim } = v
    this.home = { ...VIEW, yaw, dist, aim }
    Object.assign(this.now, { yaw: yaw - 0.7, dist: dist * 1.13, aim })
    Object.assign(this.goal, this.home)
    await this.renderer.compileAsync(this.scene, this.camera)
    this.wake()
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

  /** Shifts the vehicle out from behind the panels: fractions of the canvas covered on the right and bottom. */
  setInset(right: number, vertical: number) {
    this.goal.inset = right / 2
    this.goal.lift = vertical / 2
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
    this.mirror.setSize(Math.max(4, Math.round(buf.x * p.mirror)), Math.max(4, Math.round(buf.y * p.mirror)))
    this.camera.aspect = w / h
    // on squarer screens widen the view so the whole vehicle still fits
    this.camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(14)) * Math.max(1, 2.1 / (w / h))))
    this.wake()
  }

  /** Draws only while something moves, so a resting showroom costs no battery. */
  wake() {
    if (!this.idle) return
    this.idle = false
    this.last = performance.now()
    this.raf = requestAnimationFrame(this.frame)
  }

  private frame = (t: number) => {
    const dt = Math.min((t - this.last) / 1000, 0.05)
    this.last = t
    const moving = this.advance(dt)
    this.draw()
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
      if (Math.abs(d) > 0.0004) moving = true
      this.now[key] += d * k
    }
    return moving
  }

  /** Puts the vehicle and the camera in place. */
  protected pose() {
    const { yaw, pitch, dist, aim } = this.now
    this.car.rotation.y = yaw
    this.floorUniforms.carYaw.value = yaw
    this.target.set(0, aim, 0)
    this.camera.position.set(0, aim + Math.sin(pitch) * dist, Math.cos(pitch) * dist)
  }

  /** Called with true before the reflection is drawn and with false after it. */
  protected reflecting(_on: boolean) {}

  private draw() {
    const { inset, lift } = this.now
    const { renderer, camera, mirrorCam, floor, target } = this
    this.pose()
    camera.lookAt(target)
    camera.updateProjectionMatrix()
    camera.projectionMatrix.elements[8] += inset * 2
    camera.projectionMatrix.elements[9] -= lift * 2
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert()

    if (floor) {
      // The floor is y = 0, so its mirror image is just the view from below, flipped vertically in the shader.
      mirrorCam.position.copy(camera.position).setY(-camera.position.y)
      mirrorCam.lookAt(target.x, -target.y, target.z)
      mirrorCam.near = camera.near
      mirrorCam.far = camera.far
      mirrorCam.projectionMatrix.copy(camera.projectionMatrix)
      mirrorCam.projectionMatrix.elements[9] *= -1
      mirrorCam.projectionMatrixInverse.copy(mirrorCam.projectionMatrix).invert()
      floor.visible = false
      this.reflecting(true)
      renderer.setRenderTarget(this.mirror)
      renderer.render(this.scene, mirrorCam)
      renderer.setRenderTarget(null)
      this.reflecting(false)
      floor.visible = true
    }
    renderer.render(this.scene, camera)
  }

  get stats() {
    const { render, memory } = this.renderer.info
    return { calls: render.calls, triangles: render.triangles, geometries: memory.geometries, textures: memory.textures }
  }

  dispose() {
    this.gone = true
    cancelAnimationFrame(this.raf)
    this.loadId++
    this.clearCar()
    dispose(this.scene)
    this.scene.environment?.dispose()
    this.mirror.dispose()
    this.renderer.dispose()
    if (import.meta.env.PROD) this.renderer.forceContextLoss() // phones allow few contexts and free the memory late
  }
}

export function dispose(root: THREE.Object3D) {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh
    if (!mesh.isMesh) return
    mesh.geometry.dispose()
    for (const m of [mesh.material].flat()) {
      for (const value of Object.values(m)) if (value instanceof THREE.Texture) value.dispose()
      m.dispose()
    }
  })
}
