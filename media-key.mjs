// Publishes the upload key for the Media tab, scrambled with the family passcode. Run: node media-key.mjs
// The key is a fine-grained GitHub token that may only write to garage-media. It is never stored readable anywhere.
import { randomInt, webcrypto as crypto } from 'node:crypto'
import { createInterface } from 'node:readline'
import { Writable } from 'node:stream'

const API = 'https://api.github.com/repos/ZDargos/'
const WORDS = `acorn amber anchor apple apron arrow atlas autumn badge bagel bamboo banjo barrel basket beacon beaver
bell bench berry birch biscuit blanket blossom bonfire border bottle boulder bridge bronze bucket buffalo butter
button cabin cactus camel candle canoe canyon carbon carpet carrot castle cedar cello cherry chimney cinder
circus clover cobalt cocoa comet compass copper coral cotton cougar cradle crater cricket crystal cypress daisy
dancer denim desert diamond dolphin domino donkey dragon drum eagle easel echo eclipse elbow ember engine
falcon feather fender ferry fiddle flannel flute forest fossil fountain fox galaxy garden garlic gecko ginger
glacier goblet gravel guitar hammer harbor harvest hazel helmet heron hickory honey horizon hornet iceberg igloo
indigo island ivory jacket jasmine jelly jigsaw jungle juniper kayak kettle kitten koala ladder lagoon lantern
laurel lemon leopard lilac lizard lobster locket lotus lumber magnet mango maple marble meadow melon mint mirror
mitten monsoon moose mosaic muffin mustard napkin nectar needle nickel noodle nutmeg oasis ocean olive onion
opal orbit orchard otter oyster paddle panda papaya parrot pasta peach peanut pebble pelican pencil pepper piano
pickle pigeon pillow pine planet plum pocket polar poppy prairie pretzel puffin pumpkin puzzle quartz quilt
rabbit raccoon radish raft raven ribbon river rocket rooster saddle saffron salmon sandal satin saturn scarf
shadow silver sketch sparrow spruce squid`.split(/\s+/)

const base64 = (b) => Buffer.from(b).toString('base64')
const tidy = (p) => p.toLowerCase().trim().replace(/[\s-]+/g, ' ') // the app does the same

async function keyFrom(passcode, salt, iterations) {
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(passcode), 'PBKDF2', false, ['deriveKey'])
  return crypto.subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt'])
}

/** Hides what is typed unless `show`. */
function ask(question, show) {
  if (!show) process.stdout.write(question)
  const quiet = new Writable({ write: (_c, _e, done) => done() })
  const line = createInterface({ input: process.stdin, output: show ? process.stdout : quiet, terminal: process.stdin.isTTY })
  return new Promise((done) =>
    line.question(show ? question : '', (text) => {
      line.close()
      if (!show) console.log()
      done(text.trim())
    }),
  )
}
const stop = (why) => {
  console.log(`\n${why}\nNothing was published.`)
  process.exit(1)
}

if (new Set(WORDS).size !== WORDS.length || WORDS.length < 200) throw new Error(`word list: ${WORDS.length}`)

console.log('\nPaste the key from GitHub, then press Enter. It stays hidden while you paste.')
const token = await ask('Key: ')
if (!token.startsWith('github_pat_')) stop('That is not a fine-grained key; those start with github_pat_.')

const call = (path, method = 'GET', body) =>
  fetch(API + path, { method, headers: { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json' }, body: body && JSON.stringify(body) })
const probe = { encoding: 'utf-8', content: 'key check' }
const [media, museum] = await Promise.all([call('garage-media/git/blobs', 'POST', probe), call('garage-museum/git/blobs', 'POST', probe)])
if (museum.ok) stop('This key can also change the museum itself. Make one that is limited to garage-media.')
if (!media.ok) stop(`This key cannot write to garage-media (GitHub answered ${media.status}). Check the repository and the Contents permission.`)

console.log('\nPress Enter for a new passcode. If you are only renewing the key, type the current passcode to keep it.')
const typed = tidy(await ask('Passcode: ', true))
if (typed && typed.split(' ').length < 6) stop('The passcode needs at least six words, because the scrambled key is public.')
const passcode = typed || Array.from({ length: 6 }, () => WORDS[randomInt(WORDS.length)]).join(' ')

const iterations = 1_000_000
const salt = crypto.getRandomValues(new Uint8Array(16))
const iv = crypto.getRandomValues(new Uint8Array(12))
const data = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, await keyFrom(passcode, salt, iterations), new TextEncoder().encode(token))
const back = await crypto.subtle.decrypt({ name: 'AES-GCM', iv }, await keyFrom(passcode, salt, iterations), data)
if (new TextDecoder().decode(back) !== token) throw new Error('The scrambled key does not open again.')

const old = await call('garage-media/contents/key.json')
const saved = await call('garage-media/contents/key.json', 'PUT', {
  message: 'Upload key',
  content: base64(JSON.stringify({ iterations, salt: base64(salt), iv: base64(iv), data: base64(data) }) + '\n'),
  sha: old.ok ? (await old.json()).sha : undefined,
  committer: { name: 'garage-museum', email: '125515290+ZDargos@users.noreply.github.com' },
})
if (!saved.ok) stop(`GitHub answered ${saved.status} when saving the key.`)

const ends = media.headers.get('github-authentication-token-expiration')
console.log(`\nDone. The Media tab accepts uploads in about a minute.\n\n    Passcode:  ${passcode}\n`)
console.log(ends ? `The key ends on ${ends.slice(0, 10)}. Run this again with a new one before then.\n` : 'The key has no end date.\n')
process.exit(0) // the terminal's input would otherwise keep it waiting
