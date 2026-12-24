import { memo, useCallback, useEffect, useEffectEvent, useRef, useState } from 'react'
import { Controls } from './Controls'
import { machine } from './driver'
import { Media, Viewer } from './Media'
import { Board, Menu } from './Menu'
import { Score } from './Score'
import { Garage, STYLES, type Style } from './garage'
import { board, entry, type Play } from './records'
import { Showroom, type Quality } from './scene'
import type { Setup, Stage } from './trip'
import { vehicles, type Vehicle } from './vehicles'
import { saveVehicles } from './offline'

const TABS = ['Specs', 'Ownership', 'Media', 'Notes'] as const
const OWNERSHIP = [
  ['owner', 'Owner'],
  ['acquired', 'Acquired'],
  ['owned', 'Owned for'],
  ['mileage', 'Mileage'],
  ['color', 'Color'],
  ['status', 'Status'],
] as const

const assets = (v: Vehicle) => ({ model: v.modelUrl, light: v.lightUrl, shadow: v.shadowUrl, yaw: v.yaw, dist: v.dist, aim: v.aim })

/** The next row of buses is one longer than this vehicle has cleared; its best jump and the best of all are drawn on the ground. */
function setup(car: Vehicle): Setup {
  const mine = entry('jump', car.id)
  const [first] = board('jump')
  const lines = []
  const feet = (e: { best?: number; flips?: number }) => (e.best ?? 0) - 100 * (e.flips ?? 0)
  if (mine.best !== undefined) lines.push({ feet: feet(mine), name: 'Your best', colour: '#ff5a48' })
  if (first && first.id !== car.id) lines.push({ feet: feet(first), name: vehicles.find((v) => v.id === first.id)?.model ?? 'Best of all', colour: '#e8cf8a' })
  return { row: Math.min(170, Math.max(30, (mine.row ?? 0) + 1)), lines }
}

const read = (key: string, fallback: string) => localStorage.getItem(key) ?? fallback

function useStored(key: string, fallback: string) {
  const [value, set] = useState(() => read(key, fallback))
  useEffect(() => localStorage.setItem(key, value), [key, value])
  return [value, set] as const
}

/** Not scrollIntoView: while the strip is hidden in Inspect, that would scroll the whole page to reach it. */
function centre(tile: HTMLElement | null) {
  const strip = tile?.parentElement
  if (strip) strip.scrollLeft = tile.offsetLeft - (strip.clientWidth - tile.clientWidth) / 2
}

/** iPhones often have rotation locked. In portrait the whole app is turned, so it is always landscape. */
function usePortrait() {
  const query = '(orientation: portrait) and (pointer: coarse)'
  const [portrait, set] = useState(() => matchMedia(query).matches)
  useEffect(() => {
    const m = matchMedia(query)
    const on = () => set(m.matches)
    m.addEventListener('change', on)
    return () => m.removeEventListener('change', on)
  }, [])
  return portrait
}

