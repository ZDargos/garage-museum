import * as THREE from 'three'
import type { Layout } from './driver'
import { bakedMap, gltf, PROFILE, type Quality } from './scene'

const base = import.meta.env.BASE_URL + 'track/'
const BOX = { x: -520, z: -320, w: 1040, h: 640 } // what the pictures from above cover; must match blender/track.py
const LIGHT = 4 // baked light is stored as sqrt(light / LIGHT)
const SKY = 8 // and the sky as sqrt(sky / SKY); must match scripts/track.mjs
export const SUNLIGHT = new THREE.Color(1, 0.8, 0.56)
const SUN = 5.2 // as in blender/track.py
const KINDS = 5 // trees in the picture

/** Haze that glows towards the sun, and the way every surface leaves its shader. */
const AIR = `
  uniform vec3 sun;
  varying vec3 vWorld;
  vec3 haze(vec3 look) {
    float to = max(dot(look, normalize(vec3(sun.x, 0.05, sun.z))), 0.0);
    return mix(vec3(0.30, 0.37, 0.44), vec3(1.25, 0.86, 0.50), pow(to, 5.0)) * 0.62;
  }
  vec3 air(vec3 c) {
    vec3 way = vWorld - cameraPosition;
    float far = length(way);
    return mix(c, haze(way / far), 1.0 - exp(-far * 0.00085));
  }`
const OUT = '#include <tonemapping_fragment>\n#include <colorspace_fragment>'
const WORLD = 'vWorld = (modelMatrix * vec4(position, 1.0)).xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);'

