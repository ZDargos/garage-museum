// Paints the skies of the games, each a view all round from above a sea of clouds, and a sheet of single clouds to fly past.
//   node scripts/skies.mjs [dusk] [night] [day] [puffs] [--draft]     (everything without a name; --draft: small and quick, into the temporary folder)
// The clouds are marched on the graphics chip of a headless browser; nothing in them comes from elsewhere.
// Must match src/sky.ts: brightness is stored as sqrt(c / 8), and the rows are denser towards the horizon.
import { spawn } from 'node:child_process'
import { mkdirSync, mkdtempSync, statSync } from 'node:fs'
import { createServer } from 'node:http'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import sharp from 'sharp'

const args = process.argv.slice(2)
const draft = args.includes('--draft')
const OUT = draft ? tmpdir() + '/' : fileURLToPath(new URL('../public/sky/', import.meta.url))
mkdirSync(OUT, { recursive: true })
const deg = Math.PI / 180
// sun: how high, and which way from straight ahead (positive to the left); low: where the sea of clouds ends, towers: how much higher they pile up, in km
const SKIES = {
  dusk: { sun: [2.6, 30], light: 1, gain: 2.1, low: -0.75, towers: 2.4, amount: 0.46, haze: 48, seed: 0.13, night: -1 },
  night: { sun: [24, -32], light: 0.62, gain: 1.7, low: -0.8, towers: 2.0, amount: 0.48, haze: 60, seed: 0.41, night: 1 },
  day: { sun: [44, 140], light: 8, gain: 1.0, low: -0.95, towers: 3.4, amount: 0.44, haze: 75, seed: 0.77, night: 0 },
} // night: -1 is dusk

const NOISE = `#version 300 es
  precision highp float; out vec4 c; in vec2 uv; uniform float z, N; uniform int kind;
  vec3 hash(vec3 p) { uvec3 q = uvec3(ivec3(p)) * uvec3(1597334673u, 3812015801u, 2798796415u); uint n = q.x ^ q.y ^ q.z; return vec3(n * uvec3(1597334673u, 3812015801u, 2798796415u)) / float(0xffffffffu); }
  float perlin(vec3 x, float f) {
    x *= f; vec3 i = floor(x), t = fract(x), u = t * t * t * (t * (t * 6.0 - 15.0) + 10.0); float r = 0.0;
    for (int k = 0; k < 8; k++) { vec3 o = vec3(k & 1, (k >> 1) & 1, (k >> 2) & 1); vec3 g = hash(mod(i + o, f)) * 2.0 - 1.0; vec3 w = mix(1.0 - u, u, o); r += dot(g, t - o) * w.x * w.y * w.z; }
    return r;
  }
  float worley(vec3 x, float f) {
    x *= f; vec3 i = floor(x), t = fract(x); float best = 9.0;
    for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++) for (int d = -1; d <= 1; d++) { vec3 o = vec3(a, b, d); vec3 r = o + hash(mod(i + o, f) + 7.0) - t; best = min(best, dot(r, r)); }
    return 1.0 - sqrt(best);
  }
  float w3(vec3 p, float f) { return clamp(worley(p, f) * 0.625 + worley(p, f * 2.0) * 0.25 + worley(p, f * 4.0) * 0.125, 0.0, 1.0); }
  void main() {
    vec3 p = vec3(uv, z);
    if (kind == 0) {
      float s = 0.0, a = 1.0, f = 4.0; for (int i = 0; i < 6; i++) { s += a * perlin(p, f); f *= 2.0; a *= 0.56; }
      float soft = clamp(s * 0.72 + 0.5, 0.0, 1.0), w = w3(p, 4.0);
      c = vec4(clamp((soft - (1.0 - w)) / w, 0.0, 1.0) * 0.55 + 0.45 * w, w3(p, 8.0), w3(p, 14.0), soft);
    } else c = vec4(w3(p, 2.0), w3(p, 5.0), w3(p, 9.0), 1.0);
  }`

