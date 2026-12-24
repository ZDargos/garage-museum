import * as THREE from 'three'
import { bakedMap, gltf, PROFILE, type Quality } from './scene'
import { CarShadow } from './shadow'
import type { Machine } from './driver'
import { BUS, COUNT, FEET, GAPS, lamp, RAMP, type Course, type Game, type Stunt, type V3 } from './stunt'

const base = import.meta.env.BASE_URL + 'sky/'
const PI = Math.PI

/** The mood of each game. Where the suns stand must match scripts/skies.mjs, which paints the skies. */
const MOOD = {
  jump: { sky: 'night', sun: [-0.4841, 0.4067, 0.7747], light: [0.55, 0.7, 1.0], power: 1.5, gain: 1.0, around: 1.5, clouds: [0.17, 0.2, 0.26], shade: [0.045, 0.056, 0.08], expose: 1.75 },
  bridge: { sky: 'day', sun: [0.4624, 0.6947, -0.551], light: [1.0, 0.94, 0.84], power: 4.4, gain: 0.9, around: 0.95, clouds: [1.35, 1.3, 1.22], shade: [0.36, 0.44, 0.56], expose: 1.05 },
  loop: { sky: 'dusk', sun: [0.4995, 0.0454, 0.8651], light: [1.0, 0.56, 0.28], power: 3.6, gain: 0.5, around: 0.72, clouds: [1.0, 0.5, 0.25], shade: [0.25, 0.15, 0.17], expose: 1.75 },
} as const

/** Reads the painted sky in a direction; the rows are denser towards the horizon. */
const SKY = `
  uniform sampler2D tSky; uniform float gain;
  vec3 skyAt(vec3 d, float blur) {
    float e = abs(asin(clamp(d.y, -1.0, 1.0))) / ${(PI / 2).toFixed(6)};
    float w = (sqrt(0.1225 + 2.6 * e) - 0.35) / 1.3;
    vec2 uv = vec2(atan(d.z, d.x) / ${(2 * PI).toFixed(6)} + 0.5, 0.5 - sign(d.y) * w * 0.5);
    vec3 c = textureLod(tSky, uv, blur).rgb; return c * c * 8.0 * gain;
  }`
/** Air between the eye and a thing, and the vehicle's shadows; the shadow comes from CarShadow, the soft patch below from its garage. */
const WORLD = `
  varying vec3 vWorld;
  uniform vec3 sun, light; uniform float around;
  uniform sampler2D tShade, tPatch; uniform mat4 toCar; uniform vec4 shadeAt; uniform vec3 beam, beamAt; uniform float lamps, off;
  vec3 air(vec3 c) { vec3 way = vWorld - cameraPosition; float far = length(way); return mix(c, skyAt(normalize(vec3(way.x, max(way.y, 0.0) + far * 0.01, way.z)), 5.0), 1.0 - exp(-far * 0.00042)); }
  // red: how much of the sun is left; green: how much of the light from all round
  vec2 shaded() {
    vec3 q = (toCar * vec4(vWorld, 1.0)).xyz;
    if (abs(q.y) > 2.2 || dot(q.xz, q.xz) > 160.0) return vec2(1.0);
    vec2 uv = (q.xz - shadeAt.xy) / (2.0 * shadeAt.z) + 0.5;
    float s = 0.0;
    if (uv.x > 0.0 && uv.x < 1.0 && uv.y > 0.0 && uv.y < 1.0) {
      vec2 near = textureLod(tShade, uv, 4.0).rg;
      if (near.r > 0.002) {
        float height = 3.0 * (1.0 - near.g / near.r) + off * 0.5, spread = (0.02 + 0.055 * height) / (2.0 * shadeAt.z), level = max(0.0, log2(spread * 460.0));
        for (int i = 0; i < 12; i++) { float a = float(i) * 2.39996, r = sqrt((float(i) + 0.5) / 12.0); s += textureLod(tShade, uv + vec2(cos(a), sin(a)) * r * spread, level).r; }
        s /= 12.0;
      }
    }
    vec2 p = q.xz / 8.0 + 0.5;
    float under = p.x > 0.0 && p.x < 1.0 && p.y > 0.0 && p.y < 1.0 ? textureLod(tPatch, p, off * 1.5).r : 1.0;
    return vec2(1.0 - s * 0.93 / (1.0 + off * 0.10), mix(1.0, under, 1.0 / (1.0 + off * 1.6)));
  }
  // what the headlamps throw ahead
  vec3 glow(vec3 n) {
    vec3 to = vWorld - beamAt; float far = length(to); to /= far;
    float cone = smoothstep(0.80, 0.985, dot(to, beam)) * step(0.0, dot(to, beam));
    return vec3(1.0, 0.92, 0.78) * lamps * cone * (0.22 + 0.78 * max(dot(n, -to), 0.0) * 5.0) * 16.0 / (14.0 + far * far * 0.055);
  }`
const OUT = '\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n'

function board(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void) {
  const c = document.createElement('canvas')
  ;[c.width, c.height] = [w, h]
  draw(c.getContext('2d')!)
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.SRGBColorSpace
  t.anisotropy = 8
  return t
}
const FONT = '800 %px "Sofia Sans Extra Condensed Variable", "Arial Narrow", sans-serif'
const letters = (g: CanvasRenderingContext2D, text: string, x: number, y: number, size: number, colour: string) => {
  g.font = FONT.replace('%', String(size))
  g.fillStyle = colour
  g.textAlign = 'center'
  g.textBaseline = 'middle'
  g.fillText(text, x, y)
}

/** A sky with a course in it, and all that belongs to one of the three games. */
export class Arena {
  private around?: { texture: THREE.Texture; dispose(): void } // what the surroundings reflect
  scene = new THREE.Scene()
  camera = new THREE.PerspectiveCamera(40, 2, 0.3, 6000)
  shadow: CarShadow
  uniforms: Record<string, THREE.IUniform>
  private game: Game
  private course: Course
  private mood: (typeof MOOD)[Game]
  get exposure() {
    return this.mood.expose
  }
  private made: { dispose(): void }[] = []
  private first?: number // from here on it holds the record lines
  private lamp = new THREE.DirectionalLight()
  private sunny = new THREE.Vector3() // where the shadow falls from
  private buses?: THREE.InstancedMesh
  private marks = new THREE.Group()
  private sparks: Sparks
  private time = { value: 0 }
  private lights: THREE.Mesh<THREE.CircleGeometry, THREE.MeshBasicMaterial>[] = []

