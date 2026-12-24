import { useEffect, useRef, useState } from 'react'
import type { Trip } from './trip'

const REACH = 64 // pixels of thumb travel for full lock
const KEYS: Record<string, 'left' | 'right' | 'gas' | 'brake'> = { ArrowLeft: 'left', a: 'left', ArrowRight: 'right', d: 'right', ArrowUp: 'gas', w: 'gas', ArrowDown: 'brake', s: 'brake', ' ': 'brake' }

/** What lies over the race track: speed, steering for the left thumb, pedals for the right one. Touching any of them takes over from the autopilot. */
export function Controls({ trip, portrait, back }: { trip: Trip; portrait: boolean; back: () => void }) {
  const [auto, setAuto] = useState(trip.auto)
  const speed = useRef<HTMLSpanElement>(null)
  const knob = useRef<HTMLElement>(null)
  const from = useRef<number | null>(null)

  const drive = (on: boolean) => {
    trip.auto = on
    if (on) Object.assign(trip.input, { steer: 0, gas: 0, brake: 0 })
    setAuto(on)
  }
  const steer = (v: number) => {
    trip.input.steer = Math.max(-1, Math.min(1, v))
    if (knob.current) knob.current.style.translate = `${-trip.input.steer * REACH}px 0`
  }

  useEffect(() => {
    const t = setInterval(() => {
      if (speed.current) speed.current.textContent = String(Math.round(Math.abs(trip.speed) * 2.237))
    }, 80)
    return () => clearInterval(t)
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
    }
    addEventListener('keydown', key)
    addEventListener('keyup', key)
    return () => {
      removeEventListener('keydown', key)
      removeEventListener('keyup', key)
    }
  }, [trip])

  const along = (e: React.PointerEvent) => (portrait ? e.clientY : e.clientX)
  const pedal = (what: 'gas' | 'brake', name: string) => {
    const press = (on: number) => (e: React.PointerEvent) => {
      if (on) {
        e.currentTarget.setPointerCapture(e.pointerId)
        if (trip.auto) drive(false)
      }
      if (!trip.auto) trip.input[what] = on
    }
    return (
      <button className={`pedal ${what}`} onPointerDown={press(1)} onPointerUp={press(0)} onPointerCancel={press(0)} onContextMenu={(e) => e.preventDefault()}>
        {name}
      </button>
    )
  }

  return (
    <div className="controls">
      <div className="heads">
        <button onClick={back}>Back to garage</button>
        <button aria-pressed={auto} onClick={() => drive(!auto)}>
          Autodrive {auto ? 'on' : 'off'}
        </button>
      </div>
      <p className="speed">
        <span ref={speed}>0</span> mph
      </p>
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
        onPointerUp={() => {
          from.current = null
          steer(0)
        }}
        onPointerCancel={() => {
          from.current = null
          steer(0)
        }}
      >
        <div className="track">
          <i ref={knob} />
        </div>
        <span>Slide to steer</span>
      </div>
      <div className="pedals">
        {pedal('brake', 'Brake')}
        {pedal('gas', 'Gas')}
      </div>
    </div>
  )
}
