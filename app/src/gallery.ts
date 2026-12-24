/** Photos and videos, kept only in this browser's own storage on this device. Nothing is sent anywhere. */
export type Item = { id: string; car: string; kind: 'photo' | 'video'; file: Blob; thumb?: Blob; seconds?: number }

export type State = { items: Item[] | null; working: string; problem: string }
let state: State = { items: null, working: '', problem: '' }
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

/** Opened afresh each time: an iPhone drops the connection while the app is in the background. */
async function store<T>(mode: IDBTransactionMode, use: (media: IDBObjectStore) => IDBRequest<T>) {
  const db = await new Promise<IDBDatabase>((done, fail) => {
    const r = indexedDB.open('garage-museum', 1)
    r.onupgradeneeded = () => r.result.createObjectStore('media', { keyPath: 'id' })
    r.onsuccess = () => done(r.result)
    r.onerror = () => fail(r.error)
  })
  try {
    return await new Promise<T>((done, fail) => {
      const t = db.transaction('media', mode, { durability: 'strict' })
      const r = use(t.objectStore('media'))
      t.oncomplete = () => done(r.result)
      t.onabort = () => fail(t.error ?? r.error)
    })
  } finally {
    db.close()
  }
}

export async function load() {
  try {
    update({ items: await store('readonly', (m) => m.getAll()) }) // oldest first, since ids begin with the time
  } catch {
    update({ items: [], problem: 'This browser does not allow the app to keep photos.' })
  }
}

const urls = new Map<string, string>()
export function urlOf(item: Item, part: 'file' | 'thumb') {
  const key = `${item.id} ${part}`
  if (!urls.has(key) && item[part]) urls.set(key, URL.createObjectURL(item[part]))
  return urls.get(key)
}

export async function add(car: string, files: File[]) {
  if (state.working) return
  navigator.storage?.persist?.().catch(() => {}) // asks the browser not to clear these when space runs low
  const problems: string[] = []
  for (const [n, file] of files.entries()) {
    update({ working: files.length > 1 ? `Saving ${n + 1} of ${files.length}` : 'Saving', problem: '' })
    try {
      const id = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
      const item: Item = { id, car, file, ...(file.type.startsWith('video/') ? await film(file) : await photo(file)) }
      await store('readwrite', (m) => m.add(item))
      // show the saved copy, not the original, and only once its last byte can be read
      const saved: Item = await store('readonly', (m) => m.get(id))
      if (saved.file.size !== file.size || (await saved.file.slice(-1).arrayBuffer()).byteLength !== 1) throw new Error('It could not be saved.')
      update({ items: [...(state.items ?? []), saved] })
    } catch (e) {
      const full = e instanceof DOMException && e.name === 'QuotaExceededError'
      problems.push(`${file.name}: ${full ? 'There is not enough free space.' : e instanceof Error && e.message ? e.message : 'It could not be saved.'}`)
    }
  }
  update({ working: '', problem: problems.join(' ') })
}

export async function remove(item: Item) {
  try {
    await store('readwrite', (m) => m.delete(item.id))
  } catch {
    return update({ problem: 'It could not be removed. Try again.' })
  }
  for (const part of ['file', 'thumb']) {
    URL.revokeObjectURL(urls.get(`${item.id} ${part}`) ?? '')
    urls.delete(`${item.id} ${part}`)
  }
  update({ items: (state.items ?? []).filter((i) => i.id !== item.id), problem: '' })
}

// --- small pictures for the list
function small(source: CanvasImageSource, width: number, height: number) {
  const scale = Math.min(1, 480 / Math.max(width, height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(width * scale)
  canvas.height = Math.round(height * scale)
  canvas.getContext('2d')!.drawImage(source, 0, 0, canvas.width, canvas.height)
  return new Promise<Blob | undefined>((done) => canvas.toBlob((b) => done(b ?? undefined), 'image/jpeg', 0.75))
}

async function photo(file: File): Promise<Pick<Item, 'kind' | 'thumb'>> {
  const img = new Image()
  img.src = URL.createObjectURL(file)
  try {
    await img.decode()
    return { kind: 'photo', thumb: await small(img, img.naturalWidth, img.naturalHeight) }
  } catch {
    throw new Error('This kind of photo cannot be opened here.')
  } finally {
    URL.revokeObjectURL(img.src)
  }
}

/** A picture from the start of the video. Without one the tile stays plain. */
async function film(file: File): Promise<Pick<Item, 'kind' | 'thumb' | 'seconds'>> {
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
    return { kind: 'video', thumb: await small(v, v.videoWidth, v.videoHeight), seconds: Math.round(v.duration) }
  } catch {
    return { kind: 'video' }
  } finally {
    URL.revokeObjectURL(v.src)
  }
}
