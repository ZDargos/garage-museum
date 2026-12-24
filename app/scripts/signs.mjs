// Draws the race track's picture sheet: advertising boards of invented brands, brake boards, pit garages, windows, concrete, tyres.
// node scripts/signs.mjs            writes public/track/props.webp; blender/track.py knows the cells by the same numbers (CELLS)
import fs from 'node:fs'
import sharp from 'sharp'

const S = 2048
const out = []
const put = (x, y, w, h, body) => out.push(`<svg x="${x}" y="${y}" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">${body}</svg>`)
const text = (t, x, y, size, fill, more = '') => `<text x="${x}" y="${y}" font-size="${size}" fill="${fill}" text-anchor="middle" dominant-baseline="central" ${more}>${t}</text>`
const F = { heavy: 'font-family="Arial Black" font-weight="900"', thin: 'font-family="Bahnschrift" font-weight="600"', it: 'font-family="Arial Black" font-style="italic" font-weight="900"', serif: 'font-family="Georgia" font-weight="700"' }

// twelve boards of 512 x 128
const ads = [
  ['#c1121f', `<path d="M0 128 90 0h40L40 128z" fill="#fff" opacity=".9"/>${text('NIGHT GARAGE', 300, 66, 46, '#fff', F.it)}`],
  ['#f4f4f2', `<circle cx="70" cy="64" r="34" fill="none" stroke="#0b3d91" stroke-width="14"/>${text('VOLTRIC', 300, 66, 66, '#0b3d91', F.heavy)}`],
  ['#101214', `<path d="M36 96 76 32l40 64z" fill="#ffb703"/>${text('APEXA TYRES', 312, 66, 44, '#ffb703', F.it)}`],
  ['#0a7d4f', text('Hollis &amp; Wren', 256, 66, 62, '#f3e9c9', F.serif)],
  ['#ffd000', `<path d="M0 0h70L30 128H0zM512 128h-70L482 0h30z" fill="#111"/>${text('TORQLINE', 256, 66, 66, '#111', F.it)}`],
  ['#12264f', `${text('meridian', 280, 60, 72, '#fff', F.thin)}<path d="M40 64h70M52 44h46M52 84h46" stroke="#38bdf8" stroke-width="9"/>`],
  ['#e9ecef', `<rect width="512" height="18" fill="#d00000"/><rect y="110" width="512" height="18" fill="#d00000"/>${text('REDLINE OIL CO', 256, 66, 48, '#1b1b1b', F.heavy)}`],
  ['#ef6c00', text('KESTREL', 256, 66, 74, '#fff', F.it)],
  ['#1c1c1e', `${text('41 MUSEUM', 256, 66, 60, '#f5f5f5', F.heavy)}<path d="M20 104h472" stroke="#c1121f" stroke-width="8"/>`],
  ['#0091ad', `${text('AQUIFER', 256, 58, 60, '#fff', F.thin)}<path d="M100 100q26-18 52 0t52 0 52 0 52 0 52 0 52 0" fill="none" stroke="#fff" stroke-width="7"/>`],
  ['#ffffff', `${text('PISTON', 140, 66, 50, '#c1121f', F.it)}${text('PRESS', 385, 66, 50, '#222', F.it)}`],
  ['#3a0ca3', text('NOVALUX', 256, 66, 72, '#ffe66d', F.heavy)],
]
ads.forEach(([bg, body], i) => put((i % 4) * 512, Math.floor(i / 4) * 128, 512, 128, `<rect width="512" height="128" fill="${bg}"/>${body}`))

// two banners of 1024 x 256 for the gantry and the bridge
put(0, 384, 1024, 256, `<rect width="1024" height="256" fill="#111315"/><rect y="236" width="1024" height="20" fill="#c1121f"/>${text('GARAGE GRAND PRIX', 512, 122, 76, '#fff', F.it)}`)
put(1024, 384, 1024, 256, `<rect width="1024" height="256" fill="#c1121f"/><path d="M0 256 160 0h60L60 256z" fill="#fff" opacity=".18"/>${text('NIGHT GARAGE', 560, 128, 96, '#fff', F.it)}`)

