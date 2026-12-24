// node uploads.check.mjs   self-check of what the Media tab does to files and links
import assert from 'node:assert'
globalThis.localStorage = { getItem: () => null }
const { withoutPlace, youtubeId } = await import('./src/uploads.ts')

const box = (name, ...inside) => {
  const body = Buffer.concat(inside.map((x) => Buffer.from(x)))
  const head = Buffer.alloc(8)
  head.writeUInt32BE(body.length + 8)
  head.write(name, 4, 'latin1')
  return Buffer.concat([head, body])
}
const long = (name, body) => {
  const head = Buffer.alloc(16)
  head.writeUInt32BE(1)
  head.write(name, 4, 'latin1')
  head.writeBigUInt64BE(BigInt(body.length + 16), 8)
  return Buffer.concat([head, Buffer.from(body)])
}
const film = (meta, udta) =>
  Buffer.concat([
    box('ftyp', 'qt  '),
    long('mdat', 'meta udta moov picture data'),
    box('moov', box('mvhd', '1234'), box('trak', box('tkhd', 'x'), box(udta, 'b')), box(meta, '+48.8577+002.295/'), box(udta, 'place')),
  ])
const clean = Buffer.from(await (await withoutPlace(new Blob([film('meta', 'udta')]))).arrayBuffer())
assert.deepEqual(clean, film('free', 'free'), 'place notes relabelled, everything else untouched')
const broken = Buffer.from([0, 0, 0, 3, 1, 2, 3, 4, 5])
assert.deepEqual(Buffer.from(await (await withoutPlace(new Blob([broken]))).arrayBuffer()), broken)

const id = 'dQw4w9WgXcQ'
for (const link of [`https://youtu.be/${id}?si=x`, `https://www.youtube.com/watch?v=${id}`, `https://m.youtube.com/watch?app=x&v=${id}&t=3`, `youtube.com/shorts/${id}`])
  assert.equal(youtubeId(link), id, link)
for (const link of ['https://example.com/watch?v=' + id, 'hello', 'https://youtu.be/short']) assert.equal(youtubeId(link), undefined, link)
console.log('uploads ok')
