import { useEffect, useRef } from 'react'

const METAL = (
  <defs>
    <linearGradient id="alloy" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stopColor="#f4f5f5" />
      <stop offset="0.45" stopColor="#a9adb0" />
      <stop offset="0.55" stopColor="#7c8185" />
      <stop offset="1" stopColor="#c9cccd" />
    </linearGradient>
    <linearGradient id="hide" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#4a4e52" />
      <stop offset="0.5" stopColor="#202326" />
      <stop offset="1" stopColor="#101213" />
    </linearGradient>
  </defs>
)

/** A flat-bottomed racing wheel. */
export function Wheel() {
  const rim = 'M31 128 A66 66 0 1 1 129 128 Q126 131 121 131 L39 131 Q34 131 31 128 Z'
  return (
    <svg viewBox="0 0 160 160" aria-hidden="true">
      {METAL}
      <path d="M21 74 L62 70 L62 92 L22 96 Z M139 74 L98 70 L98 92 L138 96 Z M69 96 L91 96 L88 128 L72 128 Z" fill="url(#alloy)" stroke="#0b0c0d" strokeWidth="1.5" />
      <path d="M30 84h24M106 84h24M80 104v16" stroke="#0b0c0d" strokeWidth="5" strokeLinecap="round" opacity="0.55" />
      <path d={rim} fill="none" stroke="#08090a" strokeWidth="21" />
      <path d={rim} fill="none" stroke="url(#hide)" strokeWidth="17" />
      <path d={rim} fill="none" stroke="#fff" strokeWidth="1" strokeDasharray="2.5 3.5" opacity="0.3" />
      <path d="M17.5 62 A66 66 0 0 0 17.5 98 M142.500 62 A66 66 0 0 1 142.500 98" fill="none" stroke="#5d6266" strokeWidth="17" />
      <path d="M74 14.500 A66 66 0 0 1 86 14.500" fill="none" stroke="var(--signal)" strokeWidth="17" />
      <circle cx="80" cy="82" r="21" fill="url(#hide)" stroke="url(#alloy)" strokeWidth="3" />
      <path d="M71 88 L77 74 H89 L83 88 Z" fill="var(--signal)" />
      {[[49, 78], [49, 88], [111, 78], [111, 88]].map(([x, y]) => (
        <circle key={`${x}${y}`} cx={x} cy={y} r="3" fill={y < 80 ? 'var(--brass)' : '#e8e8e4'} stroke="#0b0c0d" />
      ))}
    </svg>
  )
}

/** The handlebars of a motorcycle, from the saddle. */
export function Bars() {
  return (
    <svg viewBox="0 0 200 110" aria-hidden="true">
      {METAL}
      <path d="M22 62 Q60 56 78 44 H122 Q140 56 178 62" fill="none" stroke="#08090a" strokeWidth="13" strokeLinecap="round" />
      <path d="M22 62 Q60 56 78 44 H122 Q140 56 178 62" fill="none" stroke="url(#alloy)" strokeWidth="9" strokeLinecap="round" />
      <path d="M12 47 Q38 39 62 40 M188 47 Q162 39 138 40" fill="none" stroke="url(#alloy)" strokeWidth="5" strokeLinecap="round" />
      <path d="M12 64 L48 58 M188 64 L152 58" stroke="#08090a" strokeWidth="21" strokeLinecap="round" />
      <path d="M12 64 L48 58 M188 64 L152 58" stroke="url(#hide)" strokeWidth="17" strokeLinecap="round" />
      <path d="M12 64 L48 58 M188 64 L152 58" stroke="#fff" strokeWidth="13" strokeDasharray="1 5" opacity="0.14" />
      <path d="M74 32 H126 L118 78 Q100 90 82 78 Z" fill="url(#hide)" stroke="#08090a" strokeWidth="2" />
      <circle cx="100" cy="52" r="14" fill="#0b0c0d" stroke="url(#alloy)" strokeWidth="3" />
      <path d="M100 52 L108 44" stroke="var(--signal)" strokeWidth="3" strokeLinecap="round" />
      <circle cx="84" cy="38" r="4" fill="url(#alloy)" />
      <circle cx="116" cy="38" r="4" fill="url(#alloy)" />
      <circle cx="100" cy="76" r="5" fill="var(--brass)" stroke="#0b0c0d" />
    </svg>
  )
}