// a pit garage of 512 x 512, looking in through the open door
{
  let b = `<rect width="512" height="512" fill="#d5d8da"/><rect x="28" y="92" width="456" height="420" fill="#0d0f11"/>`
  b += `<defs><linearGradient id="in" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f7fbff"/><stop offset=".25" stop-color="#8e979f"/><stop offset="1" stop-color="#3a4047"/></linearGradient></defs>`
  b += `<path d="M28 92h456l-70 70H98z" fill="#59626b"/><path d="M28 512 98 400h316l70 112z" fill="#7d858c"/><rect x="98" y="162" width="316" height="238" fill="url(#in)"/><path d="M28 92l70 70v238L28 512zM484 92l-70 70v238l70 112z" fill="#5a636c"/>`
  b += `<path d="M130 172h252M130 184h252" stroke="#fff" stroke-width="6"/><rect x="120" y="300" width="120" height="92" fill="#a81c22"/><path d="M120 322h120M120 344h120M120 366h120" stroke="#5e0e12" stroke-width="3"/><rect x="262" y="210" width="130" height="74" fill="#0b2239"/><path d="M272 270l26-30 24 14 30-32 30 20" stroke="#4cc9f0" stroke-width="4" fill="none"/>`
  for (const x of [280, 320, 360]) b += `<ellipse cx="${x}" cy="380" rx="17" ry="22" fill="#121212"/><ellipse cx="${x}" cy="380" rx="8" ry="11" fill="#c9a227"/>`
  b += `<rect y="0" width="512" height="86" fill="#1b1e21"/><rect y="82" width="512" height="8" fill="#c1121f"/>`
  put(0, 640, 512, 512, b)
}
// the glazed upper floor, 512 x 256
{
  let b = `<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8fa9bd"/><stop offset=".55" stop-color="#48596a"/><stop offset="1" stop-color="#1b2229"/></linearGradient></defs><rect width="512" height="256" fill="#e4e6e7"/><rect y="24" width="512" height="196" fill="url(#g)"/>`
  for (let x = 0; x <= 512; x += 128) b += `<rect x="${x - 4}" y="24" width="8" height="196" fill="#2a2e32"/>`
  b += `<rect y="150" width="512" height="5" fill="#2a2e32"/><path d="M20 210 110 34h40L60 210zM300 210 390 34h22L322 210z" fill="#fff" opacity=".13"/><rect y="220" width="512" height="4" fill="#666"/>`
  put(512, 640, 512, 256, b)
}
// a screen, 512 x 256
put(512, 896, 512, 256, `<rect width="512" height="256" fill="#06090d"/><rect x="10" y="10" width="492" height="236" fill="#12305a"/><path d="M10 246 200 96l80 50 100-84 122 90v94z" fill="#274b7d"/>${text('LAP LEADER', 256, 70, 40, '#fff', F.thin)}${text('41', 256, 150, 110, '#ffd000', F.it)}`)
// concrete, 512 x 512
{
  let b = `<rect width="512" height="512" fill="#b4b1aa"/>`
  b += '<filter id="soft"><feGaussianBlur stdDeviation="16"/></filter><g filter="url(#soft)">'
  for (let i = 0; i < 90; i++) b += `<ellipse cx="${(i * 197) % 512}" cy="${(i * 313) % 512}" rx="${20 + ((i * 37) % 70)}" ry="${10 + ((i * 53) % 50)}" fill="${i % 2 ? '#000' : '#fff'}" opacity=".05"/>`
  b += '</g>'
  for (let i = 0; i < 26; i++) b += `<rect x="${(i * 83) % 512}" y="0" width="${2 + (i % 5)}" height="${60 + ((i * 71) % 300)}" fill="#3a352c" opacity=".08"/>`
  b += `<rect y="488" width="512" height="24" fill="#2b2a28" opacity=".35"/>`
  put(1024, 640, 512, 512, b)
}
// a stack of five tyres, 512 x 512, wrapped round a column
{
  let b = `<rect width="512" height="512" fill="#0c0c0d"/><defs><linearGradient id="t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#050505"/><stop offset=".18" stop-color="#3a3a3c"/><stop offset=".5" stop-color="#2a2a2c"/><stop offset=".82" stop-color="#1d1d1f"/><stop offset="1" stop-color="#030303"/></linearGradient></defs>`
  for (let i = 0; i < 5; i++) {
    const y = i * 102.4
    b += `<rect y="${y}" width="512" height="102.4" fill="url(#t)"/>`
    for (let x = 0; x < 512; x += 32) b += `<path d="M${x} ${y + 24}l12 26-12 26" stroke="#0b0b0b" stroke-width="5" fill="none"/>`
    b += `<path d="M0 ${y + 51}h512" stroke="#0e0e0e" stroke-width="5"/>`
  }
  put(1536, 640, 512, 512, b)
}
// brake boards of 128 x 192
;['200', '150', '100', '50'].forEach((n, i) => put(i * 128, 1152, 128, 192, `<rect width="128" height="192" fill="#f6f6f4"/><rect width="128" height="14" fill="#c1121f"/><rect y="178" width="128" height="14" fill="#c1121f"/>${text(n, 64, 98, n.length > 2 ? 58 : 76, '#111', F.heavy)}`))
// corrugated steel 256 x 192, plain white 128 x 192, chequers 128 x 192
{
  let b = ''
  for (let x = 0; x < 256; x += 32) b += `<rect x="${x}" width="12" height="192" fill="#e6e8ea"/><rect x="${x + 12}" width="4" height="192" fill="#8d9296"/><rect x="${x + 16}" width="12" height="192" fill="#b8bdc1"/><rect x="${x + 28}" width="4" height="192" fill="#f7f7f7"/>`
  put(512, 1152, 256, 192, b)
  put(768, 1152, 128, 192, `<rect width="128" height="192" fill="#fff"/>`)
  let c = '<rect width="128" height="192" fill="#f5f5f5"/>'
  for (let y = 0; y < 6; y++) for (let x = 0; x < 4; x++) if ((x + y) % 2) c += `<rect x="${x * 32}" y="${y * 32}" width="32" height="32" fill="#111"/>`
  put(896, 1152, 128, 192, c)
}
// three-wave steel rail, 512 x 192
put(1024, 1152, 512, 192, `<defs><linearGradient id="r" x1="0" y1="0" x2="0" y2="1">${[0, 1, 2].map((i) => `<stop offset="${i / 3}" stop-color="#5d6266"/><stop offset="${i / 3 + 0.1}" stop-color="#e3e6e8"/><stop offset="${i / 3 + 0.2}" stop-color="#a3a8ac"/><stop offset="${i / 3 + 0.33}" stop-color="#4b4f53"/>`).join('')}</linearGradient></defs><rect width="512" height="192" fill="url(#r)"/><rect x="250" width="4" height="192" fill="#33373a" opacity=".6"/><circle cx="240" cy="40" r="5" fill="#333"/><circle cx="264" cy="40" r="5" fill="#333"/><circle cx="240" cy="150" r="5" fill="#333"/><circle cx="264" cy="150" r="5" fill="#333"/>`)

const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${S}" height="1344" viewBox="0 0 ${S} 1344">${out.join('')}</svg>`
const noise = await sharp({ create: { width: S, height: 1344, channels: 3, background: '#808080', noise: { type: 'gaussian', mean: 128, sigma: 9 } } }).png().toBuffer()
fs.mkdirSync('public/track', { recursive: true })
await sharp(Buffer.from(svg)).composite([{ input: noise, blend: 'soft-light' }]).removeAlpha().webp({ quality: 88 }).toFile('public/track/props.webp')
console.log('props.webp', Math.round(fs.statSync('public/track/props.webp').size / 1024), 'KB')