export default function App() {
  const canvas = useRef<HTMLCanvasElement>(null)
  const stage = useRef<HTMLDivElement>(null)
  const room = useRef<Showroom>(null)
  const [index, setIndex] = useState(() => Math.max(0, vehicles.findIndex((v) => v.id === read('vehicle', ''))))
  const [ready, setReady] = useState(false)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [tab, setTab] = useState<(typeof TABS)[number]>('Specs')
  const [inspect, setInspect] = useState(false)
  const [settings, setSettings] = useState(false)
  const [viewing, setViewing] = useState('')
  const [trip, setTrip] = useState<Stage | 'waiting' | ''>('') // how far a drive has got
  const [notice, setNotice] = useState('')
  const [play, setPlay] = useStored('play', 'race') // what was driven last
  const [open, setOpen] = useState<'menu' | 'board' | ''>('')
  const [round, setRound] = useState(0) // attempts on this trip; each starts with a clean scoreboard
  const [garage, setGarage] = useStored('garage', 'night')
  const [quality, setQuality] = useStored('quality', 'high')
  const [rotate, setRotate] = useStored('rotate', 'off')
  const [saved, setSaved] = useState<[number, number] | null>(null)
  const portrait = usePortrait()
  const car = vehicles[index]

  useEffect(() => {
    const walk = garage in STYLES
    const s = walk ? new Garage(canvas.current!, garage as Style, vehicles.map(assets)) : new Showroom(canvas.current!)
    room.current = s
    setReady(false)
    setBusy(true)
    setError('')
    if (import.meta.env.DEV) Object.assign(window, { showroom: s })
    const fit = new ResizeObserver(() => {
      s.resize(stage.current!.clientWidth, stage.current!.clientHeight)
      cover()
    })
    fit.observe(stage.current!)
    s.loadRoom().then(
      () => room.current === s && setReady(true),
      () => room.current === s && setError('The showroom could not load. Check your connection and reopen the app.'),
    )
    return () => {
      fit.disconnect()
      room.current = null
      s.dispose()
    }
  }, [garage])

  // the collection is saved once the first vehicle stands there, so that it does not slow that one down
  const saving = useRef(false)
  useEffect(() => {
    if (busy || saving.current) return
    saving.current = true
    saveVehicles((done, total) => setSaved([done, total]))
  }, [busy])

  useEffect(() => {
    if (!ready) return
    if (!car) return setBusy(false)
    let current = true
    const s = room.current
    const walk = s instanceof Garage
    if (!walk) setBusy(true)
    setError('')
    localStorage.setItem('vehicle', car.id)
    // the single showroom swaps vehicles behind a closed curtain; in the others the camera travels
    const wait = new Promise((r) => setTimeout(r, walk ? 0 : 260))
    wait
      .then(() => (current ? s?.show(assets(car), index) : undefined))
      .then(
        () => current && setBusy(false),
        () => {
          if (!current) return
          setBusy(true)
          setError(`${car.model} is not saved on this phone yet. Connect to the internet and select it again.`)
        },
      )
    return () => void (current = false)
  }, [ready, car, index])

  useEffect(() => room.current?.setQuality(quality as Quality), [quality, ready])
  useEffect(() => {
    if (!room.current) return
    room.current.autoRotate = rotate === 'on'
    room.current.wake()
  }, [rotate, ready])
  const bare = inspect || !!trip
  useEffect(() => room.current?.setInset(bare ? 0 : 0.25, bare ? 0 : 0.12), [bare, ready])
  // what lies behind the solid bars is not drawn; they take 0.35 s to slide in
  const cover = useEffectEvent(() => {
    const height = (bar: string) => document.querySelector<HTMLElement>(bar)?.offsetHeight ?? 0
    if (bare || !ready) room.current?.setCover(0, 0)
    else room.current?.setCover(height('.top') && height('.top') - 1, height('.strip') + height('.bar') - 1)
  })
  useEffect(() => {
    const t = setTimeout(cover, bare ? 0 : 450)
    return () => clearTimeout(t)
  }, [bare, ready])

  const step = useCallback((d: number) => setIndex((i) => (i + d + vehicles.length) % vehicles.length), [])

  const drive = (what: Play) => {
    setPlay(what)
    setOpen('')
    if (trip === 'track' && room.current?.trip?.play === what && what !== 'race') return again()
    if (trip) room.current?.comeBack() // from one game to another
    setTrip('waiting')
    setNotice('')
    void room.current?.drive(car.id, car.spots, machine(car, car.spots.wheels), what, setup(car), (stage) => {
      if (stage !== 'failed') return setTrip(stage)
      room.current?.comeBack()
      setTrip('')
      setNotice('That could not open. Try again; the first time needs internet.')
    })
  }
  const again = () => {
    room.current?.trip?.again(setup(car))
    setRound((n) => n + 1)
  }
  const comeBack = useCallback(() => {
    setOpen('')
    setTrip('dark')
    setTimeout(() => {
      room.current?.comeBack()
      setTrip('')
    }, 260) // once the curtain has closed
  }, [])

  // --- touch: one finger turns the vehicle, two fingers zoom, a double tap resets, a tap on a door, lid or pop-up headlamp opens or closes it
  const touches = useRef(new Map<number, { x: number; y: number }>())
  const pinch = useRef(0)
  const lastTap = useRef(0)
  const travel = useRef(0) // pixels since the first finger came down
  const local = (dx: number, dy: number): [number, number] => (portrait ? [dy, -dx] : [dx, dy])
  const spread = () => {
    const [a, b] = [...touches.current.values()]
    return Math.hypot(a.x - b.x, a.y - b.y)
  }
  const down = (e: React.PointerEvent) => {
    e.currentTarget.setPointerCapture(e.pointerId)
    touches.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
    if (touches.current.size === 1) travel.current = 0
    if (touches.current.size === 2) {
      pinch.current = spread()
      travel.current = Infinity
    }
  }
  const move = (e: React.PointerEvent) => {
    const p = touches.current.get(e.pointerId)
    if (!p) return
    const d = local(e.clientX - p.x, e.clientY - p.y)
    travel.current += Math.hypot(...d)
    touches.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
    if (touches.current.size === 1) room.current?.rotate(...d)
    else if (touches.current.size === 2) {
      const now = spread()
      room.current?.zoom(pinch.current / now)
      pinch.current = now
    }
  }
  const up = (e: React.PointerEvent) => {
    if (!touches.current.delete(e.pointerId)) return
    if (touches.current.size) return
    room.current?.release()
    if (e.type !== 'pointerup') return
    const { left, right, top, width, height } = e.currentTarget.getBoundingClientRect()
    const [x, y] = portrait ? [(e.clientY - top) / height, (right - e.clientX) / width] : [(e.clientX - left) / width, (e.clientY - top) / height]
    if (travel.current < 10 && room.current?.tap(x, y)) return
    if (e.timeStamp - lastTap.current < 280) room.current?.reset()
    lastTap.current = e.timeStamp
  }

  const key = (e: React.KeyboardEvent) => {
    const act: Record<string, () => void> = {
      ArrowLeft: () => room.current?.rotate(-24, 0),
      ArrowRight: () => room.current?.rotate(24, 0),
      ArrowUp: () => room.current?.zoom(0.92),
      ArrowDown: () => room.current?.zoom(1.08),
      Enter: () => room.current?.toggleAll(),
    }
    if (act[e.key]) {
      e.preventDefault()
      act[e.key]()
    }
  }

  return (
    <div className={`app ${portrait ? 'turned' : ''} ${inspect ? 'inspect' : ''} ${trip ? 'away' : ''}`}>
      <div className="stage" ref={stage}>
        <canvas
          key={garage}
          ref={canvas}
          tabIndex={0}
          role="img"
          aria-label={car ? `3D view of the ${car.year} ${car.make} ${car.model}. Arrow keys rotate and zoom.${car.opens ? ` Enter opens or closes the ${car.opens}.` : ''}` : 'Empty showroom'}
          onPointerDown={down}
          onPointerMove={move}
          onPointerUp={up}
          onPointerCancel={up}
          onWheel={(e) => room.current?.zoom(1 + e.deltaY * 0.001)}
          onKeyDown={key}
        />
        <div className={`curtain ${busy || trip === 'dark' ? 'closed' : ''}`} aria-hidden={!busy}>
          <p role="status">{error || (busy ? 'Bringing it in' : '')}</p>
        </div>
      </div>
      {trip === 'track' && (
        <div inert={!!open}>
          <Controls key={`c${round}`} trip={room.current!.trip!} portrait={portrait} back={comeBack} again={again} />
          <Score key={`s${round}`} trip={room.current!.trip!} id={car.id} again={again} ranking={() => setOpen('board')} menu={() => setOpen('menu')} back={comeBack} />
        </div>
      )}
      {open === 'menu' && <Menu car={car} first={play as Play} start={drive} close={trip ? comeBack : () => setOpen('')} />}
      {open === 'board' && <Board car={car} first={play as Play} close={() => setOpen('')} />}

      {car && (
        <header className="top">
          <span className="make">{car.make}</span>
          <h1>
            <small>
              {car.year} {car.make}
            </small>
            {car.model}
          </h1>
          <p className="class">{car.category}</p>
        </header>
      )}

      {car && (
        <aside className="panel" inert={bare}>
          <div className="tabs" role="tablist">
            {TABS.map((t) => (
              <button key={t} role="tab" aria-selected={t === tab} onClick={() => setTab(t)}>
                {t}
              </button>
            ))}
          </div>
          <div className="sheet" role="tabpanel" aria-label={tab}>
            {tab === 'Specs' && <Specs car={car} />}
            {tab === 'Ownership' && (
              <dl className="rows">
                {OWNERSHIP.map(([k, label]) => (
                  <div key={k}>
                    <dt>{label}</dt>
                    <dd className={car.ownership[k] ? '' : 'blank'}>{car.ownership[k] || 'Not recorded'}</dd>
                  </div>
                ))}
              </dl>
            )}
            {tab === 'Media' && <Media car={car.id} open={setViewing} />}
            {tab === 'Notes' && <p className={car.notes ? 'notes' : 'notes blank'}>{car.notes || 'No notes for this one yet.'}</p>}
          </div>
        </aside>
      )}

      <nav className="strip" aria-label="Collection" inert={bare}>
        {vehicles.map((v, i) => (
          <Tile key={v.id} v={v} i={i} current={i === index} select={setIndex} />
        ))}
        {Array.from({ length: Math.max(0, 6 - vehicles.length) }, (_, i) => (
          <div key={i} className="tile bay">
            Open bay
          </div>
        ))}
      </nav>

      <footer className="bar" inert={!!trip}>
        <span>
          {index + 1} of {vehicles.length}
        </span>
        {notice && <span role="status">{notice}</span>}
        {saved && !notice && <span className="saved">{saved[0] === saved[1] ? 'Saved on this phone' : `Saving ${saved[0]} of ${saved[1]}`}</span>}
        <div className="actions">
          {car && (
            <button disabled={busy} onClick={() => setOpen('menu')}>
              Drive
            </button>
          )}
          {vehicles.length > 1 && (
            <>
              <button onClick={() => step(-1)}>Previous</button>
              <button onClick={() => step(1)}>Next</button>
            </>
          )}
          <button onClick={() => setInspect(!inspect)}>{inspect ? 'Show details' : 'Inspect'}</button>
          <button onClick={() => setSettings(true)}>Settings</button>
        </div>
      </footer>

      {viewing && <Viewer car={car.id} id={viewing} go={setViewing} close={() => setViewing('')} />}

      {settings && (
        <Settings close={() => setSettings(false)} garage={garage} setGarage={setGarage} quality={quality} setQuality={setQuality} rotate={rotate} setRotate={setRotate} saved={saved} />
      )}
    </div>
  )
}

