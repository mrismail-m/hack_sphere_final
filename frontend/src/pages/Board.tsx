import { useCallback, useEffect, useState } from 'react'
import { ApiError, ownerApi } from '../lib/owner'
import Login from './Login'
import './board.css'

const columns = [
  ['new', 'New'],
  ['needs_clarification', 'Needs clarification'],
  ['packed', 'Packed'],
  ['delivered', 'Delivered'],
] as const

type Column = typeof columns[number][0]
type Order = {
  order_id: string
  status: string
  badge: string
  customer_name: string | null
  phone_masked: string | null
  total_paisa: number | null
  needs_decision: boolean
}
type BoardState = Record<Column, Order[]>
type Health = { git_sha: string; dirty: boolean }

const actions: Record<string, { status: string; label: string }> = {
  confirmed: { status: 'packed', label: 'Mark packed' },
  packed: { status: 'out_for_delivery', label: 'Send for delivery' },
  out_for_delivery: { status: 'delivered', label: 'Mark delivered' },
}

const amount = new Intl.NumberFormat('en-PK', { minimumFractionDigits: 0, maximumFractionDigits: 2 })

export default function Board() {
  const [board, setBoard] = useState<BoardState>()
  const [health, setHealth] = useState<Health>()
  const [signedIn, setSignedIn] = useState<boolean | null>(null)
  const [live, setLive] = useState(false)
  const [working, setWorking] = useState('')
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    try {
      setBoard(await ownerApi<BoardState>('/api/owner/board'))
      setSignedIn(true)
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) {
        setSignedIn(false)
        setBoard(undefined)
      } else setError(failure instanceof Error ? failure.message : 'Unable to load orders.')
    }
  }, [])

  useEffect(() => {
    void refresh()
    ownerApi<Health>('/health').then(setHealth).catch(() => {})
  }, [refresh])

  useEffect(() => {
    if (!signedIn) return
    const stream = new EventSource('/api/events')
    stream.onopen = () => setLive(true)
    stream.onerror = () => setLive(false)
    stream.addEventListener('shop_update', () => void refresh())
    const polling = window.setInterval(() => void refresh(), 5000)
    return () => {
      stream.close()
      window.clearInterval(polling)
      setLive(false)
    }
  }, [signedIn, refresh])

  async function changeStatus(orderId: string, status: string) {
    setWorking(orderId)
    setError('')
    try {
      await ownerApi('/api/owner/orders/' + encodeURIComponent(orderId) + '/status', { status })
      await refresh()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Status update failed.')
      if (failure instanceof ApiError && failure.status === 401) await refresh()
    } finally {
      setWorking('')
    }
  }

  async function logout() {
    try {
      await ownerApi('/api/owner/logout', {})
      setSignedIn(false)
      setBoard(undefined)
      setError('')
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Sign out failed.')
    }
  }

  return (
    <main className="owner-board">
      <header className="toolbar">
        <h1>Orders board</h1>
        <a href="/sim">Chat simulator</a>
        {signedIn && <button type="button" onClick={() => void logout()}>Sign out</button>}
      </header>
      {error && <p className="error board-error" role="alert">{error}</p>}
      {signedIn === false && <Login onLogin={() => {
        setError('')
        void refresh()
      }} />}
      {signedIn === null && !error && <p className="board-loading" role="status">Loading orders</p>}
      {signedIn && board && <section className="order-columns" aria-label="Orders">
        {columns.map(([key, label]) => (
          <section key={key} className="order-column" aria-labelledby={'column-' + key}>
            <h2 id={'column-' + key}>{label} <span>{board[key].length}</span></h2>
            {!board[key].length && <p className="empty">No orders</p>}
            {board[key].map(order => {
              const action = actions[order.status]
              return <article key={order.order_id} className="order">
                <div className="order-heading"><h3>{order.order_id}</h3>
                  {order.total_paisa !== null && <span>Rs {amount.format(order.total_paisa / 100)}</span>}
                </div>
                <p>{order.customer_name || 'Customer'}{order.phone_masked && ' · ' + order.phone_masked}</p>
                <p>{order.badge}{order.needs_decision && ' · Needs decision'}</p>
                {action && <button type="button" disabled={working !== ''}
                  onClick={() => void changeStatus(order.order_id, action.status)}>{action.label}</button>}
              </article>
            })}
          </section>
        ))}
      </section>}
      <footer>
        {signedIn && <span>{live ? 'Live updates' : 'Refreshing every 5 seconds'}</span>}
        {health && <span>Build {health.git_sha}{health.dirty && ' · Uncommitted changes'}</span>}
      </footer>
    </main>
  )
}
