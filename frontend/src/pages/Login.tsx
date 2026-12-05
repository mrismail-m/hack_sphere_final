import { useState } from 'react'
import type { FormEvent } from 'react'
import { ownerApi } from '../lib/owner'

export default function Login({ onLogin }: { onLogin: () => void }) {
  const [pin, setPin] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await ownerApi('/api/owner/login', { pin })
      setPin('')
      onLogin()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Owner login failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="owner-login" onSubmit={submit}>
      <h2>Owner login</h2>
      <label htmlFor="pin">PIN</label>
      <input id="pin" type="password" inputMode="numeric" pattern="[0-9]{4,12}"
        autoComplete="current-password" required value={pin} onChange={event => setPin(event.target.value)} />
      <button className="send" type="submit" disabled={busy}>{busy ? 'Signing in' : 'Sign in'}</button>
      {error && <p className="error" role="alert">{error}</p>}
    </form>
  )
}
