/**
 * Photos and videos. They live in public GitHub repositories of their own, served by GitHub Pages.
 * The key that may write there is published scrambled (key.json, made by media-key.mjs); the family passcode unlocks it.
 */
const API = 'https://api.github.com/repos/ZDargos/'
const HOME = 'https://zdargos.github.io/'
/** Uploads go to the last one. When it is nearly full, create another like it, let the key write to it too, and add it here. */
const REPOS = ['garage-media']
const FULL = 950e6 // GitHub Pages serves up to 1 GB per repository
const PIECE = 33e6 // GitHub accepts 35 MB in one go and refuses 60
const MAX_VIDEO = 100e6
const AUTHOR = { name: 'garage-museum', email: '125515290+ZDargos@users.noreply.github.com' }

type Entry = { id: string; car: string; kind: 'photo' | 'video' | 'youtube'; file?: string; thumb?: string; size?: number; seconds?: number; pieces?: number }
export type Item = Entry & { repo: string }

// --- what the Media tab shows
export type State = { items: Item[] | null; failed: boolean; working: string; problem: string; unlocked: boolean }
let state: State = { items: null, failed: false, working: '', problem: '', unlocked: !!localStorage.getItem('passcode') }
const listeners = new Set<() => void>()
const update = (change: Partial<State>) => {
  state = { ...state, ...change }
  listeners.forEach((f) => f())
}
export const subscribe = (f: () => void) => {
  listeners.add(f)
  return () => void listeners.delete(f)
}
export const snapshot = () => state

/** GitHub Pages takes a minute or more to publish, so this visit's own changes are laid over the list. */
const added: Item[] = []
const removed = new Set<string>()
const local = new Map<string, string>()
export const urlOf = (item: Item, path: string) => local.get(path) ?? `${HOME}${item.repo}/${path}`
const piecesOf = (item: Entry) => (item.pieces ? Array.from({ length: item.pieces }, (_, n) => `${item.file}.${n + 1}`) : [item.file!])

/** A long video is stored in pieces. shortcut: all of it is fetched before it plays; a service worker answering range requests could stream it. */
export async function whole(item: Item, progress: (share: number) => void) {
  const file = item.file!
  if (!item.pieces || local.has(file)) return urlOf(item, file)
  const blobs: Blob[] = []
  for (const path of piecesOf(item)) {
    const r = await fetch(`${HOME}${item.repo}/${path}`)
    if (!r.ok) throw new Error(String(r.status))
    blobs.push(await r.blob())
    progress(blobs.length / item.pieces)
  }
  local.set(file, URL.createObjectURL(new Blob(blobs, { type: file.endsWith('.mov') ? 'video/quicktime' : file.endsWith('.webm') ? 'video/webm' : 'video/mp4' })))
  return local.get(file)!
}

export async function load() {
  try {
    const lists = await Promise.all(
      REPOS.map(async (repo) => {
        const list = (await latest(repo).catch(() => null)) ?? (await published(repo))
        return list.map((e) => ({ ...e, repo }))
      }),
    )
    show(lists.flat())
  } catch {
    update({ failed: true })
  }
}
async function published(repo: string): Promise<Entry[]> {
  const r = await fetch(`${HOME}${repo}/index.json`, { cache: 'no-cache' })
  if (!r.ok) throw new Error(String(r.status))
  return r.json()
}
/** With the passcode, the list comes from the repository itself, which is ahead of the published copy. */
async function latest(repo: string) {
  if (!state.unlocked) return null
  await ready()
  return listAt(repo, 'main')
}
const show = (list: Item[]) => {
  const items = [...list, ...added.filter((a) => !list.some((p) => p.id === a.id))]
  update({ items: items.filter((i) => !removed.has(i.id)), failed: false })
}

// --- the key
class Refused extends Error {
  status: number
  constructor(status: number) {
    super(`GitHub answered ${status}`)
    this.status = status
  }
}
const bytes = (base64: string) => Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))
let token = ''

