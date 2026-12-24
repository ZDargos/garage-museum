import { useEffect, useRef, useState } from 'react'
import { Bars, Dial, Nitro, Pedal, Wheel } from './Cockpit'
import type { Trip } from './trip'

const REACH = 64 // pixels of thumb travel for full lock
const KEYS: Record<string, 'left' | 'right' | 'gas' | 'brake' | 'nitro'> = { ArrowLeft: 'left', a: 'left', ArrowRight: 'right', d: 'right', ArrowUp: 'gas', w: 'gas', ArrowDown: 'brake', s: 'brake', ' ': 'brake', Shift: 'nitro' }

/** What lies over the race track and the stunt games: speed, steering for the left thumb, pedals for the right one. Touching any of them takes over from the autopilot. */
export function Controls({ trip, portrait, back, again }: { trip: Trip; portrait: boolean; back: () => void; again: () => void }) {
  const [auto, setAuto] = useState(trip.auto)
  const helm = useRef<HTMLDivElement>(null)
  const from = useRef<number | null>(null)

  const drive = (on: boolean) => {
    trip.auto = on
    if (on) Object.assign(trip.input, { steer: 0, gas: 0, brake: 0 })
    setAuto(on)
  }
  const steer = (v: number) => (trip.input.steer = Math.max(-1, Math.min(1, v)))

  // the wheel shows what the vehicle does, whoever drives
  useEffect(() => {
    let raf = 0
    const turn = () => {
      raf = requestAnimationFrame(turn)
      if (helm.current) helm.current.style.rotate = `${(-((trip.driver ?? trip.stunt)?.steer ?? 0) * (trip.bike ? 32 : 105)).toFixed(1)}deg`
    }
    turn()
    return () => cancelAnimationFrame(raf)
  }, [trip])

  useEffect(() => {
    const held = new Set<string>()
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') return e.type === 'keydown' ? back() : undefined
      const what = KEYS[e.key] ?? KEYS[e.key.toLowerCase()]
      if (!what || e.ctrlKey || e.metaKey || (e.key === ' ' && e.target instanceof HTMLButtonElement)) return
      e.preventDefault()
      if (e.type === 'keyup') held.delete(what)
      else {
        held.add(what)
        if (trip.auto) drive(false)
      }
      if (trip.auto) return
      steer(Number(held.has('left')) - Number(held.has('right')))
      trip.input.gas = Number(held.has('gas'))
      trip.input.brake = Number(held.has('brake'))
      trip.input.nitro = held.has('nitro')
    }
    addEventListener('keydown', key)
    addEventListener('keyup', key)
    return () => {
      removeEventListener('keydown', key)
      removeEventListener('keyup', key)
    }
  }, [trip])

  const along = (e: React.PointerEvent) => (portrait ? e.clientY : e.clientX)
  const press = (what: 'gas' | 'brake') => (on: boolean) => {
    if (on && trip.auto) drive(false)
    if (!trip.auto) trip.input[what] = Number(on)
  }
  const straight = () => {
    from.current = null
    steer(0)
  }

  return (
    <div className="controls">
      <div className="heads">
        <button className="knob" onClick={back}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M3 20V9l9-5 9 5v11M7 20v-8h10v8M7 15h10M7 18h10" />
          </svg>
          Back to garage
        </button>
        {trip.play === 'race' ? (
          <button className="knob" aria-pressed={auto} onClick={() => drive(!auto)}>
            Autodrive {auto ? 'on' : 'off'}
            <i />
          </button>
        ) : (
          <button className="knob" onClick={again}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M5 12a7 7 0 1 0 2.500-5.400M8 2.500V7H3.500" />
            </svg>
            Restart
          </button>
        )}
      </div>
      <div
        className="steer"
        role="slider"
        aria-label="Steering"
        aria-valuemin={-1}
        aria-valuemax={1}
        aria-valuenow={0}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId)
          from.current = along(e)
          drive(false)
          steer(0)
        }}
        onPointerMove={(e) => from.current !== null && steer((from.current - along(e)) / REACH)}
        onPointerUp={straight}
        onPointerCancel={straight}
      >
        <div className={trip.bike ? 'helm bars' : 'helm'} ref={helm}>
          {trip.bike ? <Bars /> : <Wheel />}
        </div>
      </div>
      <Dial speed={() => trip.speed} />
      {trip.play !== 'race' && <Nitro press={(on) => (trip.input.nitro = on)} />}
      <div className="pedals">
        <Pedal name="Brake" kind="brake" press={press('brake')} />
        <Pedal name="Gas" kind="gas" press={press('gas')} />
      </div>
    </div>
  )
}