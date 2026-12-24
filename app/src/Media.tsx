import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { addYouTube, load, remove, snapshot, subscribe, unlock, upload, urlOf, whole, type Item } from './uploads'

export const useMedia = () => useSyncExternalStore(subscribe, snapshot)
/** Newest first. */
export const mediaOf = (items: Item[] | null, car: string) => (items ?? []).filter((i) => i.car === car).reverse()

const length = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
const poster = (item: Item) => (item.kind === 'youtube' ? `https://i.ytimg.com/vi/${item.file}/hqdefault.jpg` : item.thumb && urlOf(item, item.thumb))

export function Media({ car, open }: { car: string; open: (id: string) => void }) {
  const { items, failed, working, problem, unlocked } = useMedia()
  const [asking, setAsking] = useState<'passcode' | 'youtube' | null>(null)
  const files = useRef<HTMLInputElement>(null)
  useEffect(() => void load(), [])
  useEffect(() => setAsking(null), [car])
  const mine = mediaOf(items, car)

  return (
    <div className="media">
      {asking === 'passcode' && !unlocked ? (
        <Ask label="Family passcode" action="Unlock" cancel={() => setAsking(null)} send={unlock} />
      ) : asking === 'youtube' ? (
        <Ask label="YouTube link" action="Add video" cancel={() => setAsking(null)} send={async (link) => (setAsking(null), addYouTube(car, link))} />
      ) : (
        <>
          <button className="add" disabled={!!working} onClick={() => (unlocked ? files.current?.click() : setAsking('passcode'))}>
            {working || 'Add photos or videos'}
          </button>
          {unlocked && !working && (
            <button className="link" onClick={() => setAsking('youtube')}>
              Add a YouTube link
            </button>
          )}
        </>
      )}
      <input
        ref={files}
        type="file"
        accept="image/*,video/*"
        multiple
        hidden
        onChange={(e) => {
          const chosen = [...(e.target.files ?? [])]
          e.target.value = ''
          if (chosen.length) upload(car, chosen)
        }}
      />
      <p role="status" className={problem ? 'problem' : ''}>
        {working ? 'Keep the app open until this finishes.' : problem}
      </p>
      {mine.length > 0 && (
        <ul className="shots">
          {mine.map((item, n) => (
            <li key={item.id}>
              <button aria-label={`${item.kind === 'photo' ? 'Photo' : 'Video'} ${n + 1} of ${mine.length}`} onClick={() => open(item.id)}>
                {poster(item) && <Shot src={poster(item)!} late="Publishing" />}
                {item.kind !== 'photo' && <span className="time">{item.seconds ? length(item.seconds) : 'Video'}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
      {!mine.length && !working && (
        <p className="blank">{items ? 'No photos or videos of this one yet.' : failed ? 'Photos and videos need an internet connection.' : 'Loading'}</p>
      )}
    </div>
  )
}

/** A photo, or a word in its place while GitHub has not published it yet. */
function Shot({ src, alt = '', late }: { src: string; alt?: string; late: string }) {
  const [missing, setMissing] = useState(false)
  return missing ? <p>{late}</p> : <img src={src} alt={alt} draggable={false} onError={() => setMissing(true)} />
}

function Ask(p: { label: string; action: string; send: (text: string) => Promise<unknown>; cancel: () => void }) {
  const [busy, setBusy] = useState(false)
  const [wrong, setWrong] = useState('')
  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const text = String(new FormData(e.currentTarget).get('text')).trim()
    if (!text) return
    setBusy(true)
    setWrong('')
    await p.send(text).catch((x) => setWrong(x instanceof TypeError ? 'No connection. Try again when you are online.' : x.message))
    setBusy(false)
  }
  return (
    <form className="ask" onSubmit={submit}>
      <label>
        {p.label}
        <input name="text" autoFocus autoCapitalize="none" autoCorrect="off" autoComplete="off" spellCheck={false} enterKeyHint="done" />
      </label>
      <p role="alert" className="problem">
        {wrong}
      </p>
      <button className="add" disabled={busy}>
        {busy ? 'Checking' : p.action}
      </button>
      <button type="button" className="link" onClick={p.cancel}>
        Cancel
      </button>
    </form>
  )
}

function Film({ item }: { item: Item }) {
  const [src, setSrc] = useState(item.pieces ? '' : urlOf(item, item.file!))
  const [note, setNote] = useState('Loading the video')
  useEffect(() => {
    if (!src) whole(item, (share) => setNote(`Loading the video, ${Math.round(share * 100)}%`)).then(setSrc, () => setNote('This video could not be loaded. Check your connection.'))
  }, [])
  if (!src) return <p role="status">{note}</p>
  return <video src={src} poster={poster(item)} controls playsInline autoPlay onError={() => (setSrc(''), setNote('This video cannot be played here. If it was just added, try again in a minute.'))} />
}

/** One photo or video over the whole screen. */
export function Viewer({ car, id, go, close }: { car: string; id: string; go: (id: string) => void; close: () => void }) {
  const { items, working, unlocked } = useMedia()
  const box = useRef<HTMLDialogElement>(null)
  const [sure, setSure] = useState(false)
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
    <dialog open className="viewer" ref={box} tabIndex={-1} aria-label="Photos and videos" onKeyDown={key}>
      <div className="frame" key={id}>
        {item.kind === 'photo' && <Shot src={urlOf(item, item.file!)} alt={`Photo ${at + 1} of ${mine.length}`} late="This photo is not here yet. If it was just added, try again in a minute." />}
        {item.kind === 'video' && <Film item={item} />}
        {item.kind === 'youtube' && (
          <iframe
            src={`https://www.youtube-nocookie.com/embed/${item.file}?playsinline=1`}
            title="YouTube video"
            allow="autoplay; encrypted-media; fullscreen; picture-in-picture"
            referrerPolicy="strict-origin-when-cross-origin"
          />
        )}
      </div>
      <div className="bar">
        <span>
          {at + 1} of {mine.length}
        </span>
        <div className="actions">
          {unlocked && !working && (
            <button onClick={() => (sure ? (close(), remove(item)) : setSure(true))}>{sure ? 'Remove for everyone?' : 'Remove'}</button>
          )}
          {mine.length > 1 && (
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