/** Remembered, so that a tap redraws only the two tiles that change while the camera sets off. */
const Tile = memo(({ v, i, current, select }: { v: Vehicle; i: number; current: boolean; select: (i: number) => void }) => (
  <button className="tile" aria-current={current} aria-label={`${v.year} ${v.make} ${v.model}`} ref={current ? centre : undefined} onClick={() => select(i)}>
    <img src={v.thumbUrl} alt="" draggable={false} />
  </button>
))

function Specs({ car }: { car: Vehicle }) {
  return (
    <>
      <div className="drive">
        <DriveIcon drive={car.drive} />
        <span>{{ RWD: 'Rear-wheel drive', FWD: 'Front-wheel drive', AWD: 'Four-wheel drive', Chain: 'Chain drive', Shaft: 'Shaft drive', Belt: 'Belt drive' }[car.drive]}</span>
      </div>
      <dl className="rows">
        {car.specs.map((s) => (
          <div key={s.label}>
            <dt>{s.label}</dt>
            <dd>{s.value}</dd>
            {s.amount !== undefined && <i style={{ '--fill': s.amount } as React.CSSProperties} />}
          </div>
        ))}
      </dl>
    </>
  )
}

function DriveIcon({ drive }: { drive: Vehicle['drive'] }) {
  if (drive === 'Chain' || drive === 'Shaft' || drive === 'Belt')
    return (
      <svg viewBox="0 0 64 28" aria-hidden="true">
        <path d="M14 14h36" stroke="currentColor" strokeWidth="3" />
        <circle cx="12" cy="14" r="8" fill="none" stroke="currentColor" strokeWidth="3" />
        <circle cx="52" cy="14" r="8" fill="none" stroke="currentColor" strokeWidth="3" opacity=".35" />
      </svg>
    )
  const front = drive !== 'RWD'
  const rear = drive !== 'FWD'
  const axle = (x: number, on: boolean) => (
    <g opacity={on ? 1 : 0.3}>
      <path d={`M${x} 5v18`} stroke="currentColor" strokeWidth="2.5" />
      <rect x={x - 5} y="1" width="10" height="5" rx="1" fill="currentColor" />
      <rect x={x - 5} y="22" width="10" height="5" rx="1" fill="currentColor" />
    </g>
  )
  return (
    <svg viewBox="0 0 64 28" aria-hidden="true">
      {axle(12, rear)}
      {axle(52, front)}
      <path d={rear ? 'M12 14h32' : 'M42 14h10'} stroke="currentColor" strokeWidth="2.5" />
      <rect x="36" y="10" width="11" height="8" rx="1.5" fill="currentColor" />
    </svg>
  )
}

