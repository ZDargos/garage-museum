import { useEffect, useRef, useState } from 'react'
import { board, entry, PLAYS, say, type Play } from './records'
import { vehicles, type Vehicle } from './vehicles'

const picture = (play: Play) => `${import.meta.env.BASE_URL}games/${play}.webp`

/** Opened by the Drive button: the race track and the three games, and how this vehicle has done in each. */
export function Menu({ car, first, start, close }: { car: Vehicle; first: Play; start: (play: Play) => void; close: () => void }) {
  const [chosen, choose] = useState(first)
  const [ranking, setRanking] = useState(false)
  const box = useRef<HTMLElement>(null)
  useEffect(() => box.current?.focus(), [ranking])
  const key = (e: React.KeyboardEvent) => {
    e.stopPropagation() // nothing behind the menu reacts
    if (e.key === 'Escape') return close()
    const by = Number(e.key === 'ArrowRight') - Number(e.key === 'ArrowLeft')
    if (by) choose(PLAYS[(PLAYS.findIndex((p) => p.id === chosen) + by + PLAYS.length) % PLAYS.length].id)
    if (e.key === 'Enter' && e.target === box.current) start(chosen)
  }
  if (ranking) return <Board car={car} first={chosen} close={() => setRanking(false)} />
  return (
    <section className="menu" ref={box} tabIndex={-1} role="dialog" aria-label="Choose a drive" onKeyDown={key}>
      <header>
        <h2>Choose a drive</h2>
        <p>
          <img src={car.thumbUrl} alt="" />
          {car.year} {car.model}
        </p>
        <button className="slant" onClick={close}>
          <span>Back to garage</span>
        </button>
      </header>
      <div className="modes">
        {PLAYS.map((p) => {
          const { best, tries } = entry(p.id, car.id)
          const ranks = board(p.id)
          const place = ranks.findIndex((r) => r.id === car.id) + 1
          return (
            <article key={p.id} className={p.id === chosen ? 'mode chosen' : 'mode'}>
              <img src={picture(p.id)} alt="" draggable={false} />
              <button className="pick" aria-label={p.name} aria-pressed={p.id === chosen} onClick={() => (p.id === chosen ? start(p.id) : choose(p.id))} />
              {p.id !== chosen && <h3>{p.name}</h3>}
              <div className="about" inert={p.id !== chosen}>
                <h3>{p.name}</h3>
                <p>
                  <b>{p.goal}</b> {p.how}
                </p>
                <dl>
                  <div>
                    <dt>{p.unit}</dt>
                    <dd>{best === undefined ? 'None yet' : say(p.id, best)}</dd>
                  </div>
                  <div>
                    <dt>Attempts</dt>
                    <dd>{tries}</dd>
                  </div>
                  <div>
                    <dt>Rank</dt>
                    <dd>{place ? `${place} of ${ranks.length}` : 'None yet'}</dd>
                  </div>
                </dl>
                <div className="go">
                  <button className="slant hot" onClick={() => start(p.id)}>
                    <span>Start</span>
                  </button>
                  <button className="slant" onClick={() => setRanking(true)}>
                    <span>Leaderboard</span>
                  </button>
                </div>
              </div>
            </article>
          )
        })}
      </div>
    </section>
  )
}

/** Every vehicle's best in one game; those without a result come last, in the order of the collection. */
export function Board({ car, first, close }: { car: Vehicle; first: Play; close: () => void }) {
  const [play, setPlay] = useState(first)
  const box = useRef<HTMLElement>(null)
  const mine = useRef<HTMLLIElement>(null)
  useEffect(() => box.current?.focus(), [])
  useEffect(() => {
    const list = mine.current?.parentElement
    if (list) list.scrollTop = mine.current!.offsetTop - list.clientHeight / 2 + mine.current!.clientHeight / 2
  }, [play])
  const ranks = board(play)
  const { unit, more } = PLAYS.find((p) => p.id === play)!
  const rows = [...ranks.map((r) => vehicles.find((v) => v.id === r.id)).filter((v) => !!v), ...vehicles.filter((v) => !ranks.some((r) => r.id === v.id))]
  return (
    <section
      className="menu board"
      ref={box}
      tabIndex={-1}
      role="dialog"
      aria-label="Leaderboard"
      onKeyDown={(e) => {
        e.stopPropagation()
        if (e.key === 'Escape') close()
      }}
    >
      <header>
        <h2>Leaderboard</h2>
        <div className="tabs" role="tablist">
          {PLAYS.map((p) => (
            <button key={p.id} role="tab" aria-selected={p.id === play} onClick={() => setPlay(p.id)}>
              {p.name}
            </button>
          ))}
        </div>
        <button className="slant" onClick={close}>
          <span>Done</span>
        </button>
      </header>
      <div className={more ? 'row names' : 'row names short'} aria-hidden="true">
        <span />
        <span />
        <span>Vehicle</span>
        {more && <span>{more}</span>}
        <span>Attempts</span>
        <span>{unit}</span>
      </div>
      <ol>
        {rows.map((v, i) => {
          const e = entry(play, v.id)
          const done = e.best !== undefined
          return (
            <li key={v.id} ref={v === car ? mine : undefined} className={`row ${more ? '' : 'short'} ${v === car ? 'mine' : ''} ${done ? '' : 'none'}`}>
              <b>{done ? i + 1 : ''}</b>
              <img src={v.thumbUrl} alt="" loading="lazy" />
              <span>
                {v.year} {v.make} {v.model}
              </span>
              {more && <span aria-label={more}>{done ? e.more : ''}</span>}
              <span aria-label="Attempts">{e.tries || ''}</span>
              <strong>{done ? say(play, e.best!) : 'No run yet'}</strong>
            </li>
          )
        })}
      </ol>
    </section>
  )
}