export async function unlock(passcode: string) {
  const words = passcode.toLowerCase().trim().replace(/[\s-]+/g, ' ')
  const r = await fetch(`${HOME}${REPOS[0]}/key.json`, { cache: 'no-cache' })
  if (!r.ok) throw new Error(r.status === 404 ? 'Uploading has not been set up yet.' : 'Could not check the passcode. Try again in a moment.')
  const box = (await r.json()) as { salt: string; iv: string; data: string; iterations: number }
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(words), 'PBKDF2', false, ['deriveKey'])
  const lock = { name: 'PBKDF2', hash: 'SHA-256', salt: bytes(box.salt), iterations: box.iterations }
  const key = await crypto.subtle.deriveKey(lock, base, { name: 'AES-GCM', length: 256 }, false, ['decrypt'])
  try {
    token = new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: bytes(box.iv) }, key, bytes(box.data)))
  } catch {
    throw new Error('That is not the passcode.')
  }
  localStorage.setItem('passcode', words)
  update({ unlocked: true })
}
/** A stored passcode opens the key again on each visit, so a renewed key needs nothing from the family. */
async function ready() {
  if (token) return
  try {
    await unlock(localStorage.getItem('passcode') ?? '')
  } catch (e) {
    if (e instanceof Error && e.message === 'That is not the passcode.') {
      localStorage.removeItem('passcode')
      update({ unlocked: false })
      throw new Error('The passcode has changed. Enter the new one.')
    }
    throw e
  }
}