/** The race track and everything round it. */
export class Track {
  scene = new THREE.Scene()
  camera = new THREE.PerspectiveCamera(40, 2, 0.3, 4200)
  layout!: Layout
  sun = new THREE.Vector3()
  private lamp = new THREE.DirectionalLight(SUNLIGHT, SUN)
  private red: THREE.Mesh[] = []
  private bright?: { data: Uint8ClampedArray; w: number; h: number }
  private shadow = new THREE.WebGLRenderTarget(512, 512, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, samples: 4 })
  private shadowCam = new THREE.Camera()
  private shade: THREE.Mesh
  private flat = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide })
  private uniforms = { sun: { value: this.sun }, tLight: { value: null as THREE.Texture | null }, tGround: { value: null as THREE.Texture | null }, tGrass: { value: null as THREE.Texture | null }, tGravel: { value: null as THREE.Texture | null }, tAsphalt: { value: null as THREE.Texture | null }, tBumps: { value: null as THREE.Texture | null }, tRace: { value: null as THREE.Texture | null }, lap: { value: 1 } }

  constructor() {
    this.shade = new THREE.Mesh(
      new THREE.PlaneGeometry(2 * SHADE, 2 * SHADE).rotateX(-Math.PI / 2),
      new THREE.ShaderMaterial({
        uniforms: { ...this.uniforms, tShade: { value: this.shadow.texture } },
        vertexShader: `varying vec2 vUv; varying vec3 vWorld; void main() { vUv = vec2(uv.x, 1.0 - uv.y); ${WORLD} }`,
        fragmentShader: `uniform sampler2D tShade, tLight; varying vec2 vUv; varying vec3 vWorld;
          void main() {
            float soft = 1.0 + 1.6 * smoothstep(0.1, 0.8, length(vUv - 0.5) * 2.0);
            float s = 0.0;
            for (int i = 0; i < 4; i++) s += textureLod(tShade, vUv + (vec2(i & 1, i >> 1) - 0.5) * 0.0035 * soft, soft).r;
            vec3 l = texture2D(tLight, vec2((vWorld.x - ${BOX.x}.0) / ${BOX.w}.0, (vWorld.z - ${BOX.z}.0) / ${BOX.h}.0)).rgb; l *= l * ${LIGHT}.0;
            // in the sun, the shadow leaves only what the sky gives; where it is shady already it changes nothing
            float lit = smoothstep(0.3, 0.62, l.r);
            gl_FragColor = vec4(mix(vec3(1.0), vec3(0.30, 0.38, 0.52), s * 0.25 * lit), 1.0);
          }`,
        blending: THREE.MultiplyBlending, premultipliedAlpha: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -40,
      }),
    )
    this.shade.position.y = 0.02
    this.shade.renderOrder = 1
    this.shadowCam.matrixWorldAutoUpdate = false
    this.shadowCam.layers.set(SHADOW)
    this.shadowCam.userData.pixel = 9 // its coarsest shape will do
  }

  /** Fetches everything and builds the shaders, so that the first picture is not late. */
  async load(renderer: THREE.WebGLRenderer, quality: Quality) {
    const json = (f: string) => fetch(base + f).then((r) => (r.ok ? r.json() : Promise.reject(new Error(f))))
    const [layout, forest, shape, ...maps] = await Promise.all([
      json('track.json') as Promise<Layout>,
      json('trees.json') as Promise<{ trees: number[][] }>,
      gltf.loadAsync(base + 'track.glb'),
      ...['props', 'sky', 'trees', 'grass', 'gravel', 'asphalt'].map((n) => bakedMap(`${base}${n}.webp`)),
      ...['light', 'ground', 'leaves', 'bumps'].map((n) => bakedMap(`${base}${n}.webp`)),
    ])
    const [props, sky, trees, grass, gravel, asphalt, light, ground, leaves, bumps] = maps
    this.layout = layout
    this.sun.fromArray(layout.sun)
    for (const t of [sky, light, ground, leaves, bumps]) t.colorSpace = THREE.NoColorSpace
    for (const t of [grass, gravel, asphalt, bumps]) t.wrapS = t.wrapT = THREE.RepeatWrapping
    for (const t of [grass, gravel, asphalt, props, trees]) t.anisotropy = PROFILE[quality].aniso
    sky.generateMipmaps = false
    sky.minFilter = THREE.LinearFilter
    sky.wrapS = THREE.RepeatWrapping
    const u = this.uniforms
    const race = new THREE.DataTexture(new Float32Array(layout.race), layout.race.length, 1, THREE.RedFormat, THREE.FloatType)
    race.wrapS = THREE.RepeatWrapping
    race.needsUpdate = true
    Object.assign(u.tLight, { value: light })
    Object.assign(u.tGround, { value: ground })
    Object.assign(u.tGrass, { value: grass })
    Object.assign(u.tGravel, { value: gravel })
    Object.assign(u.tAsphalt, { value: asphalt })
    Object.assign(u.tBumps, { value: bumps })
    Object.assign(u.tRace, { value: race })
    u.lap.value = layout.length
    this.remember(light.image as ImageBitmap)

    const looks: Record<string, THREE.Material> = { land: this.land(false), far: this.land(true), road: this.road(), props: this.built(props), fence: this.wire() }
    for (const o of [...shape.scene.children] as THREE.Mesh[]) {
      o.material = looks[o.name.split('_')[0]]
      if (o.name.startsWith('fence')) o.renderOrder = 3
      this.scene.add(o)
    }
    this.scene.add(this.trees(forest.trees, trees, leaves), this.dome(sky), this.shade, this.lamp, this.lamp.target)
    this.startLights()

    // what the paint reflects: the sky above, the track below
    const around = new THREE.Scene()
    around.add(this.dome(sky, true))
    const pmrem = new THREE.PMREMGenerator(renderer)
    this.scene.environment = pmrem.fromScene(around, 0, 0.1, 100, { size: 512 } as never).texture
    pmrem.dispose()
    for (const t of maps) renderer.initTexture(t)
    await renderer.compileAsync(this.scene, this.camera)
  }

  /** Keeps a small copy of the baked light, to dim the vehicle where it drives through shade. */
  private remember(image: ImageBitmap) {
    const c = document.createElement('canvas')
    const [w, h] = [(c.width = 520), (c.height = 320)]
    const g = c.getContext('2d', { willReadFrequently: true })!
    g.drawImage(image, 0, 0, w, h)
    this.bright = { data: g.getImageData(0, 0, w, h).data, w, h }
  }
  /** How much sun falls on a place, from 0 to 1. */
  sunAt(x: number, z: number) {
    const { data, w, h } = this.bright!
    const px = Math.min(w - 1, Math.max(0, Math.floor(((x - BOX.x) / BOX.w) * w)))
    const py = Math.min(h - 1, Math.max(0, Math.floor(((z - BOX.z) / BOX.h) * h)))
    const red = (data[(py * w + px) * 4] / 255) ** 2 * LIGHT
    return THREE.MathUtils.smoothstep(red, 0.3, 0.62)
  }

  /** Grass, gravel, asphalt and paint, mixed as the picture from above says. */
  private land(far: boolean) {
    return new THREE.ShaderMaterial({
      uniforms: this.uniforms,
      vertexColors: far,
      vertexShader: `varying vec3 vWorld; varying vec3 vLight; void main() { ${far ? `vLight = color.rgb * color.rgb * ${LIGHT}.0;` : ''} ${WORLD} }`,
      fragmentShader: `uniform sampler2D tLight, tGround, tGrass, tGravel, tAsphalt; varying vec3 vLight; ${AIR}
        void main() {
          vec2 p = vWorld.xz;
          float broad = texture2D(tGrass, p / 61.0).g;
          vec3 grass = texture2D(tGrass, p / 2.7).rgb;
          grass = mix(grass, texture2D(tGrass, p.yx / 9.3).rgb, 0.45) * mix(vec3(1.05, 1.0, 0.66), vec3(0.66, 0.88, 0.52), smoothstep(0.08, 0.3, broad)) * 1.12;
          ${far
            ? 'vec3 c = grass * 0.8; vec3 light = vLight;'
            : `vec2 uv = vec2((p.x - ${BOX.x}.0) / ${BOX.w}.0, (p.y - ${BOX.z}.0) / ${BOX.h}.0);
          vec3 kind = smoothstep(0.38, 0.62, texture2D(tGround, uv).rgb);
          vec3 c = grass * (0.93 + 0.14 * step(0.5, fract((p.x + p.y * 0.3) / 9.0)));
          vec3 stones = texture2D(tGravel, p / 1.9).rgb * mix(0.85, 1.1, texture2D(tGravel, p / 23.0).g) * vec3(1.2, 1.08, 0.9);
          vec3 tar = texture2D(tAsphalt, p / 3.1).rgb * 4.2 * (0.85 + 0.6 * texture2D(tAsphalt, p / 37.0).g);
          tar = mix(tar, vec3(dot(tar, vec3(0.33))), 0.75);
          c = mix(c, stones, kind.r);
          c = mix(c, tar, kind.g);
          c = mix(c, vec3(0.02, 0.17, 0.08) * (0.7 + 3.0 * texture2D(tAsphalt, p / 2.0).g), kind.b);
          vec3 light = texture2D(tLight, uv).rgb; light *= light * ${LIGHT}.0;`}
          gl_FragColor = vec4(air(c * light), 1.0);
          ${OUT}
        }`,
      polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 8,
    })
  }

  /** The road; uv is metres left of the middle and metres driven. Lines and rubber are drawn by the shader, so they stay sharp. */
  private road() {
    return new THREE.ShaderMaterial({
      uniforms: this.uniforms,
      vertexShader: `varying vec2 vRoad; varying vec3 vWorld; void main() { vRoad = vec2(uv.x, 1.0 - uv.y); ${WORLD} }`, // the file counts from the top
      fragmentShader: `uniform sampler2D tLight, tAsphalt, tBumps, tRace; uniform float lap; varying vec2 vRoad; ${AIR}
        float line(float v, float half_, float soft) { return 1.0 - smoothstep(half_ - soft, half_ + soft, abs(v)); }
        void main() {
          float d = vRoad.x, s = vRoad.y;
          vec2 w = fwidth(vRoad);
          vec3 grain = texture2D(tAsphalt, vWorld.xz / 2.6).rgb;
          float patchy = texture2D(tAsphalt, vWorld.xz / 41.0).g, streak = texture2D(tAsphalt, vec2(d * 0.31, s * 0.004)).g;
          grain = mix(grain, vec3(dot(grain, vec3(0.33))) * vec3(0.97, 1.0, 1.05), 0.75); // greyer than the brown original
          vec3 c = grain * 3.8 * (0.72 + 1.3 * patchy);
          // rubber where everybody drives
          float off = d - texture2D(tRace, vec2(s / lap, 0.5)).r;
          float groove = exp(-off * off * 0.34);
          c *= 1.0 - groove * (0.22 + 1.6 * streak);
          float tyre = exp(-pow(abs(off) - 0.8, 2.0) * 9.0);
          c *= 1.0 - 0.22 * tyre;
          // paint: the edges, the chequered start line and the boxes on the grid
          float wear = 0.72 + 1.6 * grain.g;
          float paint = line(abs(d) - 6.22, 0.09, w.x + 0.004);
          float back = s > lap * 0.5 ? s - lap : s;
          float slot = -back / 8.0, n = floor(slot);
          if (back < 0.0 && n < 20.0) {
            float side = mod(n, 2.0) < 1.0 ? 2.4 : -2.4;
            float in_ = back + n * 8.0 + 5.2, across = d - side;
            float front = line(in_, 0.07, w.y + 0.004) * step(abs(across), 1.25);
            float arms = line(abs(across) - 1.2, 0.06, w.x + 0.004) * step(-1.1, in_) * step(in_, 0.0);
            paint = max(paint, max(front, arms));
          }
          float start = line(back - 0.4, 0.8, w.y + 0.004) * step(abs(d), 6.13);
          vec2 sq = floor(vec2(d, back) / 0.4);
          vec3 white = vec3(0.74) * wear;
          c = mix(c, white, paint);
          c = mix(c, mix(vec3(0.02), white, mod(sq.x + sq.y, 2.0)), start * (1.0 - smoothstep(0.3, 1.0, w.y)));
          vec3 light = texture2D(tLight, vec2((vWorld.x - ${BOX.x}.0) / ${BOX.w}.0, (vWorld.z - ${BOX.z}.0) / ${BOX.h}.0)).rgb; light *= light * ${LIGHT}.0;
          vec3 col = c * light;
          // low sun and bright sky glance off the surface
          vec3 way = vWorld - cameraPosition; float far = sqrt(dot(way, way)); vec3 v = -way / far;
          vec2 b = (texture2D(tBumps, vWorld.xz / 1.3).xy - 0.5) * mix(0.55, 0.16, smoothstep(6.0, 60.0, far)) * (1.0 - 0.45 * groove);
          vec3 n3 = normalize(vec3(b.x, 1.0, b.y));
          float lit = smoothstep(0.30, 0.62, light.r);
          float graze = pow(1.0 - max(dot(v, n3), 0.0), 5.0);
          vec3 h = normalize(v + sun);
          col += vec3(1.0, 0.74, 0.46) * pow(max(dot(n3, h), 0.0), 130.0) * (0.4 + 3.0 * graze) * lit;
          col = mix(col, haze(reflect(-v, n3)) * (0.35 + 0.65 * lit), graze * 0.34 * (1.0 - paint));
          gl_FragColor = vec4(air(col), 1.0);
          ${OUT}
        }`,
    })
  }

  /** Everything built: the picture sheet times the colour and light in the corners. */
  private built(sheet: THREE.Texture) {
    return new THREE.ShaderMaterial({
      uniforms: { ...this.uniforms, tSheet: { value: sheet } },
      vertexColors: true,
      vertexShader: `varying vec2 vUv; varying vec3 vLight, vWorld; void main() { vUv = uv; vLight = color.rgb; ${WORLD} }`,
      fragmentShader: `uniform sampler2D tSheet; varying vec2 vUv; varying vec3 vLight; ${AIR}
        void main() { gl_FragColor = vec4(air(texture2D(tSheet, vUv).rgb * vLight * vLight * ${LIGHT}.0), 1.0);
          ${OUT}
        }`,
    })
  }

  /** Chain link; far away it becomes an even veil instead of flickering. */
  private wire() {
    return new THREE.ShaderMaterial({
      uniforms: this.uniforms,
      vertexShader: `varying vec2 vUv; varying vec3 vWorld; void main() { vUv = vec2(uv.x, 1.0 - uv.y); ${WORLD} }`,
      fragmentShader: `varying vec2 vUv; ${AIR}
        void main() {
          vec2 q = vec2(vUv.x + vUv.y, vUv.x - vUv.y) / 0.11;
          vec2 w = fwidth(q), e = abs(fract(q) - 0.5);
          vec2 near = 1.0 - smoothstep(vec2(0.05), vec2(0.05) + w, 0.5 - e);
          float a = mix(max(near.x, near.y), 0.17, smoothstep(0.15, 0.5, max(w.x, w.y)));
          float rope = 1.0 - smoothstep(0.02, 0.02 + fwidth(vUv.y), abs(mod(vUv.y + 0.3, 0.85) - 0.3));
          gl_FragColor = vec4(air(vec3(0.42, 0.40, 0.37)), max(a * 0.55, rope * 0.45));
          ${OUT}
        }`,
      transparent: true, depthWrite: false, side: THREE.DoubleSide,
    })
  }

  /** Every tree is a photographed card that turns towards the camera and is lit by where its leaves point. */
  private trees(list: number[][], colour: THREE.Texture, leaves: THREE.Texture) {
    const g = new THREE.InstancedBufferGeometry()
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-0.5, 0, 0, 0.5, 0, 0, 0.5, 1, 0, -0.5, 1, 0]), 3))
    g.setIndex([0, 1, 2, 0, 2, 3])
    g.setAttribute('place', new THREE.InstancedBufferAttribute(new Float32Array(list.flatMap(([x, y, z, h]) => [x, y - 0.25, z, h])), 4))
    g.setAttribute('kind', new THREE.InstancedBufferAttribute(new Float32Array(list.flatMap(([x, , z, , k]) => [k, Math.abs(Math.sin(x * 12.9 + z * 78.2))])), 2))
    const m = new THREE.Mesh(
      g,
      new THREE.ShaderMaterial({
        uniforms: { ...this.uniforms, tTree: { value: colour }, tLeaves: { value: leaves } },
        vertexShader: `attribute vec4 place; attribute vec2 kind; varying vec3 vWorld, vRight, vTo; varying vec2 vUv; varying float vMix, vUp;
          void main() {
            vec3 to = cameraPosition - place.xyz; to.y = 0.0; vTo = normalize(to);
            vRight = vec3(vTo.z, 0.0, -vTo.x);
            float flip = kind.y > 0.5 ? -1.0 : 1.0;
            vUv = vec2((kind.x + 0.5 + position.x * flip * 0.995) / ${KINDS}.0, position.y);
            vMix = kind.y; vUp = position.y;
            vWorld = place.xyz + vRight * position.x * place.w * 0.8 + vec3(0.0, position.y * place.w, 0.0);
            vRight *= flip;
            gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);
          }`,
        fragmentShader: `uniform sampler2D tTree, tLeaves, tLight; varying vec3 vRight, vTo; varying vec2 vUv; varying float vMix, vUp; ${AIR}
          void main() {
            vec2 at = vec2(vUv.x, 1.0 - vUv.y);
            vec4 c = texture2D(tTree, at);
            vec2 px = fwidth(at) * vec2(${KINDS * 512}.0, 640.0);
            c.a = clamp((c.a * (1.0 + 0.22 * log2(max(1.0, max(px.x, px.y)))) - 0.58) / max(fwidth(c.a), 0.08) + 0.5, 0.0, 1.0); // thin leaves must not vanish far away
            if (c.a < 0.1) discard;
            vec3 n = texture2D(tLeaves, at).rgb * 2.0 - 1.0;
            n = normalize(vRight * n.x + vTo * n.y + vec3(0.0, n.z, 0.0) + vec3(0.0, 0.25, 0.0));
            vec3 way = normalize(vWorld - cameraPosition);
            float face = max(dot(n, sun), 0.0), through = pow(max(dot(way, sun), 0.0), 3.0);
            vec3 light = vec3(0.30, 0.38, 0.50) * (0.45 + 0.75 * vUp) + vec3(1.65, 1.25, 0.82) * (face * 0.95 + through * 0.55 + 0.10);
            vec3 tint = mix(vec3(0.95, 1.0, 0.8), vec3(1.3, 1.12, 0.75), vMix);
            gl_FragColor = vec4(air(c.rgb * tint * light), c.a);
            ${OUT}
          }`,
        alphaToCoverage: true, side: THREE.DoubleSide,
      }),
    )
    m.frustumCulled = false
    return m
  }

  private dome(sky: THREE.Texture, mirror = false) {
    const m = new THREE.Mesh(
      new THREE.SphereGeometry(10, 32, 16),
      new THREE.ShaderMaterial({
        uniforms: { ...this.uniforms, tSky: { value: sky } },
        vertexShader: 'varying vec3 vWorld; void main() { vWorld = position; vec4 p = projectionMatrix * viewMatrix * vec4(position + cameraPosition, 1.0); gl_Position = p.xyww; }',
        fragmentShader: `uniform sampler2D tSky; ${AIR}
          void main() {
            vec3 d = normalize(vWorld);
            vec2 uv = vec2(atan(d.z, d.x) / 6.2831853 + 0.5, clamp(1.0 - asin(clamp(d.y, -1.0, 1.0)) / 1.5707963, 0.0, 0.999));
            vec3 c = textureLod(tSky, uv, 0.0).rgb; c *= c * ${SKY}.0;
            ${mirror
              ? 'c = mix(c, vec3(0.115, 0.11, 0.10) * (0.8 + 0.6 * smoothstep(-0.9, 0.0, d.y)), smoothstep(0.01, -0.03, d.y)); c = min(c, vec3(6.0));'
              : `c = mix(haze(d), c * 1.35, smoothstep(-0.01, 0.10, d.y));
            c += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 180.0; // hides the steps between two shades`}
            gl_FragColor = vec4(c, 1.0);
            ${mirror ? '' : OUT}
          }`,
        side: THREE.BackSide, depthWrite: false,
      }),
    )
    m.frustumCulled = false
    m.renderOrder = -1
    return m
  }

  /** The five red lights under the gantry; it stands 12 m beyond the start line, see blender/track.py. */
  private startLights() {
    const i = Math.round((12 / this.layout.length) * this.layout.line.length)
    const [x, y, z] = this.layout.line[i]
    const [a, b] = [this.layout.line[i - 1], this.layout.line[i + 1]]
    const heading = Math.atan2(b[0] - a[0], -(b[1] - a[1]))
    const g = new THREE.Group()
    g.position.set(x, z + 5.75, -y)
    g.rotation.y = heading
    for (let k = 0; k < 5; k++) {
      const lamp = new THREE.Mesh(new THREE.CircleGeometry(0.34, 24), new THREE.MeshBasicMaterial({ color: 0x120202, toneMapped: false }))
      lamp.position.set((k - 2) * -0.98, 0, -0.78)
      lamp.rotation.y = Math.PI
      this.red.push(lamp)
      g.add(lamp)
    }
    this.scene.add(g)
  }
  /** Lights that many of them. */
  setLights(n: number) {
    this.red.forEach((m, i) => (m.material as THREE.MeshBasicMaterial).color.set(i < n ? 0xff1408 : 0x120202))
  }

  /** Sun, shade and shadow for a vehicle that stands there; call it before drawing. */
  follow(renderer: THREE.WebGLRenderer, car: THREE.Object3D, sunlit: number) {
    this.lamp.intensity = SUN * sunlit
    this.scene.environmentIntensity = 0.8 + 0.3 * sunlit
    this.lamp.target.position.copy(car.position)
    this.lamp.position.copy(car.position).addScaledVector(this.sun, 20)
    this.shade.position.copy(car.position)
    this.shade.quaternion.copy(car.quaternion)
    this.shade.translateY(0.02)
    this.shade.visible = false
    car.updateMatrixWorld()
    // flattens the vehicle onto the ground, away from the sun, as seen from above
    const l = this.sun.clone().applyQuaternion(car.quaternion.clone().invert())
    const k = 1 / SHADE
    this.shadowCam.projectionMatrix.set(k, (-l.x / l.y) * k, 0, 0, 0, (-l.z / l.y) * k, k, 0, 0, 0, 0, 0, 0, 0, 0, 1)
    this.shadowCam.projectionMatrixInverse.identity()
    this.shadowCam.matrixWorld.copy(car.matrixWorld)
    this.shadowCam.matrixWorldInverse.copy(car.matrixWorld).invert()
    const { scene } = this
    const { overrideMaterial, background } = scene
    scene.overrideMaterial = this.flat
    const mapping = renderer.toneMapping
    renderer.toneMapping = THREE.NoToneMapping
    renderer.setRenderTarget(this.shadow)
    renderer.setClearColor(0x000000, 1)
    renderer.clear()
    renderer.render(scene, this.shadowCam)
    renderer.setRenderTarget(null)
    renderer.toneMapping = mapping
    Object.assign(scene, { overrideMaterial, background })
    this.shade.visible = true
  }

  dispose() {
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>
      if (!m.isMesh) return
      m.geometry.dispose()
      m.material.dispose()
      for (const u of Object.values(m.material.uniforms ?? {})) if (u.value instanceof THREE.Texture) u.value.dispose()
    })
    this.scene.environment?.dispose()
    this.shadow.dispose()
    this.flat.dispose()
  }
}

export const SHADOW = 5 // the layer of what throws the vehicle's shadow
const SHADE = 9 // metres that shadow may reach