const CLOUDS = `#version 300 es
  precision highp float; precision highp sampler3D; out vec4 outColour; in vec2 uv;
  uniform sampler3D tBase, tFine; uniform vec3 sun; uniform float light, gain, low, towers, amount, haze, seed, night, jitter; uniform vec2 shake; uniform int puff;
  const float PI = 3.14159265, R0 = 6360.0;
  vec4 base(vec3 p) { return textureLod(tBase, p, 0.0); }
  float remap(float v, float a, float b) { return clamp((v - a) / (b - a), 0.0, 1.0); }
  float rnd(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + jitter * 7.13) * 43758.5453); }

  float away = 0.0; // how far the place is from the eye: small bits far off would only flicker
  // kilometres; how dense the clouds are at a place, and how deep below their tops it is
  float cloud(vec3 p, bool fine, out float deep) {
    float cover; deep = 0.0;
    if (puff >= 0) {
      // one cloud with a flat foot, made of a few heaps
      float s = float(puff); cover = 0.0;
      for (int i = 0; i < 5; i++) {
        vec3 h = base(vec3(s * 0.137 + float(i) * 0.31, 0.2 + s * 0.071, 0.5)).yzw;
        vec3 at = vec3((float(i) - 2.0) * 0.15 + (h.x - 0.5) * 0.3, -0.10 + h.y * 0.16 - abs(float(i) - 2.0) * 0.045, (h.z - 0.5) * 0.2);
        float r = (0.24 + 0.16 * h.z) * (1.0 - abs(float(i) - 2.0) * 0.24);
        cover = max(cover, 1.0 - length((p - at) * vec3(1.0, 1.15, 1.0)) / (r * 1.6));
      }
      cover *= smoothstep(-0.34, -0.14, p.y); cover = clamp(cover * 1.9, 0.0, 1.0); deep = cover * 0.3;
      p = p * 1.7 + s * 3.1;
    } else {
      float y = p.y + dot(p.xz, p.xz) / (2.0 * R0);
      if (y > low + towers + 0.7 || y < low - 1.6) return 0.0;
      vec4 broad = base(vec3(p.xz * 0.021 + seed, seed * 1.7)), wide = base(vec3(p.xz * 0.075 + seed * 3.0, seed));
      float heap = smoothstep(amount, amount + 0.34, broad.a * 0.8 + wide.a * 0.2);
      float top = low + (wide.a - 0.5) * 0.75 + (broad.a - 0.5) * 0.5 + heap * towers * (0.55 + 0.6 * wide.a) * smoothstep(2.0, 9.0, length(p.xz));
      deep = top - y; cover = clamp(deep / (0.30 + 0.75 * heap), 0.0, 1.0);
      cover = pow(cover, 0.8);
    }
    if (cover <= 0.0) return 0.0;
    vec4 n = base(p * vec3(0.42, 0.5, 0.42));
    float d = remap(mix(n.r * 0.7 + 0.3 * n.g, 0.62, min(0.5, away * 0.016)), 1.0 - cover * 0.92, 1.0) * smoothstep(0.0, 0.25, cover);
    if (d <= 0.0) return 0.0;
    vec4 m = base(p * 1.55 + 0.37);
    d = remap(d, (1.0 - (m.g * 0.6 + m.b * 0.4)) * 0.42 / (1.0 + away * 0.09), 1.0);
    if (fine && d > 0.0) { vec4 f = textureLod(tFine, p * 3.3, 0.0); float e = f.r * 0.5 + f.g * 0.3 + f.b * 0.2; d = remap(d, (1.0 - e) * 0.30, 1.0); }
    return d;
  }

  // the clear sky: light scattered once on its way through the air
  vec2 ball(vec3 o, vec3 d, float r) { float b = dot(o, d), c = dot(o, o) - r * r, h = b * b - c; if (h < 0.0) return vec2(1e9, -1e9); h = sqrt(h); return vec2(-b - h, -b + h); }
  vec3 air(vec3 o, vec3 d, vec3 to, float far, out vec3 through) {
    vec3 at = o + vec3(0.0, R0, 0.0);
    float end = min(far, ball(at, d, R0 + 90.0).y); vec2 g = ball(at, d, R0); if (g.x > 0.0) end = min(end, g.x);
    const vec3 bR = vec3(5.8, 13.5, 33.1) * 1e-3, bO = vec3(0.65, 1.88, 0.085) * 1e-3; const float bM = 5.0e-3;
    float mu = dot(d, to), pR = 3.0 / (16.0 * PI) * (1.0 + mu * mu), G = 0.78, pM = 3.0 / (8.0 * PI) * ((1.0 - G * G) * (1.0 + mu * mu)) / ((2.0 + G * G) * pow(1.0 + G * G - 2.0 * G * mu, 1.5));
    vec3 sum = vec3(0.0), tau = vec3(0.0); float t = 0.0;
    for (int i = 0; i < 40; i++) {
      float t1 = end * pow(float(i + 1) / 40.0, 2.4), dt = t1 - t; vec3 q = at + d * (t + dt * 0.5); t = t1;
      float h = length(q) - R0; vec3 den = vec3(exp(-h / 8.0), exp(-h / 1.2), max(0.0, 1.0 - abs(h - 25.0) / 15.0));
      vec3 part = bR * den.x + bM * 1.1 * den.y + bO * den.z; tau += part * dt;
      vec3 l = vec3(0.0); float far2 = ball(q, to, R0 + 90.0).y; float a = 0.0; bool dark = false;
      for (int k = 0; k < 10; k++) { float b1 = far2 * pow(float(k + 1) / 10.0, 2.0), db = b1 - a; vec3 r = q + to * (a + db * 0.5); a = b1; float hh = length(r) - R0; if (hh < -2.0) dark = true; l += (bR * exp(-hh / 8.0) + bM * 1.1 * exp(-hh / 1.2) + bO * max(0.0, 1.0 - abs(hh - 25.0) / 15.0)) * db; }
      if (dark) continue;
      vec3 T = exp(-tau - l);
      sum += T * (bR * den.x * (pR + 0.045) + bM * den.y * (pM + 0.02)) * dt;
    }
    through = exp(-tau); return sum;
  }
  float hg(float mu, float g) { return (1.0 - g * g) / (4.0 * PI * pow(1.0 + g * g - 2.0 * g * mu, 1.5)); }

  void main() {
    vec3 o, d;
    if (puff >= 0) { vec2 q = (uv + shake) * 2.0 - 1.0; o = vec3(q.x * 0.72, q.y * 0.46 - 0.02, -1.2); d = vec3(0.0, 0.0, 1.0); }
    else {
      float az = (uv.x + shake.x - 0.5) * 2.0 * PI, v = 0.5 - uv.y - shake.y, w = abs(v) * 2.0, el = sign(v) * w * (0.35 + 0.65 * w) * PI * 0.5;
      d = vec3(cos(el) * cos(az), sin(el), cos(el) * sin(az)); o = vec3(0.0);
    }
    vec3 eye = vec3(0.0, 2.6, 0.0), T0, T1; // the clouds' tops are about two kilometres up
    air(eye, sun, sun, 1e4, T1);
    vec3 key = T1 * light;
    vec3 T; vec3 sky = puff >= 0 ? vec3(0.0) : air(eye, d, sun, 1e4, T) * light;
    vec3 zenith = air(eye, normalize(vec3(0.1, 1.0, 0.1)), sun, 1e4, T0) * light, side = air(eye, normalize(vec3(sun.x, 0.12, sun.z)), sun, 1e4, T0) * light, back = air(eye, normalize(vec3(-sun.x, 0.12, -sun.z)), sun, 1e4, T0) * light;
    vec3 ambient = (zenith * 1.5 + side * 0.35 + back * 0.6) * PI * 0.5;
    if (night > 0.5) { key = vec3(0.62, 0.78, 1.0) * light * 1.7; ambient = vec3(0.055, 0.085, 0.16) * light; sky = mix(vec3(0.045, 0.075, 0.135), vec3(0.006, 0.010, 0.028), smoothstep(-0.05, 0.75, d.y)) * light + vec3(0.30, 0.42, 0.62) * light * (0.030 * pow(max(dot(d, sun), 0.0), 8.0) + 0.10 * pow(max(dot(d, sun), 0.0), 90.0)); }
    float mu = dot(d, sun);
    if (night < -0.5) {
      // redder and more violet than the sum above makes it: a sunset as one remembers it
      float to = pow(max(dot(normalize(vec3(d.x, 0.0, d.z) + 1e-5), normalize(vec3(sun.x, 0.0, sun.z))) * 0.5 + 0.5, 0.0), 3.0), h = max(d.y, 0.0);
      vec3 rim = mix(vec3(0.42, 0.27, 0.36), vec3(1.25, 0.50, 0.17), to), band = mix(vec3(0.38, 0.26, 0.42), vec3(0.72, 0.36, 0.34), to), high = vec3(0.055, 0.085, 0.21);
      sky = mix(mix(rim, band, smoothstep(0.0, 0.13, h)), mix(vec3(0.17, 0.17, 0.34), high, smoothstep(0.3, 0.9, h)), smoothstep(0.06, 0.42, h));
      sky += vec3(1.5, 0.66, 0.24) * (0.30 * pow(max(mu, 0.0), 14.0) + 0.9 * pow(max(mu, 0.0), 180.0));
      T = vec3(1.0, 0.62, 0.30) * 0.6; key = vec3(1.0, 0.44, 0.19) * 3.4; ambient = vec3(0.42, 0.36, 0.72) * 1.5;
    }
    float t = puff >= 0 ? 0.0 : 0.5, last = puff >= 0 ? 2.4 : 150.0, trans = 1.0, depth = 0.0; vec3 col = vec3(0.0); float sunlit = 0.0, shade = 0.0;
    if (puff < 0 && d.y > 0.0) last = min(last, 60.0);
    float pace = 0.02; t += pace * rnd(gl_FragCoord.xy);
    for (int i = 0; i < 700; i++) {
      if (t > last || trans < 0.004) break;
      away = puff >= 0 ? 0.0 : t; vec3 p = o + d * t; float deep, den = cloud(p, t < 40.0, deep);
      pace = puff >= 0 ? 0.006 : max(0.02, t * 0.0065);
      if (puff < 0 && den <= 0.0) { float y = p.y + dot(p.xz, p.xz) / (2.0 * R0); if (y > low + towers + 0.7) pace = max(pace, (y - low - towers - 0.7) * 0.6 / max(0.06, abs(d.y))); else pace *= 1.35; }
      if (den > 0.0) {
        float sigma = den * (puff >= 0 ? 55.0 : 42.0);
        float tau = 0.0, a = 0.0, x;
        for (int k = 0; k < 9; k++) { float b = 0.012 * pow(1.72, float(k)) * (puff >= 0 ? 0.35 : 1.0); vec3 q = p + sun * (a + b * 0.5); a += b; tau += cloud(q, k < 4, x) * b * (puff >= 0 ? 55.0 : 42.0); }
        // light that has bounced more often gets further and forgets where it came from
        float lit = 0.0, e = 1.0, w = 1.0, g = 0.78;
        for (int k = 0; k < 5; k++) { lit += w * exp(-tau * e) * mix(hg(mu, g), hg(mu, -0.25 * g), 0.35); e *= 0.42; w *= 0.62; g *= 0.55; }
        float powder = 1.0 - 0.75 * exp(-(sigma * 0.05 + deep * 7.0));
        float open = exp(-max(deep, 0.0) * 1.7) * 0.85 + 0.15;
        vec3 here = key * lit * gain * powder + ambient * open * 0.10;
        float gone = 1.0 - exp(-sigma * pace);
        depth += trans * gone * t; col += trans * gone * here; sunlit += trans * gone * lit * powder; shade += trans * gone * open; trans *= 1.0 - gone;
      }
      t += pace;
    }
    if (puff >= 0) { float a = 1.0 - trans; outColour = vec4(a > 0.0 ? sunlit / a : 0.0, a > 0.0 ? shade / a : 0.0, 0.0, a); return; }
    float a = 1.0 - trans;
    if (a > 0.002) {
      depth /= a; vec3 thin; vec3 near = abs(night) > 0.5 ? sky : air(eye, normalize(vec3(d.x, max(d.y, 0.012), d.z)), sun, 1e4, thin) * light;
      float veil = 1.0 - exp(-pow(depth / haze, 1.25)); col = mix(col, near * a, veil);
    }
    // thin ice clouds high above
    if (d.y > 0.015) {
      vec3 q = d * (7.0 / d.y); vec2 s = mat2(0.8, 0.6, -0.6, 0.8) * q.xz; vec4 n = base(vec3(s * vec2(0.012, 0.05), seed)), n2 = base(vec3(s * vec2(0.045, 0.21) + n.r * 0.05, seed * 2.0));
      float c = smoothstep(0.50, 0.95, n.a * 0.75 + n2.a * 0.4) * smoothstep(0.015, 0.16, d.y) * (0.32 + 0.4 * n2.g) * (night > 0.5 ? 0.35 : 0.75);
      sky = mix(sky, key * (0.05 + 0.10 * hg(mu, 0.6) * 4.0) + ambient * 0.22, c);
    }
    if (night > 0.5) {
      // stars, and the disc of the moon
      vec3 b = d * 210.0, id = floor(b); vec3 f = fract(b) - 0.5; float h = fract(sin(dot(id, vec3(17.1, 113.7, 271.9))) * 43758.5453), k = fract(h * 91.7);
      sky += mix(vec3(1.0, 0.85, 0.7), vec3(0.7, 0.85, 1.0), fract(h * 37.0)) * step(0.965, h) * smoothstep(0.34, 0.0, length(f)) * (0.10 + 2.2 * pow(k, 7.0)) * smoothstep(-0.02, 0.2, d.y);
      float r = acos(clamp(mu, -1.0, 1.0)) / 0.020; if (r < 1.0) { vec3 x = normalize(cross(sun, vec3(0, 1, 0))), y = cross(x, sun); vec2 m = vec2(dot(d, x), dot(d, y)) / 0.020; float sea = base(vec3(m * 0.13 + 0.3, 0.2)).a; sky = vec3(1.0, 0.96, 0.88) * mix(1.4, 3.6, smoothstep(0.36, 0.62, sea)) * (1.0 - 0.25 * r * r); }
    } else sky += T * light * (60.0 * smoothstep(0.0085, 0.0072, acos(clamp(mu, -1.0, 1.0))) + 0.7 * pow(max(mu, 0.0), 1400.0));
    outColour = vec4(sky * trans + col, 1.0);
  }`