  constructor(game: Game, course: Course) {
    this.game = game
    this.course = course
    this.mood = MOOD[game]
    const { sun, light, power, gain, around } = this.mood
    this.shadow = new CarShadow(this.sunny, new THREE.Color(0, 0, 0))
    this.uniforms = {
      tSky: { value: null }, gain: { value: gain }, sun: { value: new THREE.Vector3(...sun) }, light: { value: new THREE.Color(...light).multiplyScalar(power) }, around: { value: around },
      tShade: { value: this.shadow.picture }, tPatch: { value: null }, toCar: { value: new THREE.Matrix4() }, shadeAt: { value: new THREE.Vector4(0, 0, 1, 0) }, off: { value: 0 },
      beam: { value: new THREE.Vector3(0, 0, 1) }, beamAt: { value: new THREE.Vector3() }, lamps: { value: 0 }, time: this.time, front: { value: -1e4 },
    }
    this.lamp.color.setRGB(...(light as unknown as V3))
    this.lamp.intensity = power * (game === 'jump' ? 0.9 : 0.8)
    this.sparks = new Sparks()
  }

  private keep<T extends { dispose(): void }>(...things: T[]) {
    this.made.push(...things)
    return things[0]
  }

  async load(renderer: THREE.WebGLRenderer, quality: Quality) {
    const [sky, puffs, grain, bus] = await Promise.all([
      bakedMap(`${base}${this.mood.sky}.webp`),
      bakedMap(`${base}puffs.webp`),
      bakedMap(`${import.meta.env.BASE_URL}track/asphalt.webp`),
      this.game === 'jump' ? gltf.loadAsync(base + 'bus.glb') : undefined,
      document.fonts.load(FONT.replace('%', '40')),
    ])
    this.keep(sky, puffs, grain)
    sky.colorSpace = puffs.colorSpace = grain.colorSpace = THREE.NoColorSpace
    sky.wrapS = THREE.RepeatWrapping
    grain.wrapS = grain.wrapT = THREE.RepeatWrapping
    grain.anisotropy = PROFILE[quality].aniso
    this.uniforms.tSky.value = sky
    this.uniforms.tGrain = { value: grain }

    this.scene.add(this.dome(), this.deck(), this.pads(), this.puffs(puffs, quality), this.marks, this.sparks.mesh, this.lamp, this.lamp.target)
    if (bus) this.scene.add(this.fleet(bus.scene.children[0] as THREE.Mesh))
    this.start()
    if (this.game === 'bridge') this.gates()
    if (this.game === 'loop') this.rings()

    // what the paint reflects
    const around = new THREE.Scene()
    around.add(this.dome(true))
    const pmrem = new THREE.PMREMGenerator(renderer)
    this.around = pmrem.fromScene(around, 0, 0.1, 100, { size: 512 } as never)
    this.scene.environment = this.around.texture
    this.scene.environmentIntensity = this.game === 'jump' ? 3.2 : 1
    pmrem.dispose()
    for (const t of [sky, puffs, grain]) renderer.initTexture(t)
    await renderer.compileAsync(this.scene, this.camera)
  }

  private dome(mirror = false) {
    const m = new THREE.Mesh(
      this.keep(new THREE.SphereGeometry(10, 32, 16)),
      this.keep(new THREE.ShaderMaterial({
        uniforms: this.uniforms,
        vertexShader: 'varying vec3 vWay; void main() { vWay = position; vec4 p = projectionMatrix * viewMatrix * vec4(position + cameraPosition, 1.0); gl_Position = p.xyww; }',
        fragmentShader: `varying vec3 vWay; ${SKY} void main() { vec3 c = skyAt(normalize(vWay), ${mirror ? '1.0' : '0.0'});
          ${mirror ? 'c = min(c, vec3(9.0));' : 'c += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 190.0;'}
          gl_FragColor = vec4(c, 1.0); ${mirror ? '' : OUT} }`,
        side: THREE.BackSide, depthWrite: false,
      })),
    )
    m.frustumCulled = false
    m.renderOrder = -2
    return m
  }