function Settings(p: {
  close: () => void
  garage: string
  setGarage: (v: string) => void
  quality: string
  setQuality: (v: string) => void
  rotate: string
  setRotate: (v: string) => void
  saved: [number, number] | null
}) {
  const box = useRef<HTMLDialogElement>(null)
  useEffect(() => box.current?.focus(), [])
  const choice = (label: string, value: string, set: (v: string) => void, options: [string, string][]) => (
    <fieldset>
      <legend>{label}</legend>
      {options.map(([v, text]) => (
        <button key={v} aria-pressed={v === value} onClick={() => set(v)}>
          {text}
        </button>
      ))}
    </fieldset>
  )
  return (
    <dialog open className="settings" ref={box} tabIndex={-1} aria-label="Settings" onKeyDown={(e) => e.key === 'Escape' && p.close()}>
      <div className="settings-head">
        <h2>Settings</h2>
        <button onClick={p.close}>Done</button>
      </div>
      {choice('Garage', p.garage, p.setGarage, [
        ['night', 'Night garage'],
        ['warehouse', 'Warehouse'],
        ['showroom', 'Single showroom'],
      ])}
      {choice('Graphics', p.quality, p.setQuality, [
        ['high', 'Best quality'],
        ['saver', 'Battery saver'],
      ])}
      {choice('Turntable', p.rotate, p.setRotate, [
        ['off', 'Off'],
        ['on', 'Rotate slowly'],
      ])}
      <h3>Offline</h3>
      <p>
        {p.saved
          ? `${p.saved[0]} of ${p.saved[1]} vehicles are saved on this phone.`
          : 'Vehicles are saved on this phone once the app is opened from its published address.'}
      </p>
      <h3>Records</h3>
      <p>Best runs and attempts are kept on this phone only.</p>
      <h3>Model credits</h3>
      {vehicles.map((v) => (
        <p key={v.id}>
          {v.year} {v.make} {v.model}: based on{' '}
          <a href={v.credit.url} target="_blank" rel="noreferrer">
            {v.credit.title}
          </a>{' '}
          by {v.credit.author},{' '}
          <a href={v.credit.licenseUrl} target="_blank" rel="noreferrer">
            {v.credit.license}
          </a>
          . {v.credit.changes}
        </p>
      ))}
      <p>
        Race track: sky, asphalt, gravel and trees from{' '}
        <a href="https://polyhaven.com" target="_blank" rel="noreferrer">
          Poly Haven
        </a>
        , grass from{' '}
        <a href="https://ambientcg.com" target="_blank" rel="noreferrer">
          ambientCG
        </a>{' '}
        (both CC0). The circuit and everything built on it were made for this app, and the brands on its boards are invented. So were the skies, courses and buses of the three games.
      </p>
      <p>A personal, noncommercial project. Not affiliated with any manufacturer.</p>
    </dialog>
  )
}