/** In the browser. */
function studio(noiseCode, cloudCode) {
  const gl = document.createElement('canvas').getContext('webgl2')
  gl.getExtension('EXT_color_buffer_float')
  const program = (code) => {
    const p = gl.createProgram()
    const corner = '#version 300 es\nuniform vec4 part; out vec2 uv; void main() { vec2 q = vec2(gl_VertexID & 1, gl_VertexID >> 1); uv = part.xy + q * part.zw; gl_Position = vec4(q * 2.0 - 1.0, 0.0, 1.0); }'
    for (const [t, s] of [[gl.VERTEX_SHADER, corner], [gl.FRAGMENT_SHADER, code]]) {
      const x = gl.createShader(t)
      gl.shaderSource(x, s)
      gl.compileShader(x)
      if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) window.failed = gl.getShaderInfoLog(x)
      gl.attachShader(p, x)
    }
    gl.linkProgram(p)
    return { p, u: (n) => gl.getUniformLocation(p, n) }
  }
  const noise = program(noiseCode)
  const clouds = program(cloudCode)
  const fb = gl.createFramebuffer()
  const cube = (N, kind) => {
    const t = gl.createTexture()
    gl.bindTexture(gl.TEXTURE_3D, t)
    gl.texStorage3D(gl.TEXTURE_3D, 1, gl.RGBA8, N, N, N)
    for (const k of ['MIN_FILTER', 'MAG_FILTER']) gl.texParameteri(gl.TEXTURE_3D, gl['TEXTURE_' + k], gl.LINEAR)
    for (const k of 'STR') gl.texParameteri(gl.TEXTURE_3D, gl['TEXTURE_WRAP_' + k], gl.REPEAT)
    gl.useProgram(noise.p)
    gl.uniform1i(noise.u('kind'), kind)
    gl.uniform4f(noise.u('part'), 0, 0, 1, 1)
    gl.viewport(0, 0, N, N)
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb)
    for (let z = 0; z < N; z++) {
      gl.framebufferTextureLayer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, t, 0, z)
      gl.uniform1f(noise.u('z'), (z + 0.5) / N)
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4)
    }
    return t
  }
  const base = cube(160, 0)
  const fine = cube(64, 1)
  /** Some rows of a picture as floats, a small tile at a time, so that the driver never thinks it hangs. */
  window.paint = async (name, W, H, passes, set, y0, rows) => {
    const T = 256
    const out = new Float32Array(W * rows * 4)
    const tile = gl.createTexture()
    gl.activeTexture(gl.TEXTURE2)
    gl.bindTexture(gl.TEXTURE_2D, tile)
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, T, T)
    gl.useProgram(clouds.p)
    gl.activeTexture(gl.TEXTURE0)
    gl.bindTexture(gl.TEXTURE_3D, base)
    gl.activeTexture(gl.TEXTURE1)
    gl.bindTexture(gl.TEXTURE_3D, fine)
    gl.uniform1i(clouds.u('tBase'), 0)
    gl.uniform1i(clouds.u('tFine'), 1)
    gl.uniform3fv(clouds.u('sun'), set.dir)
    for (const k of ['light', 'gain', 'low', 'towers', 'amount', 'haze', 'seed', 'night']) gl.uniform1f(clouds.u(k), set[k])
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb)
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tile, 0)
    gl.viewport(0, 0, T, T)
    const buf = new Float32Array(T * T * 4)
    const cols = set.puffs ?? 0
    for (let y = 0; y < rows; y += T)
      for (let x = 0; x < W; x += T)
        for (let k = 0; k < passes; k++) {
          let part = [x / W, (y0 + y) / H, T / W, T / H]
          let puff = -1
          if (cols) {
            const [w, h] = [W / cols, H / 2]
            const [i, j] = [Math.floor(x / w), Math.floor((y0 + y) / h)]
            puff = j * cols + i
            part = [(x - i * w) / w, 1 - (y0 + y - j * h) / h, T / w, -T / h]
          }
          gl.uniform1i(clouds.u('puff'), puff)
          gl.uniform4fv(clouds.u('part'), part)
          gl.uniform1f(clouds.u('jitter'), k)
          gl.uniform2f(clouds.u('shake'), ((((k * 0.7549) % 1) - 0.5) * part[2]) / T, ((((k * 0.5698) % 1) - 0.5) * part[3]) / T)
          gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4)
          gl.readPixels(0, 0, T, T, gl.RGBA, gl.FLOAT, buf)
          for (let j = 0; j < T && y + j < rows; j++) {
            const to = ((y + j) * W + x) * 4
            const from = j * T * 4
            for (let i = 0; i < Math.min(T, W - x) * 4; i++) out[to + i] += buf[from + i] / passes
          }
        }
    gl.deleteTexture(tile)
    await fetch('/' + name, { method: 'POST', body: out })
    return gl.getError()
  }
}