/** A drilled metal pedal that tips under the thumb. */
export function Pedal({ name, kind, press }: { name: string; kind: 'gas' | 'brake'; press: (on: boolean) => void }) {
  const gas = kind === 'gas'
  const shape = gas ? 'M22 6 H62 Q72 6 74 17 L84 122 Q85 136 72 136 H26 Q13 136 13 123 L11 18 Q11 6 22 6 Z' : 'M16 8 H92 Q104 8 104 20 L99 72 Q98 84 86 84 H22 Q10 84 9 72 L4 20 Q4 8 16 8 Z'
  const studs = gas ? [28, 50, 72].flatMap((y) => [0, 1, 2].map((i) => [27 + i * 17 + y * 0.03, y])) : [30].flatMap((y) => [0, 1, 2, 3, 4].map((i) => [22 + i * 16, y]))
  const hold = (e: React.PointerEvent<HTMLElement>, on: boolean) => {
    e.currentTarget.toggleAttribute('data-held', on)
    press(on)
  }
  return (
    <button
      className={`pedal ${kind}`}
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId)
        hold(e, true)
      }}
      onPointerUp={(e) => hold(e, false)}
      onPointerCancel={(e) => hold(e, false)}
      onContextMenu={(e) => e.preventDefault()}
    >
      <svg viewBox={gas ? '0 0 96 142' : '0 0 108 92'} aria-hidden="true">
        {METAL}
        <path d={shape} fill="url(#alloy)" stroke="#0b0c0d" strokeWidth="2.5" />
        <path d={shape} fill="none" stroke="#fff" strokeWidth="1.2" opacity="0.6" transform={gas ? 'translate(4.5 6) scale(0.91)' : 'translate(4.800 4) scale(0.91)'} />
        {studs.map(([x, y]) => (
          <circle key={`${x} ${y}`} cx={x} cy={y} r="5.500" fill="#17191b" stroke="#fff" strokeOpacity="0.35" />
        ))}
      </svg>
      <span>{name}</span>
    </button>
  )
}

/** The bottle that pushes. */
export function Nitro({ press }: { press: (on: boolean) => void }) {
  const hold = (e: React.PointerEvent<HTMLElement>, on: boolean) => {
    e.currentTarget.toggleAttribute('data-held', on)
    press(on)
  }
  return (
    <button
      className="pedal nitro"
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId)
        hold(e, true)
      }}
      onPointerUp={(e) => hold(e, false)}
      onPointerCancel={(e) => hold(e, false)}
      onContextMenu={(e) => e.preventDefault()}
    >
      <svg viewBox="0 0 96 96" aria-hidden="true">
        {METAL}
        <circle cx="48" cy="48" r="45" fill="url(#alloy)" stroke="#0b0c0d" strokeWidth="2.5" />
        <circle cx="48" cy="48" r="36" fill="#0c3a66" stroke="#0b0c0d" strokeWidth="2" />
        <circle cx="48" cy="48" r="33" fill="none" stroke="#4fc3ff" strokeWidth="2.5" />
        <path d="M50 17 L31 48 H45 L42 66 L64 36 H50 Z" fill="#e9f7ff" />
      </svg>
      <span>Nitro</span>
    </button>
  )
}

const TOP = 200 // mph at the end of the dial
const on = (mph: number, r: number) => {
  const a = ((mph / TOP) * 240 - 210) * (Math.PI / 180)
  return `${(80 + r * Math.cos(a)).toFixed(1)} ${(80 + r * Math.sin(a)).toFixed(1)}`
}

export function Dial({ speed }: { speed: () => number }) {
  const number = useRef<SVGTextElement>(null)
  const hand = useRef<SVGGElement>(null)
  useEffect(() => {
    let raf = 0
    const read = () => {
      raf = requestAnimationFrame(read)
      const mph = Math.abs(speed()) * 2.237
      const text = String(Math.round(mph))
      if (number.current && number.current.textContent !== text) number.current.textContent = text
      hand.current?.setAttribute('transform', `rotate(${((Math.min(mph, TOP * 1.03) / TOP) * 240 - 120).toFixed(1)} 80 80)`)
    }
    read()
    return () => cancelAnimationFrame(raf)
  }, [])
  return (
    <svg className="dial" viewBox="0 0 160 132" role="img" aria-label="Speedometer">
      <circle cx="80" cy="80" r="76" fill="rgb(11 12 13 / 0.72)" />
      <path d={`M${on(0, 71)} A71 71 0 1 1 ${on(TOP, 71)}`} fill="none" stroke="#35383b" strokeWidth="3" />
      <path d={`M${on(160, 71)} A71 71 0 0 1 ${on(TOP, 71)}`} fill="none" stroke="var(--signal)" strokeWidth="5" />
      {Array.from({ length: 21 }, (_, i) => (
        <path key={i} d={`M${on(i * 10, i % 2 ? 64 : 59)} L${on(i * 10, 69)}`} stroke={i > 15 ? '#ff8478' : 'var(--chalk)'} strokeWidth={i % 2 ? 1.2 : 2.4} />
      ))}
      <g ref={hand}>
        <path d="M78 46 L80 13 L82 46 Z" fill="var(--signal)" stroke="#ff6a5c" strokeWidth="1" />
      </g>
      <text ref={number} x="80" y="94" textAnchor="middle">
        0
      </text>
      <text className="unit" x="80" y="112" textAnchor="middle">
        mph
      </text>
    </svg>
  )
}