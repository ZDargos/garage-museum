import type { Game } from './stunt'

/** What a drive can be: laps of the race track, or one of the three stunt games. */
export type Play = 'race' | Game
/** best: seconds on the track and in the loops, points in the jump, feet on the bridge. more: buses cleared, or gaps. */
export type Entry = { tries: number; best?: number; more?: number; flips?: number; splits?: number[]; row?: number }

export const PLAYS: { id: Play; name: string; goal: string; how: string; unit: string; more?: string }[] = [
  { id: 'race', name: 'Race track', goal: 'Set the fastest lap.', how: 'The clock restarts each time you cross the finish line. A lap counts when you drive all of it yourself.', unit: 'Best lap' },
  { id: 'jump', name: 'Bus jump', goal: 'Fly over a row of buses.', how: 'Every row you clear brings a longer one. Let go in the air, then press gas to flip back or brake to flip forward: 100 points for each flip you land.', unit: 'Points', more: 'Buses' },
  { id: 'bridge', name: 'Skybridge', goal: 'Outrun a falling bridge.', how: 'Each gap is wider than the last, and the road drops away behind you. Hit the blue pads and land straight to earn nitro.', unit: 'Distance', more: 'Gaps' },
  { id: 'loop', name: 'Loop rush', goal: 'Beat the clock through the loops.', how: 'Loops, a corkscrew, a wall and a leap. Scraping the edge costs speed; falling sends you back to the last ring.', unit: 'Best time' },
]
export const timed = (play: Play) => play === 'race' || play === 'loop'

const KEY = 'records'
type All = Partial<Record<Play, Record<string, Entry>>>
const read = (): All => {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '{}') ?? {}
  } catch {
    return {}
  }
}
const write = (all: All) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(all))
  } catch {
    // storage full: the run still counts on screen
  }
}

export const entry = (play: Play, id: string): Entry => read()[play]?.[id] ?? { tries: 0 }

/** One more attempt, counted as soon as it begins. */
export function attempt(play: Play, id: string) {
  const all = read()
  const e = ((all[play] ??= {})[id] ??= { tries: 0 })
  e.tries++
  write(all)
}

/** Keeps a finished run if it is this vehicle's best; says whether it is, and its place among all vehicles. */
export function finish(play: Play, id: string, score: number, extra: Omit<Entry, 'tries' | 'best' | 'row'> & { row?: number } = {}) {
  const all = read()
  const e = ((all[play] ??= {})[id] ??= { tries: 1 })
  if (extra.row) e.row = Math.max(e.row ?? 0, extra.row)
  const record = e.best === undefined || (timed(play) ? score < e.best : score > e.best)
  const before = e.best
  if (record) Object.assign(e, { ...extra, row: e.row, best: score })
  write(all)
  return { record, before, place: board(play).findIndex((r) => r.id === id) + 1 }
}

/** Everyone who has a result, best first. */
export function board(play: Play) {
  const sign = timed(play) ? 1 : -1
  return Object.entries(read()[play] ?? {})
    .filter(([, e]) => e.best !== undefined)
    .map(([id, e]) => ({ id, ...e, best: e.best! }))
    .sort((a, b) => sign * (a.best - b.best))
}

export function clock(seconds: number) {
  const ms = Math.round(seconds * 1000)
  const [m, s] = [Math.floor(ms / 60000), (ms % 60000) / 1000]
  return `${m}:${s.toFixed(3).padStart(6, '0')}`
}
export const say = (play: Play, v: number) => (timed(play) ? clock(v) : play === 'bridge' ? `${v.toLocaleString('en-US')} ft` : v.toLocaleString('en-US'))