  /** The course itself: a deck of panels, with glowing edges. Its pieces are separate, so that those of the bridge can fall. */
  private deck() {
    const { course: c, game } = this
    const long = game === 'loop' ? 2 : 4
    const rail = game === 'loop'
    // the section, from the left edge to the right and back below: across (of half the width), up, normal, kind (0 deck, 1 rail, 2 side, 3 underside)
    const H = rail ? 0.62 : 0.16
    const deep = rail ? 0.5 : 1.5
    const lip = rail ? 0.34 : 0.42
    type P = [out: number, up: number, nx: number, ny: number, kind: number]
    const half: [P, P][] = [
      [[-lip, 0, 0, 1, 0], [0, 0, 0, 1, 0]], // stands for the deck, see below
      [[-lip, 0, -1, 0.25, 1], [-lip * 0.72, H, -0.5, 1, 1]],
      [[-lip * 0.72, H, -0.3, 1, 1], [-lip * 0.1, H, 0.3, 1, 1]],
      [[-lip * 0.1, H, 0.8, 0.6, 1], [0.04, H * 0.6, 1, 0, 1]],
      [[0.04, H * 0.6, 1, 0, 2], [0, -deep * 0.45, 1, 0, 2]],
      [[0, -deep * 0.45, 0.8, -0.6, 2], [-1.6, -deep, 0.4, -0.9, 2]],
    ]
    const pos: number[] = []
    const nor: number[] = []
    const uv: number[] = [] // metres to the left and along
    const at: number[] = [] // the panel's middle along, half the width, kind
    const idx: number[] = []
    const v3 = new THREE.Vector3()
    const point = (s: number, x: number, y: number, nx: number, ny: number, kind: number, mid: number) => {
      const { p, u, l } = c.frame(s)
      const i = Math.min(c.length, Math.max(0, Math.floor(s)))
      v3.set(...p).addScaledVector(new THREE.Vector3(...l), x).addScaledVector(new THREE.Vector3(...u), y)
      pos.push(v3.x, v3.y, v3.z)
      v3.set(0, 0, 0).addScaledVector(new THREE.Vector3(...l), nx).addScaledVector(new THREE.Vector3(...u), ny).normalize()
      nor.push(v3.x, v3.y, v3.z)
      uv.push(x, s)
      at.push(mid, c.half[i], kind)
      return pos.length / 3 - 1
    }
    const quad = (a: number, b: number, d: number, e: number) => idx.push(a, d, b, b, d, e)
    let s = 0
    while (s < c.length) {
      if (!c.solid[s]) {
        s++
        continue
      }
      let e = s
      while (e < c.length && c.solid[e]) e++
      if (e < c.length) e -= 1 // the last sample before a gap is its edge
      const stop = game === 'jump' && s < c.marks[0] ? c.marks[0] - 0.02 : e
      const n = Math.max(1, Math.round((stop - s) / long))
      for (let k = 0; k < n; k++) {
        const [a, b] = [s + ((stop - s) * k) / n, s + ((stop - s) * (k + 1)) / n - (game === 'bridge' ? 0.05 : 0)]
        const mid = (a + b) / 2
        const wide = (q: number) => c.half[Math.min(c.length, Math.floor(q))]
        const [ha, hb] = [wide(a), wide(b)]
        quad(point(a, ha - lip, 0, 0, 1, 0, mid), point(a, -ha + lip, 0, 0, 1, 0, mid), point(b, hb - lip, 0, 0, 1, 0, mid), point(b, -hb + lip, 0, 0, 1, 0, mid))
        for (const sx of [1, -1])
          for (const [[x0, y0, nx0, ny0, kind], [x1, y1, nx1, ny1]] of half.slice(1)) {
            const q = [point(a, sx * (ha + x0), y0, sx * nx0, ny0, kind, mid), point(a, sx * (ha + x1), y1, sx * nx1, ny1, kind, mid), point(b, sx * (hb + x0), y0, sx * nx0, ny0, kind, mid), point(b, sx * (hb + x1), y1, sx * nx1, ny1, kind, mid)]
            if (sx > 0) quad(q[1], q[0], q[3], q[2])
            else quad(q[0], q[1], q[2], q[3])
          }
        quad(point(a, -ha + 1.6, -deep, 0, -1, 3, mid), point(a, ha - 1.6, -deep, 0, -1, 3, mid), point(b, -hb + 1.6, -deep, 0, -1, 3, mid), point(b, hb - 1.6, -deep, 0, -1, 3, mid))
        // the faces between two panels show at the ends, and once they fall
        const ends = game === 'bridge' ? [a, b] : [...(k ? [] : [a]), ...(k === n - 1 ? [b] : [])]
        for (const q of ends) {
          const h = q === a ? ha : hb
          const f = [[h, 0], [-h, 0], [h, -deep * 0.45], [-h, -deep * 0.45], [h - 1.6, -deep], [-h + 1.6, -deep]].map(([x, y]) => point(q, x, y, 0, 0.2, 4, mid))
          if (q === a) {
            quad(f[1], f[0], f[3], f[2])
            quad(f[3], f[2], f[5], f[4])
          } else {
            quad(f[0], f[1], f[2], f[3])
            quad(f[2], f[3], f[4], f[5])
          }
        }
      }
      // the strip beyond the ramp begins where the ramp ends
      s = stop < e ? c.marks[0] + 1 : e + 1
    }
    const g = this.keep(new THREE.BufferGeometry())
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
    g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3))
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
    g.setAttribute('panel', new THREE.Float32BufferAttribute(at, 3))
    g.setIndex(idx)
    const look = {
      jump: { base: 'vec3(0.052, 0.056, 0.066)', edge: 'vec3(0.05, 0.62, 1.0)', side: 'vec3(0.06, 0.066, 0.08)', shine: 0.5 },
      bridge: { base: 'vec3(0.125, 0.15, 0.185)', edge: 'vec3(1.0, 0.30, 0.06)', side: 'vec3(0.16, 0.19, 0.24)', shine: 0.4 },
      loop: { base: 'vec3(1.0, 0.27, 0.025)', edge: 'vec3(1.0, 0.42, 0.10)', side: 'vec3(0.10, 0.13, 0.34)', shine: 0.75 },
    }[game]
    const top = {
      // asphalt with a painted middle line, arrows up the ramp and marks every hundred feet beyond it
      jump: `float grainy = texture2D(tGrain, vRoad / 2.6).g; c = base * (0.45 + 6.0 * grainy) * (0.85 + 0.8 * texture2D(tGrain, vRoad / 31.0).g);
        float past = vRoad.y - ${c.marks[0].toFixed(1)}, ramp = step(-${RAMP.long.toFixed(1)}, past) * step(past, 0.0);
        float dash = band(vRoad.x, 0.09, w.x) * smoothstep(0.0, 0.02, sin(vRoad.y * ${((2 * PI) / 12).toFixed(5)})) * step(past, -${RAMP.long.toFixed(1)});
        float lane = max(band(abs(vRoad.x) - vHalf + 0.9, 0.08, w.x), dash);
        c = mix(c, vec3(0.75) * (0.75 + grainy * 2.0), lane * step(past, 0.5));
        // ribs and arrows on the ramp
        c = mix(c, vec3(0.30, 0.31, 0.33) * (0.8 + 0.4 * step(0.5, fract(vRoad.y / 0.5))), ramp);
        float arrow = step(fract((vRoad.y - abs(vRoad.x) * 0.9 - time * 9.0) / 6.0), 0.38) * step(abs(vRoad.x), vHalf - 1.2) * ramp;
        light_ += vec3(1.0, 0.34, 0.03) * arrow * 2.4;
        float rail = smoothstep(0.55, 0.0, abs(vHalf - 0.5 - abs(vRoad.x)));
        light_ += edge * rail * 0.30;
        float ft = past * ${FEET}, hundred = band(fract(ft / 100.0 + 0.5) - 0.5, 0.004, fwidth(ft) / 100.0) * step(20.0, ft);
        float half_ = band(fract(ft / 50.0 + 0.5) - 0.5, 0.004, fwidth(ft) / 50.0) * step(20.0, ft) * step(vHalf - 3.0, abs(vRoad.x));
        light_ += vec3(0.25, 0.75, 1.0) * max(hundred, half_ * 0.6) * 0.9;`,
      // big pale panels with a worn orange edge and black chevrons before every gap
      bridge: `float g1 = texture2D(tGrain, vRoad / 3.7).g, g2 = texture2D(tGrain, vRoad / 27.0).g; c = base * (0.80 + 0.9 * g1 + 1.4 * g2) * (0.94 + 0.12 * hash(vMid));
        vec2 tile = vec2(vRoad.x, vRoad.y - vMid); float seam = max(band(abs(tile.y) - 1.92, 0.05, w.y), band(fract(tile.x / 3.4 + 0.5) - 0.5, 0.012, w.x / 3.4)); c *= 1.0 - 0.55 * seam;
        float stripe = step(abs(abs(vRoad.x) - vHalf + 0.95), 0.32); c = mix(c, vec3(0.95, 0.27, 0.03) * (0.75 + g1 * 1.6), stripe * (0.88 - 1.5 * g2));
        float left = nextGap(vRoad.y); float warn = smoothstep(34.0, 30.0, left) * step(0.0, left);
        float v = step(0.5, fract((left - abs(vRoad.x) * 0.8) / 7.0)); c = mix(c, mix(vec3(0.03), vec3(0.95, 0.60, 0.02), v), warn * step(abs(vRoad.x), vHalf - 1.35) * 0.92);`,
      // glossy orange plastic with a groove down the middle
      loop: `c = base * (0.93 + 0.14 * smoothstep(0.2, 0.8, sin(vRoad.x * 1.6) * 0.5 + 0.5)); c *= 1.0 - 0.35 * max(band(abs(vRoad.x) - 1.5, 0.05, w.x), band(abs(vRoad.x) - 3.4, 0.05, w.x));
        float joint = band(fract(vRoad.y / 24.0) - 0.5, 0.004, w.y / 24.0); c *= 1.0 - 0.6 * joint;
        float arrows = step(fract((vRoad.y - abs(vRoad.x) * 0.8) / 24.0), 0.045) * step(abs(vRoad.x), 1.25); c = mix(c, vec3(0.93, 0.90, 0.84), arrows * 0.9);
        float goal = band(vRoad.y - ${(c.marks.at(-1) ?? 0).toFixed(1)}, 1.6, w.y); vec2 sq = floor(vRoad / 0.8); c = mix(c, vec3(0.85) * mod(sq.x + sq.y, 2.0) + 0.03, goal);`,
    }[game]
    const edges = GAPS.map((_, k) => (game === 'bridge' ? c.marks[k] : 0))
    const m = this.keep(new THREE.ShaderMaterial({
      uniforms: { ...this.uniforms, gaps: { value: edges } },
      vertexShader: `attribute vec3 panel; varying vec2 vRoad; varying float vHalf, vKind, vMid; varying vec3 vN, vWorld; uniform float front;
        vec3 spin(vec3 v, vec3 k, float a) { return v * cos(a) + cross(k, v) * sin(a) + k * dot(k, v) * (1.0 - cos(a)); }
        void main() {
          vRoad = uv; vHalf = panel.y; vKind = panel.z; vMid = panel.x; vec3 p = position, n = normal;
          ${game === 'bridge'
            ? `float late = (front - panel.x) / 20.0, shiver = smoothstep(-0.7, 0.0, late);
          if (shiver > 0.0) {
            // the bridge runs straight along z, so the middle of a panel is easily found
            float t = max(late, 0.0), r1 = fract(sin(panel.x * 12.9898) * 43758.5), r2 = fract(sin(panel.x * 78.233) * 43758.5);
            vec3 k = normalize(vec3(r1 - 0.5, (r2 - 0.5) * 0.4, 0.35)), centre = vec3(p.x - uv.x, p.y, p.z - uv.y + panel.x);
            p = spin(p - centre, k, (r1 - 0.5) * 1.9 * t * t + shiver * 0.012 * sin(late * 60.0 + r2 * 9.0)) + centre; n = spin(n, k, (r1 - 0.5) * 1.9 * t * t);
            p.y -= 5.5 * t * t * (0.8 + 0.5 * r2);
          }`
            : ''}
          vN = n; vWorld = p; gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0); }`,
      fragmentShader: `uniform sampler2D tGrain; uniform float time; uniform float gaps[${GAPS.length}]; varying vec2 vRoad; varying float vHalf, vKind, vMid; varying vec3 vN; ${SKY} ${WORLD}
        const vec3 base = ${look.base}, edge = ${look.edge};
        float band(float v, float half_, float soft) { soft = max(soft, 1e-4); return clamp(min(1.0, half_ / soft * 1.5) * (1.0 - smoothstep(half_ - soft * 0.5, half_ + soft, abs(v))), 0.0, 1.0); }
        float hash(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
        float nextGap(float s) { float d = 1e4; for (int i = 0; i < ${GAPS.length}; i++) { float e = gaps[i] - s; if (e > 0.0) { d = e; break; } } return d; }
        void main() {
          vec3 n = normalize(vN), v = normalize(cameraPosition - vWorld), c = base, light_ = vec3(0.0); vec2 w = fwidth(vRoad); float gloss = ${look.shine.toFixed(2)};
          if (vKind < 0.5) { ${top} }
          else if (vKind < 1.5) { ${rail
            ? 'c = base * 0.95;'
            : `c = ${look.side} * 1.5; light_ += edge * ${game === 'jump' ? '3.2 * (0.55 + 0.45 * smoothstep(0.2, 0.0, abs(fract(vRoad.y / 24.0 - time * 1.6) - 0.5) - 0.3))' : '0.25'}; ${game === 'bridge' ? 'c = edge * 0.8;' : ''}`} }
          else {
            float rib = band(fract(vRoad.y / 4.0) - 0.5, 0.03, w.y / 4.0); c = ${look.side} * (vKind > 2.5 ? 0.75 : 1.0) * (1.0 - 0.35 * rib); gloss *= 0.6;
            ${game === 'jump' ? 'light_ += edge * (vKind > 2.5 ? 1.0 : 0.0) * band(abs(vRoad.x) - 3.0, 0.16, w.x) * 2.2;' : ''}
            ${game === 'loop' ? 'if (vKind < 2.5) c = mix(c, base * 0.7, 0.75);' : ''}
          }
          vec2 s = vKind < 1.5 ? shaded() : vec2(1.0);
          float face = max(dot(n, sun), 0.0);
          vec3 amb = skyAt(normalize(n + vec3(0.0, 0.12, 0.0)), 8.0) * around;
          vec3 col = c * (light * face * s.r * 0.32 + amb * s.g + glow(n) * ${game === 'jump' ? '1.0' : '0.12'}) + light_ * mix(0.35, 1.0, s.g);
          float fres = 0.03 + 0.97 * pow(1.0 - max(dot(n, v), 0.0), 5.0); vec3 r = reflect(-v, n);
          vec3 h = normalize(v + sun);
          col += (skyAt(r, ${rail ? '3.2' : '4.6'}) * fres * gloss * s.g + light * pow(max(dot(n, h), 0.0), ${rail ? '260.0' : '70.0'}) * (0.05 + fres) * gloss * s.r * step(0.001, face) * ${rail ? '2.2' : '0.7'});
          gl_FragColor = vec4(air(col), 1.0); ${OUT}
        }`,
      side: THREE.DoubleSide,
    }))
    const mesh = new THREE.Mesh(g, m)
    mesh.frustumCulled = false
    return mesh
  }

  /** A flat strip that follows the course, a little above it. */
  private strip(from: number, long: number, d: number, half: number, lift = 0.03) {
    const g = this.keep(new THREE.PlaneGeometry(2, 1, 1, Math.max(2, Math.ceil(long / 1.5))))
    const [p, t] = [g.attributes.position, g.attributes.uv]
    const v = new THREE.Vector3()
    for (let i = 0; i < p.count; i++) {
      const [x, k] = [p.getX(i), t.getY(i)]
      const f = this.course.frame(from + k * long)
      v.set(...f.p).addScaledVector(new THREE.Vector3(...f.l), d - x * half).addScaledVector(new THREE.Vector3(...f.u), lift)
      p.setXYZ(i, v.x, v.y, v.z)
    }
    return g
  }

  /** Chevrons that run forward and push whatever drives over them. */
  private pads() {
    const all = new THREE.Group()
    const m = this.keep(new THREE.ShaderMaterial({
      uniforms: this.uniforms,
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0); }',
      fragmentShader: `uniform float time; varying vec2 vUv; void main() {
          vec2 p = vec2(abs(vUv.x - 0.5) * 2.0, vUv.y);
          float q = fract((p.y * 3.0 - time * 2.6) + p.x * 0.55), chevron = smoothstep(0.0, 0.06, q) * smoothstep(0.56, 0.5, q), rim = smoothstep(0.93, 0.97, p.x);
          vec3 c = mix(vec3(0.0, 0.02, 0.05), vec3(0.06, 0.85, 1.0) * 3.0, max(chevron * step(p.x, 0.86), rim));
          gl_FragColor = vec4(c, 0.94); ${OUT} }`,
      transparent: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8, side: THREE.DoubleSide,
    }))
    for (const { s, d, half, long } of this.course.pads) all.add(new THREE.Mesh(this.strip(s, long, d, half), m))
    return all
  }

  /** Single clouds beside and below the course; passing them shows how fast one is. */
  private puffs(sheet: THREE.Texture, quality: Quality) {
    const { course: c, game, mood } = this
    let seed = 7
    const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647)
    const place: number[] = []
    const kind: number[] = []
    const n = quality === 'high' ? (game === 'bridge' ? 150 : 90) : 45
    for (let i = 0; i < n; i++) {
      const s = random() * c.length
      const { p } = c.frame(s)
      const side = random() < 0.5 ? -1 : 1
      const size = 26 + 46 * random()
      const far = size * 0.75 + 16 + random() * 130
      const a = random() * 2 * PI
      // round about in the loops, to the sides elsewhere; never on the course itself
      const at = game === 'loop' ? [p[0] + Math.cos(a) * far * 1.6, c.lowest - 16 - random() * 46, p[2] + Math.sin(a) * far * 1.6] : [p[0] + side * far, p[1] - 10 - size * 0.3 - random() * 26, p[2]]
      place.push(at[0], at[1], at[2], size)
      kind.push(Math.floor(random() * 8), random() < 0.5 ? -1 : 1)
    }
    const g = this.keep(new THREE.InstancedBufferGeometry())
    g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -0.5, 0, 1, -0.5, 0, 1, 0.5, 0, -1, 0.5, 0], 3))
    g.setIndex([0, 1, 2, 0, 2, 3])
    g.setAttribute('place', new THREE.InstancedBufferAttribute(new Float32Array(place), 4))
    g.setAttribute('kind', new THREE.InstancedBufferAttribute(new Float32Array(kind), 2))
    const m = this.keep(new THREE.ShaderMaterial({
      uniforms: { ...this.uniforms, tPuff: { value: sheet }, bright: { value: new THREE.Color(...mood.clouds) }, dark: { value: new THREE.Color(...mood.shade) } },
      vertexShader: `attribute vec4 place; attribute vec2 kind; varying vec2 vUv; varying vec3 vWorld; varying float vNear; void main() {
          vec3 to = normalize(cameraPosition - place.xyz), r = normalize(cross(vec3(0.0, 1.0, 0.0), to)), u = cross(to, r);
          vWorld = place.xyz + (r * position.x * kind.y + u * position.y * 1.28) * place.w * 0.78;
          vUv = vec2((mod(kind.x, 4.0) + position.x * 0.5 + 0.5) / 4.0, (floor(kind.x / 4.0) + 0.5 - position.y) / 2.0);
          vNear = smoothstep(place.w * 0.5, place.w * 1.3, distance(cameraPosition, place.xyz));
          gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0); }`,
      fragmentShader: `uniform sampler2D tPuff; uniform vec3 bright, dark; varying vec2 vUv; varying vec3 vWorld; varying float vNear; ${SKY} void main() {
          vec4 t = texture2D(tPuff, vUv); vec3 way = vWorld - cameraPosition; float far = length(way);
          vec3 c = bright * t.r * t.r * 1.1 + dark * (0.35 + 0.65 * t.g);
          c = mix(c, skyAt(normalize(vec3(way.x, abs(way.y) * 0.3, way.z)), 5.0), 1.0 - exp(-far * 0.0007));
          gl_FragColor = vec4(c, t.a * vNear * smoothstep(1500.0, 900.0, far)); ${OUT} }`,
      transparent: true, depthWrite: false, side: THREE.DoubleSide,
    }))
    const mesh = new THREE.Mesh(g, m)
    mesh.frustumCulled = false
    mesh.renderOrder = -1
    return mesh
  }

  /** The buses, side by side beyond the ramp. */
  private fleet(bus: THREE.Mesh) {
    const shape = this.keep(bus.geometry)
    bus.updateWorldMatrix(true, false)
    const m = this.keep(new THREE.ShaderMaterial({
      uniforms: this.uniforms,
      vertexColors: true,
      vertexShader: `varying vec3 vN, vColour, vWorld; varying float vGlass; void main() {
          vN = mat3(instanceMatrix) * normal; vColour = color.rgb; vGlass = uv.x; vWorld = (instanceMatrix * vec4(position, 1.0)).xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0); }`,
      fragmentShader: `varying vec3 vN, vColour; varying float vGlass; ${SKY} ${WORLD} void main() {
          vec3 n = normalize(vN), v = normalize(cameraPosition - vWorld); vec2 s = n.y > 0.5 ? shaded() : vec2(1.0);
          // red in the corners says what a surface is made of, see blender/bus.py
          float glow_ = step(0.75, vGlass), glass = step(0.25, vGlass) * (1.0 - glow_);
          vec3 amb = skyAt(normalize(n + vec3(0.0, 0.25, 0.0)), 8.0) * around * 1.5;
          float strip = smoothstep(9.5, 7.0, abs(vWorld.x)) * max(0.0, 0.3 + n.y * 0.7) * 0.13 + smoothstep(3.4, 0.0, vWorld.y) * 0.10; // the edge lights of the strip reach them
          vec3 col = vColour * (light * max(dot(n, sun), 0.0) * 0.32 * s.r + amb * s.g + vec3(0.35, 0.7, 1.0) * strip + glow(n)) + vColour * glow_ * 6.0;
          float fres = 0.04 + 0.96 * pow(1.0 - max(dot(n, v), 0.0), 5.0); col += skyAt(reflect(-v, n), glass > 0.5 ? 1.0 : 4.0) * fres * (0.55 + glass * 0.9) * s.g;
          gl_FragColor = vec4(air(col), 1.0); ${OUT} }`,
    }))
    const all = (this.buses = new THREE.InstancedMesh(shape, m, 170))
    const from = this.course.marks[0] + BUS.from
    const [x, , z] = this.course.p[this.course.marks[0]]
    const q = new THREE.Matrix4()
    for (let i = 0; i < all.count; i++) all.setMatrixAt(i, q.makeRotationY(i % 2 ? PI / 2 : -PI / 2).setPosition(x, 0, z + (from - this.course.marks[0]) + (i + 0.5) * BUS.every).multiply(bus.matrixWorld))
    all.frustumCulled = false
    return all
  }

  /** The lamps that count down, on a gantry ahead of the start. */
  private start() {
    const { p, t, u, l } = this.course.frame(this.course.start + 19)
    const g = new THREE.Group()
    g.matrixAutoUpdate = false
    g.matrix.makeBasis(new THREE.Vector3(...l), new THREE.Vector3(...u), new THREE.Vector3(...t)).setPosition(...p)
    const half = this.course.half[Math.round(this.course.start + 19)]
    const metal = this.keep(new THREE.MeshStandardMaterial({ color: 0x24272b, metalness: 0.6, roughness: 0.45 }))
    const box = (w: number, h: number, d: number, x: number, y: number) => {
      const m = new THREE.Mesh(this.keep(new THREE.BoxGeometry(w, h, d)), metal)
      m.position.set(x, y, 0)
      g.add(m)
    }
    for (const x of [-half + 0.1, half - 0.1]) box(0.4, 6.6, 0.4, x, 3.3)
    box(half * 2 + 0.4, 0.5, 0.4, 0, 6.4)
    box(6.1, 2.1, 0.5, 0, 6.4)
    const round = this.keep(new THREE.CircleGeometry(0.76, 40))
    for (let i = 0; i < 3; i++) {
      const m = new THREE.Mesh(round, this.keep(new THREE.MeshBasicMaterial({ toneMapped: false })))
      m.position.set((1 - i) * 1.9, 6.4, -0.27)
      m.rotation.y = PI
      this.lights.push(m)
      g.add(m)
    }
    const soft = this.keep(board(128, 128, (c) => {
      const fade = c.createRadialGradient(64, 64, 14, 64, 64, 64)
      fade.addColorStop(0, 'rgba(255,255,255,0.75)')
      fade.addColorStop(0.4, 'rgba(255,255,255,0.2)')
      fade.addColorStop(1, 'rgba(255,255,255,0)')
      c.fillStyle = fade
      c.fillRect(0, 0, 128, 128)
    }))
    this.glow = new THREE.Mesh(this.keep(new THREE.PlaneGeometry(5.6, 5.6)), this.keep(new THREE.MeshBasicMaterial({ map: soft, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false })))
    this.glow.rotation.y = PI
    g.add(this.glow)
    this.scene.add(g)
  }
  private glow!: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>
  /** Seconds until the start, negative before it: red, yellow, green. */
  private countdown(clock: number) {
    const lit = lamp(clock)
    this.lights.forEach((m, i) => m.material.color.set((i === lit ? [0xff1c0c, 0xffc400, 0x2bff5a] : [0x2b0705, 0x2a2004, 0x05260d])[i]))
    this.glow.visible = lit >= 0
    if (lit < 0) return
    this.glow.material.color.copy(this.lights[lit].material.color)
    this.glow.position.set((1 - lit) * 1.9, 6.4, -0.3)
  }

  private sign(text: string, small: string, w: number, h: number, colour: string) {
    const t = this.keep(board(512, 256, (g) => {
      g.fillStyle = 'rgba(8,10,14,0.86)'
      g.fillRect(0, 0, 512, 256)
      g.fillStyle = colour
      g.fillRect(0, 0, 512, 12)
      letters(g, text, 256, small ? 112 : 140, 176, '#f4f4f0')
      if (small) letters(g, small, 256, 212, 58, colour)
    }))
    const m = new THREE.Mesh(this.keep(new THREE.PlaneGeometry(w, h)), this.keep(new THREE.MeshBasicMaterial({ map: t, transparent: true, side: THREE.DoubleSide, toneMapped: false })))
    m.rotation.y = PI
    return m
  }

  /** On the bridge every gap says its number and how wide it is. */
  private gates() {
    const { course: c } = this
    const metal = this.keep(new THREE.MeshStandardMaterial({ color: 0xd9dde0, metalness: 0.3, roughness: 0.5 }))
    const post = this.keep(new THREE.BoxGeometry(0.28, 5.4, 0.28))
    const bar = this.keep(new THREE.BoxGeometry(1, 0.28, 0.28))
    GAPS.forEach(({ wide }, k) => {
      const s = c.marks[k] - 17
      const { p } = c.frame(s)
      const half = c.half[s]
      const g = new THREE.Group()
      g.position.set(...p)
      for (const x of [half - 0.2, 0.2 - half]) {
        const m = new THREE.Mesh(post, metal)
        m.position.set(x, 2.7, 0)
        g.add(m)
      }
      const top = new THREE.Mesh(bar, metal)
      top.scale.x = half * 2
      top.position.y = 5.4
      const face = this.sign(String(k + 1), `${Math.round(wide * FEET)} ft gap`, 5.2, 2.6, '#ff6a22')
      face.position.set(0, 6.9, -0.1)
      g.add(top, face)
      g.userData.s = s
      this.marks.add(g)
    })
  }

  /** In the loops a ring of light stands wherever time is taken. */
  private rings() {
    const { course: c } = this
    const round = this.keep(new THREE.TorusGeometry(8.2, 0.16, 10, 72))
    c.marks.forEach((s, k) => {
      const last = k === c.marks.length - 1
      const { p, t, u, l } = c.frame(s)
      const m = new THREE.Mesh(round, this.keep(new THREE.MeshBasicMaterial({ color: last ? new THREE.Color(4, 3.4, 2.2) : new THREE.Color(0.03, 0.6, 1.2) })))
      m.matrixAutoUpdate = false
      m.matrix.makeBasis(new THREE.Vector3(...l), new THREE.Vector3(...u), new THREE.Vector3(...t)).setPosition(p[0] + u[0] * 2.4, p[1] + u[1] * 2.4, p[2] + u[2] * 2.4)
      this.marks.add(m)
    })
  }

  /** Lines across the landing strip: the vehicle's own best jump, and the best of all. */
  records(list: { feet: number; name: string; colour: string }[]) {
    this.marks.clear()
    for (const old of this.made.splice(this.first ?? this.made.length)) old.dispose()
    this.first = this.made.length
    const from = this.course.marks[0]
    for (const { feet, name, colour } of list) {
      const s = from + feet / FEET
      const [x, y, z] = this.course.frame(s).p
      const g = new THREE.Group()
      g.position.set(x, y, z)
      const line = new THREE.Mesh(this.keep(new THREE.PlaneGeometry(22, 0.5).rotateX(-PI / 2)), this.keep(new THREE.MeshBasicMaterial({ color: new THREE.Color(colour).multiplyScalar(3) })))
      line.position.y = 0.04
      const t = this.keep(board(640, 200, (c) => {
        letters(c, `${feet} ft`, 320, 70, 118, '#ffffff')
        letters(c, name, 320, 162, 58, colour)
      }))
      for (const side of [-1, 1]) {
        const label = new THREE.Mesh(this.keep(new THREE.PlaneGeometry(6.4, 2)), this.keep(new THREE.MeshBasicMaterial({ map: t, transparent: true, side: THREE.DoubleSide, toneMapped: false })))
        label.position.set(side * 14.6, 4.6, 0)
        label.rotation.y = PI
        g.add(label)
      }
      g.add(line)
      this.marks.add(g)
    }
  }

  setRow(n: number) {
    if (this.buses) this.buses.count = Math.min(n, 170)
  }

  /** Before each picture: where the vehicle is decides about shadows, lamps, sparks and what falls. */
  update(renderer: THREE.WebGLRenderer, dt: number, stunt: Stunt, rig: THREE.Matrix4, box: THREE.Box3) {
    const u = this.uniforms
    this.time.value += dt
    this.countdown(stunt.clock)
    u.front.value = stunt.game === 'bridge' ? stunt.front : -1e4
    const { p, t, u: up } = stunt.ground
    const f = new THREE.Vector3(...stunt.f)
    const n = new THREE.Vector3(...up)
    // the ground below it, turned as the vehicle is
    f.addScaledVector(n, -f.dot(n))
    if (f.lengthSq() < 0.05) f.set(...t)
    f.normalize()
    const ground = new THREE.Matrix4().makeBasis(new THREE.Vector3().crossVectors(n, f), n, f).setPosition(...p)
    u.toCar.value.copy(ground).invert()
    u.off.value = Math.max(0, stunt.height)
    // from the sun, though never so low that the shadow runs off, nor from below in a loop
    const from = new THREE.Vector3(...(this.mood.sun as unknown as V3))
    this.sunny.copy(from).addScaledVector(n, Math.max(0, 0.9 - from.dot(n))).normalize()
    this.shadow.cast(renderer, this.scene, ground, new THREE.Vector3((box.min.x + box.max.x) / 2, (box.min.y + box.max.y) / 2, (box.min.z + box.max.z) / 2).applyMatrix4(rig), box.max.z - box.min.z, box.max.y - box.min.y)
    u.shadeAt.value.copy(this.shadow.area)
    u.beam.value.set(...stunt.f).addScaledVector(new THREE.Vector3(...stunt.u), -0.045).normalize()
    u.beamAt.value.set(0, 0.7, box.max.z).applyMatrix4(rig)
    u.lamps.value = 1
    this.lamp.target.position.set(...stunt.p)
    this.lamp.position.copy(this.lamp.target.position).addScaledVector(from, 20)
    for (const m of this.marks.children) if (m.userData.s !== undefined) m.visible = stunt.front < m.userData.s && Math.abs(m.userData.s - stunt.s) < 900
    this.sparks.update(dt)
  }

  // --- the camera
  private dir = new THREE.Vector3(0, 0, 1)
  private up = new THREE.Vector3(0, 1, 0)
  private aside = 0
  private back = 0
  private age = 0
  shake = 0
  /** For the next attempt. */
  reset() {
    this.aside = this.back = this.shake = this.age = 0
  }

  /** Behind the vehicle, round the loops with it; in a jump it swings out to the side and stays level. */
  chase(dt: number, stunt: Stunt, machine: Machine, aspect: number) {
    const { camera, dir, up, game } = this
    this.age += dt
    const { state, clock, result } = stunt
    const { t, u } = stunt.ground
    const [flying, over] = [state === 'air', state === 'wreck' || state === 'end' || (!!result && game !== 'loop')]
    const want = new THREE.Vector3(...t)
    if (flying && game !== 'bridge') want.set(stunt.v[0], stunt.v[1] * (game === 'jump' ? 0.3 : 0.8), stunt.v[2]).normalize()
    else if (state === 'road' || state === 'wait') want.lerp(new THREE.Vector3(...stunt.f), 0.45)
    if (!over) dir.lerp(want, clock < -3 ? 1 : 1 - Math.exp(-dt * (game === 'loop' ? 9 : 6))).normalize()
    up.lerp(game === 'loop' && !flying && state !== 'wreck' ? new THREE.Vector3(...u) : new THREE.Vector3(0, 1, 0), clock < -3 ? 1 : 1 - Math.exp(-dt * 7)).normalize()

    const e = THREE.MathUtils.smootherstep((clock + COUNT) / 1.6, 0, 1)
    const wait = 1 - THREE.MathUtils.smootherstep(clock / 1.6, 0, 1) // it stands further back until the start, so that the lights are in the picture
    const fast = Math.min(1, Math.abs(stunt.speed) / 90)
    const jumping = game === 'jump' && (flying || over)
    this.aside += ((jumping ? 0.62 : 0) - this.aside) * (1 - Math.exp(-dt * 1.6)) + (over ? dt * 0.12 : 0)
    this.back += ((jumping ? 5.5 : 0) - this.back) * (1 - Math.exp(-dt * 1.8))
    const near = THREE.MathUtils.lerp(26, (machine.bike ? 4.5 : machine.base > 3 ? 8.3 : 6.8) + 0.9 * fast + this.back + 6 * wait, e)
    const yaw = this.aside + 1.7 * (1 - e)
    const pitch = THREE.MathUtils.lerp(0.42, (jumping ? 0.13 : 0.19) - 0.15 * wait, e)
    const ahead = dir.clone().addScaledVector(up, -dir.dot(up)).normalize()
    const left = new THREE.Vector3().crossVectors(up, ahead)
    const aim = new THREE.Vector3(...stunt.p).addScaledVector(up, (machine.bike ? 0.85 : 0.8) + 2 * wait * e).addScaledVector(ahead, 0.8 * e)
    this.shake *= Math.exp(-dt * 5)
    const quiver = this.shake * 0.12 + stunt.boost * 0.012 + fast * fast * 0.007
    camera.position.copy(aim)
      .addScaledVector(ahead, -Math.cos(yaw) * Math.cos(pitch) * near)
      .addScaledVector(left, -Math.sin(yaw) * Math.cos(pitch) * near + Math.sin(this.age * 39) * quiver * 0.6)
      .addScaledVector(up, Math.sin(pitch) * near + Math.sin(this.age * 47) * quiver)
    camera.up.copy(up)
    camera.lookAt(aim)
    // wider on squarer screens, with speed, and wider still under nitro
    this.push += (stunt.boost - this.push) * (1 - Math.exp(-dt * 5))
    camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(18 + 9 * fast + 4 * this.push)) * Math.max(1, 1.9 / aspect)))
    camera.aspect = aspect
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()
  }
  private push = 0

  /** Sparks from below, or fireworks. */
  burst(at: V3, speed: V3, n: number, colour: string, wide = 5, long = 0.7) {
    this.sparks.add(at, speed, n, colour, wide, long)
  }

  dispose() {
    for (const m of this.made) m.dispose()
    this.buses?.dispose()
    this.around?.dispose() // the texture alone would leave its buffers behind
    this.shadow.dispose()
    this.sparks.dispose()
  }
}

