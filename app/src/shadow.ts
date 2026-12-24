import * as THREE from 'three'

export const SHADOW = 5 // the layer of what throws the vehicle's shadow
const SIZE = 768 // pixels
const TALL = 3 // metres of height the picture can tell apart
const UP = new THREE.Vector3(0, 1, 0)

/** The sun's shadow of a vehicle on level or sloping ground, sharp at the tyres and softer the higher the part that throws it. */
export class CarShadow {
  mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>
  area = new THREE.Vector4() // for shaders that draw it themselves: the middle of the picture on the ground, and half its width
  private target = new THREE.WebGLRenderTarget(SIZE, SIZE, { format: THREE.RGFormat, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, samples: 4, depthBuffer: false })
  private camera = new THREE.Camera()
  private sun: THREE.Vector3
  // coverage in red; the green channel is brightest for the lowest part over each spot
  private flat = new THREE.ShaderMaterial({
    vertexShader: `varying float low; void main() { vec4 p = modelViewMatrix * vec4(position, 1.0); low = 1.0 - clamp(p.y / ${TALL}.0, 0.0, 1.0); gl_Position = projectionMatrix * p; }`,
    fragmentShader: 'varying float low; void main() { gl_FragColor = vec4(1.0, low, 0.0, 1.0); }',
    side: THREE.DoubleSide, depthTest: false, depthWrite: false, transparent: true,
    blending: THREE.CustomBlending, blendEquation: THREE.MaxEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
  })

  /** lit: GLSL that sets `float lit`, how much sun there is to lose at vWorld; uniforms are what it needs. */
  constructor(sun: THREE.Vector3, shade: THREE.Color, uniforms: Record<string, THREE.IUniform> = {}, lit = 'float lit = 1.0;', declare = '') {
    this.sun = sun
    this.mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(2, 2).rotateX(-Math.PI / 2),
      new THREE.ShaderMaterial({
        uniforms: { ...uniforms, tShade: { value: this.target.texture }, half_: { value: 1 }, shade: { value: shade }, power: { value: 1 } },
        vertexShader: 'varying vec2 vUv; varying vec3 vWorld; void main() { vUv = vec2(uv.x, 1.0 - uv.y); vWorld = (modelMatrix * vec4(position, 1.0)).xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0); }',
        fragmentShader: `uniform sampler2D tShade; uniform float half_, power; uniform vec3 shade; varying vec2 vUv; varying vec3 vWorld; ${declare}
          void main() {
            vec2 near = textureLod(tShade, vUv, 4.0).rg;
            if (near.r < 0.002) discard;
            float height = ${TALL}.0 * (1.0 - near.g / near.r);
            float spread = (0.014 + 0.05 * height) / (2.0 * half_);
            float level = max(0.0, log2(spread * ${SIZE}.0 * 0.6));
            float s = 0.0;
            for (int i = 0; i < 16; i++) {
              float a = float(i) * 2.39996, r = sqrt((float(i) + 0.5) / 16.0);
              s += textureLod(tShade, vUv + vec2(cos(a), sin(a)) * r * spread, level).r;
            }
            ${lit}
            gl_FragColor = vec4(mix(vec3(1.0), shade, s / 16.0 * lit * power), 1.0);
          }`,
        blending: THREE.MultiplyBlending, premultipliedAlpha: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -40,
      }),
    )
    this.mesh.renderOrder = 1
    this.mesh.frustumCulled = false
    this.mesh.matrixAutoUpdate = false
    this.camera.matrixWorldAutoUpdate = false
    this.camera.layers.set(SHADOW)
    this.camera.userData.pixel = 9 // its coarsest shape will do
  }

  get picture() {
    return this.target.texture
  }

  /**
   * Draws the shadow that a vehicle in this scene throws on flat ground; call it before the picture.
   * ground: its middle and which way is up. middle: the vehicle's own, length and height: its size.
   */
  cast(renderer: THREE.WebGLRenderer, scene: THREE.Scene, ground: THREE.Matrix4, middle: THREE.Vector3, length: number, height: number) {
    const { mesh, camera } = this
    const back = ground.clone().invert()
    const l = this.sun.clone().transformDirection(back)
    mesh.visible = l.dot(UP) > 0.02
    if (!mesh.visible) return
    const [sx, sz] = [-l.x / l.y, -l.z / l.y] // how far a metre of height moves the shadow
    const at = middle.clone().applyMatrix4(back)
    const [cx, cz] = [at.x + sx * at.y, at.z + sz * at.y]
    const half = length / 2 + (height / 2) * Math.hypot(sx, sz) + 0.3
    const k = 1 / half
    this.area.set(cx, cz, half, 0)
    camera.projectionMatrix.set(k, sx * k, 0, -cx * k, 0, sz * k, k, -cz * k, 0, 0, 0, 0, 0, 0, 0, 1)
    camera.projectionMatrixInverse.identity()
    camera.matrixWorld.copy(ground)
    camera.matrixWorldInverse.copy(back)
    mesh.material.uniforms.half_.value = half
    mesh.matrix.makeScale(half, 1, half).setPosition(cx, 0.02, cz).premultiply(ground)
    const { overrideMaterial, background } = scene
    const { toneMapping } = renderer
    mesh.visible = false
    scene.overrideMaterial = this.flat
    scene.background = null
    renderer.toneMapping = THREE.NoToneMapping
    renderer.setRenderTarget(this.target)
    renderer.setClearColor(0x000000, 0)
    renderer.clear()
    renderer.render(scene, camera)
    renderer.setRenderTarget(null)
    renderer.setClearColor(0x000000, 1)
    renderer.toneMapping = toneMapping
    Object.assign(scene, { overrideMaterial, background })
    mesh.visible = true
  }

  dispose() {
    this.target.dispose()
    this.flat.dispose()
    this.mesh.geometry.dispose()
    this.mesh.material.dispose()
  }
}