// --- writing
async function api<T>(path: string, method = 'GET', body?: unknown, accept = 'application/vnd.github+json'): Promise<T> {
  const r = await fetch(API + path, {
    method,
    cache: 'no-store', // GitHub lets browsers keep answers for a minute, which would hide another phone's upload
    headers: { Authorization: `Bearer ${token}`, Accept: accept },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!r.ok) throw new Refused(r.status)
  return r.json()
}

const base64 = (part: Blob) =>
  new Promise<string>((done, fail) => {
    const reader = new FileReader()
    reader.onload = () => done((reader.result as string).split(',')[1] ?? '')
    reader.onerror = () => fail(new Error('The file could not be read.'))
    reader.readAsDataURL(part)
  })

/** Sends one file and gives back GitHub's name for it. Encoded piece by piece, so a long video fits in a phone's memory. */
async function send(repo: string, file: Blob, progress: (share: number) => void) {
  const step = 3 * 2 ** 20 // a multiple of 3, so the pieces join up
  const parts: Blob[] = [new Blob(['{"encoding":"base64","content":"'])]
  for (let at = 0; at < file.size; at += step) parts.push(new Blob([await base64(file.slice(at, at + step))]))
  parts.push(new Blob(['"}']))
  return new Promise<string>((done, fail) => {
    const x = new XMLHttpRequest() // fetch cannot report upload progress
    x.open('POST', `${API}${repo}/git/blobs`)
    x.setRequestHeader('Authorization', `Bearer ${token}`)
    x.setRequestHeader('Content-Type', 'application/json')
    x.upload.onprogress = (e) => progress(e.loaded / e.total)
    x.onload = () => (x.status === 201 ? done(JSON.parse(x.responseText).sha) : fail(new Refused(x.status)))
    x.onerror = () => fail(new Error('The connection was lost.'))
    x.send(new Blob(parts))
  })
}

const listAt = (repo: string, ref: string) => api<Entry[]>(`${repo}/contents/index.json?ref=${ref}`, 'GET', undefined, 'application/vnd.github.raw+json')

type Change = { path: string; sha: string | null }
/** Changes files and the list together. If another phone was faster, starts again from its version. */
async function commit(repo: string, message: string, files: Change[], edit: (list: Entry[]) => Entry[] | null, forget = false) {
  for (let tries = 1; ; tries++) {
    const head = async () => (await api<{ object: { sha: string } }>(`${repo}/git/ref/heads/main`)).object.sha
    const parent = await head()
    const list = edit(await listAt(repo, parent))
    if (!list) return
    const { tree } = await api<{ tree: { sha: string } }>(`${repo}/git/commits/${parent}`)
    const file = { mode: '100644', type: 'blob' }
    const next = await api<{ sha: string }>(`${repo}/git/trees`, 'POST', {
      base_tree: tree.sha,
      tree: [...files.map((f) => ({ ...f, ...file })), { ...file, path: 'index.json', content: JSON.stringify(list, null, 1) + '\n' }],
    })
    // forget: start the history afresh, so a removed photo does not stay in it
    const made = await api<{ sha: string }>(`${repo}/git/commits`, 'POST', { message, tree: next.sha, parents: forget ? [] : [parent], author: AUTHOR })
    // shortcut: an upload finishing in the instant between this check and the next call would be lost; GitHub's GraphQL updateRefs could rule it out
    if (forget && (await head()) !== parent) continue
    try {
      return void (await api(`${repo}/git/refs/heads/main`, 'PATCH', { sha: made.sha, force: forget }))
    } catch (e) {
      if (!(e instanceof Refused && (e.status === 422 || e.status === 409)) || tries === 5) throw e
    }
  }
}

const reason = (e: unknown) => {
  if (e instanceof Refused) {
    if (e.status === 401) return 'The upload key has expired and needs renewing.'
    if (e.status === 403 || e.status === 429) return 'GitHub is not accepting uploads right now. Try again later.'
    return `GitHub refused it (${e.status}).`
  }
  return e instanceof TypeError ? 'No connection. Try again when you are online.' : e instanceof Error ? e.message : 'Something went wrong.'
}

/** Runs one job at a time, keeps the phone awake meanwhile, and puts any problem on screen. */
async function job(working: string, work: () => Promise<string[] | void>) {
  if (state.working) return
  update({ working, problem: '' })
  const awake = await navigator.wakeLock?.request('screen').catch(() => null)
  let problem = ''
  try {
    await ready()
    problem = ((await work()) ?? []).join(' ')
  } catch (e) {
    if (e instanceof Refused && e.status === 401) token = '' // fetch a renewed key next time
    problem = reason(e)
  }
  awake?.release()
  update({ working: '', problem })
}

const newId = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
const finish = (items: Item[]) => {
  added.push(...items)
  update({ items: [...(state.items ?? []), ...items] })
}

export const upload = (car: string, files: File[]) =>
  job('Preparing', async () => {
    const repo = REPOS[REPOS.length - 1]
    const problems: string[] = []
    const changes: Change[] = []
    const items: Item[] = []
    let used = (state.items ?? []).reduce((sum, i) => sum + (i.repo === repo ? (i.size ?? 0) : 0), 0)
    for (const [n, file] of files.entries()) {
      const label = files.length > 1 ? `${n + 1} of ${files.length}` : ''
      try {
        update({ working: `Preparing ${label}` })
        const ready = file.type.startsWith('video/') ? await video(file) : await photo(file)
        const size = ready.body.size + (ready.thumb?.size ?? 0)
        if (used + size > FULL) throw new Error('The photo store is full. It needs a second repository.')
        const id = newId()
        const item: Item = { id, car, kind: ready.kind, repo, size, seconds: ready.seconds, file: `media/${car}/${id}.${ready.ext}` }
        const { body } = ready
        if (body.size > PIECE) item.pieces = Math.ceil(body.size / PIECE)
        const sent: Change[] = []
        for (const [n, path] of piecesOf(item).entries()) {
          const piece = body.slice(n * PIECE, (n + 1) * PIECE)
          const show = (share: number) => update({ working: `Uploading ${label} ${Math.round(((n * PIECE + share * piece.size) / body.size) * 100)}%` })
          sent.push({ path, sha: await send(repo, piece, show) })
        }
        if (ready.thumb) {
          item.thumb = `media/${car}/${id}.thumb.jpg`
          sent.push({ path: item.thumb, sha: await send(repo, ready.thumb, () => {}) })
          local.set(item.thumb, URL.createObjectURL(ready.thumb))
        }
        changes.push(...sent)
        local.set(item.file!, URL.createObjectURL(body))
        items.push(item)
        used += size
      } catch (e) {
        problems.push(`${file.name}: ${reason(e)}`)
        if (e instanceof Refused) break
      }
    }
    if (items.length) {
      update({ working: 'Saving' })
      await commit(repo, `Add ${items.length} to ${car}`, changes, (list) => [...list, ...items.map(({ repo: _, ...entry }) => entry)])
      finish(items)
    }
    return problems
  })

export const addYouTube = (car: string, link: string) =>
  job('Saving', async () => {
    const video = youtubeId(link)
    if (!video) throw new Error('That is not a YouTube link.')
    const repo = REPOS[REPOS.length - 1]
    const entry: Entry = { id: newId(), car, kind: 'youtube', file: video }
    await commit(repo, `Add a YouTube video to ${car}`, [], (list) => [...list, entry])
    finish([{ ...entry, repo }])
  })

export const remove = (item: Item) =>
  job('Removing', async () => {
    const files = item.kind === 'youtube' ? [] : [...piecesOf(item), ...(item.thumb ? [item.thumb] : [])].map((path) => ({ path, sha: null }))
    const without = (list: Entry[]) => (list.some((e) => e.id === item.id) ? list.filter((e) => e.id !== item.id) : null)
    await commit(item.repo, 'Remove one', files, without, true)
    removed.add(item.id)
    update({ items: (state.items ?? []).filter((i) => i.id !== item.id) })
  })

// --- getting files ready
type Ready = { kind: 'photo' | 'video'; body: Blob; ext: string; thumb?: Blob; seconds?: number }

/** Draws it at most `most` pixels long. Drawing afresh also drops where the photo was taken. */
function picture(source: CanvasImageSource, width: number, height: number, most: number, quality: number) {
  const scale = Math.min(1, most / Math.max(width, height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(width * scale)
  canvas.height = Math.round(height * scale)
  canvas.getContext('2d')!.drawImage(source, 0, 0, canvas.width, canvas.height)
  return new Promise<Blob>((done, fail) => canvas.toBlob((b) => (b ? done(b) : fail(new Error('This photo could not be prepared.'))), 'image/jpeg', quality))
}

async function photo(file: File): Promise<Ready> {
  const img = new Image()
  img.src = URL.createObjectURL(file)
  try {
    await img.decode()
    const [w, h] = [img.naturalWidth, img.naturalHeight]
    return { kind: 'photo', ext: 'jpg', body: await picture(img, w, h, 2560, 0.85), thumb: await picture(img, w, h, 480, 0.75) }
  } catch {
    throw new Error('This kind of photo cannot be opened here.')
  } finally {
    URL.revokeObjectURL(img.src)
  }
}

async function video(file: File): Promise<Ready> {
  if (file.size > MAX_VIDEO)
    throw new Error(`This video is ${Math.round(file.size / 1e6)} MB and the limit is ${MAX_VIDEO / 1e6}. Trim it, or put it on YouTube and add the link.`)
  const ext = { 'video/mp4': 'mp4', 'video/quicktime': 'mov', 'video/webm': 'webm' }[file.type]
  if (!ext) throw new Error('This kind of video is not supported. Use MP4 or MOV.')
  const body = ext === 'webm' ? file : await withoutPlace(file)
  return { kind: 'video', ext, body, ...(await still(file)) }
}

/** A picture from the start of the video. Not every browser can open every video; then the tile stays plain. */
async function still(file: File): Promise<{ thumb?: Blob; seconds?: number }> {
  const v = document.createElement('video')
  v.muted = true
  v.playsInline = true
  v.preload = 'auto'
  v.src = URL.createObjectURL(file)
  try {
    const shown = new Promise<void>((done, fail) => {
      v.onerror = () => fail(v.error)
      v.onseeked = () => done()
      v.onloadeddata = () => (v.currentTime = Math.min(0.5, v.duration / 2))
      setTimeout(fail, 8000)
    })
    v.load()
    await shown
    return { thumb: await picture(v, v.videoWidth, v.videoHeight, 480, 0.75), seconds: Math.round(v.duration) }
  } catch {
    return {}
  } finally {
    URL.revokeObjectURL(v.src)
  }
}

/** Phones write where a video was filmed into its "moov" box. Relabelling those notes as free space hides them and moves nothing. */
export async function withoutPlace(file: Blob): Promise<Blob> {
  const free = new TextEncoder().encode('free')
  const cuts: number[] = []
  const walk = async (from: number, end: number, inside: boolean) => {
    for (let at = from; at + 8 <= end; ) {
      const head = new DataView(await file.slice(at, at + 16).arrayBuffer())
      const name = String.fromCharCode(...new Uint8Array(head.buffer, 4, 4))
      let size = head.getUint32(0)
      const start = size === 1 ? 16 : 8
      if (size === 1) size = Number(head.getBigUint64(8))
      if (size === 0) size = end - at
      if (size < start) return
      if (inside && (name === 'meta' || name === 'udta')) cuts.push(at + 4)
      else if (name === 'moov' || (inside && name === 'trak')) await walk(at + start, at + size, true)
      at += size
    }
  }
  await walk(0, file.size, false)
  const parts: BlobPart[] = []
  let done = 0
  for (const at of cuts) {
    parts.push(file.slice(done, at), free)
    done = at + 4
  }
  return new Blob([...parts, file.slice(done)], { type: file.type })
}

export const youtubeId = (link: string) => /(?:youtu\.be\/|youtube\.com\/(?:watch\?(?:.*&)?v=|shorts\/|live\/|embed\/))([\w-]{11})/.exec(link)?.[1]