/** Blue fire from the exhausts while nitro pushes. */
export class Flames {
  group = new THREE.Group()
  private shape = new THREE.ConeGeometry(0.075, 1, 14, 6, true).translate(0, 0.5, 0).rotateX(-Math.PI / 2)
  private look = new THREE.ShaderMaterial({
    uniforms: { time: { value: 0 }, power: { value: 0 } },
    vertexShader: `uniform float time, power; varying float far; void main() { far = -position.z; vec3 p = position; p.xy *= 1.0 + 0.7 * sin(far * 3.0); p.z *= power * (0.95 + 0.2 * sin(time * 71.0)); p.xy += far * far * 0.05 * vec2(sin(time * 53.0), cos(time * 61.0)); gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0); }`,
    fragmentShader: `uniform float power, time; varying float far; void main() { float a = pow(1.0 - far, 1.4) * smoothstep(0.0, 0.16, far) * min(1.0, power * 2.0); gl_FragColor = vec4(mix(vec3(0.9, 0.95, 1.0), vec3(0.08, 0.32, 1.0), smoothstep(0.05, 0.5, far)) * a * (1.5 + 0.25 * sin(far * 26.0 - time * 60.0)), 1.0); }`,
    blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false,
  })
  constructor(places: V3[]) {
    for (const at of places) {
      const m = new THREE.Mesh(this.shape, this.look)
      m.position.set(...at)
      m.renderOrder = 5
      m.frustumCulled = false
      this.group.add(m)
    }
  }
  update(dt: number, power: number) {
    const { time, power: now } = this.look.uniforms
    time.value += dt
    now.value += (power * 1.25 - now.value) * (1 - Math.exp(-dt * 16))
    this.group.visible = now.value > 0.03
  }
  dispose() {
    this.shape.dispose()
    this.look.dispose()
  }
}

