import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import '../styles.css'

type Customer = { phone: string; label: string }
type Option = { id: string; title: string; description?: string }
type Reply = {
  id: string
  text: string
  sent_at: string
  buttons: Option[]
  rows: Option[]
  attachment?: { url: string; filename: string }
}
type ChatEntry = Reply & { side: 'customer' | 'shop' }
type ChatByNumber = Record<string, ChatEntry[]>
type Health = { git_sha: string; dirty: boolean }

const timeFormat = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' })
const phonePattern = /^\+[1-9][0-9]{7,14}$/

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, options)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(typeof body.detail === 'string' ? body.detail : 'The simulator could not complete the request.')
  }
  return response.json()
}

function addEntries(previous: ChatEntry[], additions: ChatEntry[]) {
  const entries = new Map(previous.map(entry => [entry.id, entry]))
  for (const entry of additions) entries.set(entry.id, entry)
  return [...entries.values()].sort((a, b) => Date.parse(a.sent_at) - Date.parse(b.sent_at))
}

export default function Chat() {
  const [customers, setCustomers] = useState<Customer[]>([])
  const [selection, setSelection] = useState('new')
  const [customNumber, setCustomNumber] = useState('')
  const [newNumber, setNewNumber] = useState('')
  const [chats, setChats] = useState<ChatByNumber>({})
  const [draft, setDraft] = useState('')
  const [file, setFile] = useState<File>()
  const [ready, setReady] = useState(false)
  const [busy, setBusy] = useState(false)
  const [recording, setRecording] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [health, setHealth] = useState<Health>()
  const [lastTurn, setLastTurn] = useState('')
  const recorder = useRef<MediaRecorder | null>(null)
  const microphone = useRef<MediaStream | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const end = useRef<HTMLDivElement>(null)
  const sessionStream = useRef<EventSource | null>(null)
  const replyTarget = useRef<string | null>(null)
  const phone = selection === 'new' ? newNumber : selection === 'custom' ? customNumber : selection
  const entries = chats[phone] ?? []
  const lastReply = entries.filter(entry => entry.side === 'shop').at(-1)
  const controlsBlocked = !ready || busy || recording

  function add(number: string, updates: ChatEntry[]) {
    setChats(previous => ({ ...previous, [number]: addEntries(previous[number] ?? [], updates) }))
  }

  useEffect(() => {
    let cancelled = false
    request<{ customers: Customer[]; new_number: string }>('/sim/session')
      .then(session => {
        if (cancelled) return
        setCustomers(session.customers)
        setNewNumber(session.new_number)
        if (session.customers.length) setSelection(session.customers[0].phone)
        setReady(true)
        const stream = new EventSource('/sim/events')
        sessionStream.current = stream
        stream.addEventListener('message_out', event => {
          if (!replyTarget.current) return
          const reply: Reply = JSON.parse(event.data)
          add(replyTarget.current, [{ ...reply, side: 'shop' }])
        })
      })
      .catch(error => { if (!cancelled) setError(error.message) })
    request<Health>('/health').then(data => { if (!cancelled) setHealth(data) }).catch(() => {})
    return () => {
      cancelled = true
      sessionStream.current?.close()
      microphone.current?.getTracks().forEach(track => track.stop())
    }
  }, [])

  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' })
  }, [entries.length, phone])

  async function transmit(option?: Option) {
    if (controlsBlocked) return
    if (!phonePattern.test(phone)) {
      setError('Enter a phone number with its country code.')
      return
    }
    const messageText = draft.trim()
    if (!option && !file && !messageText) return
    if (!option && file && messageText) {
      setError('Send the attachment and the text separately.')
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    replyTarget.current = phone
    const sentAt = new Date().toISOString()
    try {
      let body: BodyInit
      let headers: HeadersInit | undefined
      if (file && !option) {
        const media = new FormData()
        media.set('sender_e164', phone)
        media.set('media', file)
        body = media
      } else {
        body = JSON.stringify(option
          ? { sender_e164: phone, interactive_id: option.id }
          : { sender_e164: phone, text: messageText })
        headers = { 'Content-Type': 'application/json' }
      }

      const result = await request<{ message_id: string; replies: Reply[] }>(
        '/sim/inbound', { method: 'POST', headers, body },
      )
      add(phone, [
        { id: result.message_id, side: 'customer', text: option?.title ?? file?.name ?? messageText,
          sent_at: sentAt, buttons: [], rows: [] },
        ...result.replies.map(reply => ({ ...reply, side: 'shop' as const })),
      ])
      if (!result.replies.length) setNotice('The message was received. The pipeline returned no reply.')
      setLastTurn(sentAt)
      if (!option) {
        setDraft('')
        setFile(undefined)
        if (fileInput.current) fileInput.current.value = ''
      }
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Message failed.')
    } finally {
      replyTarget.current = null
      setBusy(false)
    }
  }

  async function toggleRecording() {
    if (recorder.current?.state === 'recording') {
      recorder.current.stop()
      return
    }
    const type = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus'].find(
      option => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(option),
    )
    if (!type || !navigator.mediaDevices?.getUserMedia) {
      setError('Recording is unavailable in this browser. Attach an audio file instead.')
      return
    }
    try {
      setError('')
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      microphone.current = stream
      const chunks: Blob[] = []
      const active = new MediaRecorder(stream, { mimeType: type })
      recorder.current = active
      active.ondataavailable = event => { if (event.data.size) chunks.push(event.data) }
      active.onstop = () => {
        const mime = type.split(';')[0]
        if (chunks.length) setFile(new File(chunks, 'Voice note.' + mime.split('/')[1], { type: mime }))
        stream.getTracks().forEach(track => track.stop())
        microphone.current = null
        setRecording(false)
      }
      active.start()
      setRecording(true)
    } catch {
      microphone.current?.getTracks().forEach(track => track.stop())
      microphone.current = null
      setError('Could not access the microphone.')
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    void transmit()
  }

  return (
    <main className="sim">
      <header className="toolbar">
        <h1>Shop chat simulator</h1>
        <a href="/board">Orders board</a>
        <div className="customer-field">
          <label htmlFor="customer">Customer</label>
          <select id="customer" value={selection} disabled={busy || recording} onChange={event => {
            setSelection(event.target.value)
            setNotice('')
            setError('')
          }}>
            {customers.map(item => <option key={item.phone} value={item.phone}>{item.label}</option>)}
            <option value="new">New test number</option>
            <option value="custom">Custom number</option>
          </select>
        </div>
        {selection === 'custom' && <label className="customer-field">Phone
          <input type="password" inputMode="tel" autoComplete="off" value={customNumber}
            onChange={event => setCustomNumber(event.target.value)} disabled={busy || recording} />
        </label>}
      </header>

      <section className="conversation" role="log" aria-label="Conversation" aria-live="polite">
        {entries.length === 0 && <p className="empty">No messages for this customer</p>}
        {entries.map(entry => (
          <article key={entry.id} className={'bubble ' + entry.side}>
            <div className="message-line"><span>{entry.side === 'shop' ? 'Shop' : 'Customer'}</span>
              <time dateTime={entry.sent_at}>{timeFormat.format(new Date(entry.sent_at))}</time>
            </div>
            <p dir="auto">{entry.text}</p>
            {entry.attachment && <a download href={entry.attachment.url}>{entry.attachment.filename}</a>}
            {[...entry.buttons, ...entry.rows].map(option => (
              <button className="reply-option" key={option.id} type="button"
                disabled={controlsBlocked || lastReply?.id !== entry.id}
                onClick={() => void transmit(option)}>
                {option.title}
                {option.description && <span>{option.description}</span>}
              </button>
            ))}
          </article>
        ))}
        <div ref={end} />
      </section>

      <form className="composer" onSubmit={submit}>
        <div className="compose-row">
          <label className="visually-hidden" htmlFor="draft">Message</label>
          <input id="draft" placeholder="Type a message" value={draft} maxLength={4096}
            onChange={event => setDraft(event.target.value)} disabled={controlsBlocked} />
          <button className="send" type="submit" disabled={controlsBlocked || (!draft.trim() && !file)}>
            {busy ? 'Sending' : 'Send'}
          </button>
        </div>
        <div className="media-row">
          <label className="visually-hidden" htmlFor="media">Audio or image</label>
          <input id="media" ref={fileInput} type="file" disabled={controlsBlocked}
            accept="audio/ogg,audio/webm,image/png,image/jpeg"
            onChange={event => setFile(event.target.files?.[0])} />
          <button type="button" onClick={() => void toggleRecording()} disabled={!ready || busy}>
            {recording ? 'Stop recording' : 'Record voice'}
          </button>
          {file && <button type="button" disabled={controlsBlocked} onClick={() => {
            setFile(undefined)
            if (fileInput.current) fileInput.current.value = ''
          }}>Remove attachment <span className="visually-hidden">{file.name}</span></button>}
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
      </form>

      <footer>
        <span>{ready ? 'Simulator ready' : 'Simulator offline'}</span>
        {health && <span>Build {health.git_sha}{health.dirty && ' · Uncommitted changes'}</span>}
        {lastTurn && <span>Last message {timeFormat.format(new Date(lastTurn))}</span>}
      </footer>
    </main>
  )
}
