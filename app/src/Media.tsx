import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { add, load, remove, snapshot, subscribe, urlOf, type Item } from './gallery'

const useMedia = () => useSyncExternalStore(subscribe, snapshot)
/** Newest first. */
const mediaOf = (items: Item[] | null, car: string) => (items ?? []).filter((i) => i.car === car).reverse()

const length = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
/** Only iPhones and iPads have this. Safari and the Home Screen app keep separate storage, and Safari clears its own. */
const inSafari = (navigator as { standalone?: boolean }).standalone === false

export function Media({ car, open }: { car: string; open: (id: string) => void }) {
  const { items, working, problem } = useMedia()
  const files = useRef<HTMLInputElement>(null)
  useEffect(() => void load(), [])
  const mine = mediaOf(items, car)

  return (
    <div className="media">
      <button className="add" disabled={!!working} onClick={() => files.current?.click()}>
        {working || 'Add photos or videos'}
      </button>
      <input
        ref={files}
        type="file"
        accept="image/*,video/*"
        multiple
        hidden
        onChange={(e) => {
          const chosen = [...(e.target.files ?? [])]
          e.target.value = ''
          if (chosen.length) add(car, chosen)
        }}
      />
      <p role="status" className={problem ? 'problem' : ''}>
        {working ? 'Keep the app open until this finishes.' : problem}
      </p>
      {inSafari && <p className="problem">Add these from the app on your Home Screen. What you add here in Safari stays in Safari and can be cleared.</p>}
      {mine.length > 0 && (
        <ul className="shots">
          {mine.map((item, n) => (
            <li key={item.id}>
              <button aria-label={`${item.kind === 'photo' ? 'Photo' : 'Video'} ${n + 1} of ${mine.length}`} onClick={() => open(item.id)}>
                {item.thumb && <img src={urlOf(item, 'thumb')} alt="" draggable={false} />}
                {item.kind === 'video' && <span className="time">{item.seconds ? length(item.seconds) : 'Video'}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
      {items && !mine.length && !working && <p className="blank">No photos or videos of this one yet. The ones you add stay on this device.</p>}
    </div>
  )
}

/** One photo or video over the whole screen. */
export function Viewer({ car, id, go, close }: { car: string; id: string; go: (id: string) => void; close: () => void }) {
  const { items } = useMedia()
  const box = useRef<HTMLDialogElement>(null)
  const [sure, setSure] = useState(false)
  const [tall, setTall] = useState(false)
  const mine = mediaOf(items, car)
  const at = mine.findIndex((i) => i.id === id)
  const item = mine[at]
  useEffect(() => box.current?.focus(), [])
  useEffect(() => setSure(false), [id])
  if (!item) return null
  const step = (d: number) => go(mine[(at + d + mine.length) % mine.length].id)
  const key = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') close()
    if (e.target !== box.current) return // the arrows belong to a video while it is in use
    if (e.key === 'ArrowLeft') step(-1)
    if (e.key === 'ArrowRight') step(1)
  }
  return (
    <dialog open className={`viewer ${tall ? 'tall' : ''}`} ref={box} tabIndex={-1} aria-label="Photos and videos" onKeyDown={key}>
      <div className="frame" key={id}>
        {item.kind === 'photo' ? (
          <img
            src={urlOf(item, 'file')}
            alt={`Photo ${at + 1} of ${mine.length}`}
            draggable={false}
            onLoad={({ currentTarget: i }) => setTall(i.naturalHeight > i.naturalWidth)}
          />
        ) : (
          <Film item={item} shape={setTall} />
        )}
      </div>
      <div className="bar">
        <span>
          {at + 1} of {mine.length}
        </span>
        <div className="actions">
          <button onClick={() => (sure ? (close(), remove(item)) : setSure(true))}>{sure ? 'Remove from this device?' : 'Remove'}</button>
          {mine.length > 1 && !sure && (
            <>
              <button onClick={() => step(-1)}>Previous</button>
              <button onClick={() => step(1)}>Next</button>
            </>
          )}
          <button onClick={close}>Close</button>
        </div>
      </div>
    </dialog>
  )
}

function Film({ item, shape }: { item: Item; shape: (tall: boolean) => void }) {
  const [broken, setBroken] = useState(false)
  if (broken) return <p role="status">This video cannot be played here.</p>
  return (
    <video
      src={urlOf(item, 'file')}
      poster={urlOf(item, 'thumb')}
      controls
      playsInline
      autoPlay
      onLoadedMetadata={({ currentTarget: v }) => shape(v.videoHeight > v.videoWidth)}
      onError={() => setBroken(true)}
    />
  )
}