let got
const server = createServer(async (req, res) => {
  if (req.method === 'POST') {
    const parts = []
    for await (const p of req) parts.push(p)
    got = Buffer.concat(parts)
    return res.end()
  }
  res.setHeader('content-type', 'text/html')
  res.end(`<script>(${studio})(${JSON.stringify(NOISE)}, ${JSON.stringify(CLOUDS)})</script>`)
})
await new Promise((r) => server.listen(0, '127.0.0.1', r))
const home = `http://127.0.0.1:${server.address().port}/`
const edge = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', [
  '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${mkdtempSync(join(tmpdir(), 'skies-'))}`, '--no-first-run', home,
], { stdio: ['ignore', 'ignore', 'pipe'] })
const port = await new Promise((r) => edge.stderr.on('data', (d) => /127\.0\.0\.1:(\d+)/.test(d) && r(RegExp.$1)))
let page
while (!page) {
  await new Promise((r) => setTimeout(r, 200))
  page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.url === home)
}
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((r) => (ws.onopen = r))
let calls = 0
const waiting = new Map()
ws.onmessage = (m) => {
  const d = JSON.parse(m.data)
  waiting.get(d.id)?.(d.result ?? d.error)
}
const cmd = (method, params = {}) => new Promise((r) => (waiting.set(++calls, r), ws.send(JSON.stringify({ id: calls, method, params }))))
const run = async (expression) => {
  const r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description)
  return r.result.value
}
while (!(await run('!!window.paint'))) await new Promise((r) => setTimeout(r, 100))
const failed = await run('window.failed')
if (failed) console.error(failed)

