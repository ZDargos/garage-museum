import { vehicles } from './vehicles'

// Must match the runtime cache name in vite.config.ts.
const CACHE = 'vehicles'

/**
 * The service worker precaches the app and showroom. Vehicles are fetched here one by one, so a
 * collection of 30 can resume after a dropped connection instead of failing as one big install.
 */
export async function saveVehicles(onProgress: (saved: number, total: number) => void) {
  const total = vehicles.length
  if (!('caches' in window) || !import.meta.env.PROD) return
  navigator.storage?.persist?.().catch(() => {})
  await navigator.serviceWorker.ready
  const cache = await caches.open(CACHE)
  const wanted = new Set<string>()
  let saved = 0
  onProgress(0, total)
  for (const v of vehicles) {
    const urls = [v.modelUrl, v.lightUrl, v.shadowUrl, v.thumbUrl].map((u) => new URL(u, location.href).href)
    urls.forEach((u) => wanted.add(u))
    try {
      for (const u of urls) if (!(await cache.match(u, { ignoreVary: true }))) await cache.add(u)
      onProgress(++saved, total)
    } catch {
      // offline or storage full: keep what we have, the next launch tries again
    }
  }
  // file names carry a content hash, so anything not listed is an older version
  if (saved === total) for (const r of await cache.keys()) if (!wanted.has(r.url)) await cache.delete(r)
}
