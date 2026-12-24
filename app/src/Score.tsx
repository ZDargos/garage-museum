import { useEffect, useRef, useState } from 'react'
import { attempt, clock, entry, finish, say } from './records'
import type { Result } from './stunt'
import type { Trip } from './trip'

type Done = { result: Result; record: boolean; before?: number; place: number }

/** What the player needs to know: the clock or the distance at the top, short messages, and the result at the end. */
export function Score({ trip, id, again, ranking, menu, back }: { trip: Trip; id: string; again: () => void; ranking: () => void; menu: () => void; back: () => void }) {
  const { play } = trip
  const [best, setBest] = useState(() => entry(play, id))
  const [done, setDone] = useState<Done | null>(null)
  const [word, setWord] = useState<{ text: string; good: boolean; n: number } | null>(play === 'race' ? null : { text: 'Press gas when the light turns green', good: true, n: 0 })
  const big = useRef<HTMLElement>(null)
  const small = useRef<HTMLElement>(null)
  const tank = useRef<HTMLElement>(null)

  useEffect(() => {
    let n = 0
    const tell = (text: string, good = true) => setWord({ text, good, n: ++n })
    let left: ReturnType<typeof setTimeout>
    trip.hear = (e) => {
      const mine = entry(play, id)
      if (e.kind === 'lap') {
        // the clock starts anew at the line; the lap behind it counts if nobody else drove any of it
        if (e.time !== undefined) {
          if (!e.own) tell(`${clock(e.time)} with autodrive, not counted`, false)
          else {
            const { record, before } = finish('race', id, e.time)
            tell(record ? `${clock(e.time)}, new best lap` : `${clock(e.time)}, ${(e.time - before!).toFixed(3)} s behind your best`, record)
            if (record) trip.celebrate()
          }
        }
        if (e.next) attempt('race', id)
        setBest(entry(play, id))
      }
      if (e.kind === 'go' || e.kind === 'early') {
        attempt(play, id)
        if (e.kind === 'early') tell('Too early, the wheels spin', false)
        else if (e.perfect) tell('Perfect start')
      }
      if (e.kind === 'land' && e.flips && !trip.stunt?.result?.valid) tell(`${e.flips > 1 ? `${e.flips} flips` : 'Flip'}, landed`)
      else if (e.kind === 'land' && e.clean && play === 'bridge') tell('Clean landing, nitro up')
      if (e.kind === 'back') tell('Back to the last ring', false)
      if (e.kind === 'mark' && play === 'bridge' && e.n % 5 === 0) tell(`${e.n} gaps`)
      if (e.kind === 'mark' && play === 'loop') {
        const was = mine.splits?.[e.n - 1]
        if (was === undefined) tell(clock(e.time))
        else tell(`${e.time <= was ? '−' : '+'}${Math.abs(e.time - was).toFixed(2)} s`, e.time <= was)
      }
      if (e.kind === 'end') {
        const result = trip.stunt!.result!
        const { valid, score, reach, flips, gaps } = result
        const said = valid
          ? finish(play, id, score, play === 'jump' ? { more: reach, flips, row: reach } : play === 'bridge' ? { more: gaps } : { splits: [...trip.stunt!.splits] })
          : { record: false, before: mine.best, place: 0 }
        if (said.record) trip.celebrate()
        // time to see the fireworks
        left = setTimeout(() => setDone({ result, ...said }), said.record ? 900 : 250)
      }
    }
    let raf = 0
    const put = (el: HTMLElement | null, text: string) => el && el.textContent !== text && (el.textContent = text)
    const read = () => {
      raf = requestAnimationFrame(read)
      const { stunt, driver } = trip
      if (driver) put(big.current, driver.lap === undefined ? '0:00.000' : clock(driver.lap))
      if (!stunt) return
      if (tank.current) tank.current.style.scale = `${stunt.nitro.toFixed(3)} 1`
      if (play === 'loop') put(big.current, clock(stunt.result?.score ?? Math.max(0, stunt.clock)))
      if (play === 'bridge') {
        put(big.current, `${stunt.gaps} gap${stunt.gaps === 1 ? '' : 's'}`)
        const near = stunt.s - stunt.front
        put(small.current, stunt.clock > 2.5 && near < 70 ? 'The bridge is falling right behind you' : `${Math.round(stunt.s * 3.281).toLocaleString('en-US')} ft`)
      }
      if (play === 'jump') {
        const flown = stunt.flown
        put(big.current, flown ? `${flown} ft` : `${stunt.row} buses`)
        put(small.current, flown ? `${stunt.buses} of ${stunt.row} buses` : 'Clear the whole row')
      }
    }
    read()
    return () => {
      trip.hear = undefined
      clearTimeout(left)
      cancelAnimationFrame(raf)
    }
  }, [trip])

  const retry = () => {
    setDone(null)
    setWord(null)
    setBest(entry(play, id))
    again()
  }
  useEffect(() => {
    if (!done) return
    const key = (e: KeyboardEvent) => e.key === 'Enter' && !(e.target instanceof HTMLButtonElement) && retry()
    addEventListener('keydown', key)
    return () => removeEventListener('keydown', key)
  }, [done])

  return (
    <>
      <div className="score">
        <strong ref={big} />
        <span ref={small}>{best.best === undefined ? 'No best yet' : `Best ${say(play, best.best)}`}</span>
        {play !== 'race' && (
          <div className="tank" aria-label="Nitro left">
            <i ref={tank} />
          </div>
        )}
      </div>
      {word && !done && (
        <p key={word.n} className={word.n ? (word.good ? 'word' : 'word bad') : 'word first'} role="status">
          <span>{word.text}</span>
        </p>
      )}
      {done && (
        <div className="verdict" role="dialog" aria-label="Result">
          <div className="sheet-in">
            <h2>{headline(trip, done)}</h2>
            <p className="figure">{done.result.valid ? say(play, done.result.score) : 'No score'}</p>
            <p>{detail(trip, done)}</p>
            <div className="go">
              <button className="slant hot" autoFocus onClick={retry}>
                <span>Go again</span>
              </button>
              <button className="slant" onClick={ranking}>
                <span>Leaderboard</span>
              </button>
              <button className="slant" onClick={menu}>
                <span>Menu</span>
              </button>
              <button className="slant" onClick={back}>
                <span>Back to garage</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}

function headline({ play, stunt }: Trip, { result, record }: Done) {
  if (!result.valid) return 'Wrecked'
  if (record) return 'New best'
  if (play === 'jump') return result.why ? 'Not quite over' : 'Row cleared'
  if (play === 'bridge') return result.why ? 'Down you go' : 'You reached the end'
  return stunt ? 'Finished' : ''
}

function detail({ play }: Trip, { result, before, place }: Done) {
  const { valid, feet, reach, flips, gaps } = result
  const parts: string[] = []
  if (!valid) return 'A jump only counts when you land on your wheels.'
  if (play === 'jump') {
    parts.push(`${feet} ft through the air${flips ? ` and ${flips} flip${flips > 1 ? 's' : ''}` : ''}.`)
    parts.push(result.why ? `The row was too long: your flight reached over ${reach} buses.` : `Next time ${Math.min(170, (reach ?? 0) + 1)} buses are waiting.`)
  }
  if (play === 'bridge') parts.push(`${gaps} gap${gaps === 1 ? '' : 's'} cleared.`)
  if (before !== undefined) parts.push(`Your best before: ${say(play, before)}.`)
  if (place) parts.push(`This vehicle is number ${place} on the leaderboard.`)
  return parts.join(' ')
}