/** The whole picture as floats, in bands of 256 rows. */
async function paint(name, W, H, passes, set) {
  const all = new Float32Array(W * H * 4)
  for (let y = 0; y < H; y += 256) {
    const rows = Math.min(256, H - y)
    if (await run(`paint('${name}', ${W}, ${H}, ${passes}, ${JSON.stringify(set)}, ${y}, ${rows})`)) throw new Error('GL error')
    all.set(new Float32Array(got.buffer.slice(got.byteOffset, got.byteOffset + got.length)), y * W * 4)
  }
  return all
}

const names = args.filter((a) => !a.startsWith('--'))
for (const name of failed ? [] : names.length ? names : [...Object.keys(SKIES), 'puffs']) {
  const t = Date.now()
  const file = OUT + name + (draft ? '.png' : '.webp')
  if (name === 'puffs') {
    // red: sunlight, green: light from all round
    const [W, H] = draft ? [1024, 512] : [2048, 1024]
    const a = await paint(name, W, H, draft ? 2 : 6, { ...SKIES.day, dir: [-0.62, 0.62, -0.48], puffs: 4 })
    const b = Buffer.alloc(W * H * 4)
    for (let i = 0; i < b.length; i += 4) {
      b[i] = 255 * Math.min(1, Math.sqrt(a[i] * 1.6))
      b[i + 1] = 255 * Math.min(1, a[i + 1])
      b[i + 3] = 255 * Math.min(1, a[i + 3])
    }
    const pic = sharp(b, { raw: { width: W, height: H, channels: 4 } })
    await (draft ? pic.png() : pic.webp({ quality: 88, alphaQuality: 90, exact: true })).toFile(file)
  } else {
    const s = SKIES[name]
    const [el, az] = s.sun.map((v) => v * deg)
    const dir = [Math.cos(el) * Math.sin(az), Math.sin(el), Math.cos(el) * Math.cos(az)] // straight ahead is +Z, left is +X
    const [W, H] = draft ? [3072, 768] : [6144, 1536]
    const a = await paint(name, W, H, draft ? 1 : 5, { ...s, dir })
    const b = Buffer.alloc(W * H * 3)
    for (let i = 0, j = 0; i < a.length; i += 4) for (let k = 0; k < 3; k++) b[j++] = Math.max(0, Math.min(255, 255 * Math.sqrt(Math.max(0, a[i + k]) / 8) + Math.random() - 0.5))
    const pic = sharp(b, { raw: { width: W, height: H, channels: 3 } })
    await (draft ? pic.png() : pic.webp({ quality: 96, smartSubsample: true })).toFile(file)
    console.log(name, 'sun', dir.map((v) => +v.toFixed(4)).join(', '))
  }
  console.log(file, Math.round(statSync(file).size / 1024), 'KB', ((Date.now() - t) / 1000).toFixed(0), 's')
}
await Promise.race([cmd('Browser.close'), new Promise((r) => setTimeout(r, 1000))])
process.exit(0)