/** Glowing bits that fly off and fall. */
class Sparks {
  private many = 600
  private next = 0
  private at = new Float32Array(this.many * 3)
  private v = new Float32Array(this.many * 3)
  private life = new Float32Array(this.many * 2) // left, whole
  private tint = new Float32Array(this.many * 3)
  mesh: THREE.LineSegments<THREE.BufferGeometry, THREE.LineBasicMaterial>
  private p = new Float32Array(this.many * 6)
  private c = new Float32Array(this.many * 6)

  constructor() {
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.BufferAttribute(this.p, 3))
    g.setAttribute('color', new THREE.BufferAttribute(this.c, 3))
    this.mesh = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, toneMapped: false }))
    this.mesh.frustumCulled = false
    this.mesh.renderOrder = 5
  }
  add(at: V3, speed: V3, n: number, colour: string, wide: number, long: number) {
    const tint = new THREE.Color(colour)
    for (let i = 0; i < n; i++) {
      const k = this.next++ % this.many
      const [a, z] = [Math.random() * 2 * PI, Math.random() * 2 - 1]
      const r = Math.sqrt(1 - z * z) * wide * (0.6 + 0.4 * Math.random())
      this.at.set(at, k * 3)
      this.v.set([speed[0] + Math.cos(a) * r, speed[1] + z * wide, speed[2] + Math.sin(a) * r], k * 3)
      const life = long * (0.5 + Math.random() * 0.5)
      this.life.set([life, life], k * 2)
      this.tint.set([tint.r, tint.g, tint.b], k * 3)
    }
  }
  update(dt: number) {
    let any = false
    for (let k = 0; k < this.many; k++) {
      const left = (this.life[k * 2] -= dt)
      if (left <= -0.1) continue
      any = true
      const glow = Math.max(0, left / this.life[k * 2 + 1]) * 1.6
      this.v[k * 3 + 1] -= 9 * dt
      for (let i = 0; i < 3; i++) {
        this.at[k * 3 + i] += this.v[k * 3 + i] * dt
        this.p[k * 6 + i] = this.at[k * 3 + i]
        this.p[k * 6 + 3 + i] = this.at[k * 3 + i] - this.v[k * 3 + i] * 0.035
        this.c[k * 6 + i] = this.tint[k * 3 + i] * glow
        this.c[k * 6 + 3 + i] = 0
      }
    }
    this.mesh.visible = any
    if (!any) return
    this.mesh.geometry.attributes.position.needsUpdate = true
    this.mesh.geometry.attributes.color.needsUpdate = true
  }
  dispose() {
    this.mesh.geometry.dispose()
    this.mesh.material.dispose()
  }
}
