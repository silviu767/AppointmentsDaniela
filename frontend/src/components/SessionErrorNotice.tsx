import { useState } from 'react'
import { useAuth } from '../context/AuthContext'

export function SessionErrorNotice() {
  const { sessionError, token, refreshUser, logout } = useAuth()
  const [retrying, setRetrying] = useState(false)

  if (!token || !sessionError) return null

  const handleRetry = async () => {
    setRetrying(true)
    try {
      await refreshUser()
    } catch {
      // Mesajul din context rămâne afișat.
    } finally {
      setRetrying(false)
    }
  }

  return (
    <div
      role="alert"
      style={{
        background: 'var(--red-pale)',
        border: '1px solid var(--red-border)',
        color: 'var(--red)',
        padding: '14px 18px',
        borderRadius: '14px',
        marginBottom: '24px',
        fontSize: '14px',
      }}
    >
      <p style={{ margin: 0 }}>{sessionError}</p>
      <div style={{ display: 'flex', gap: '8px', marginTop: '10px', flexWrap: 'wrap' }}>
        <button
          type="button"
          className="setup-btn"
          onClick={handleRetry}
          disabled={retrying}
        >
          {retrying ? 'Se reîncearcă...' : 'Reîncearcă'}
        </button>
        <button type="button" className="setup-btn" onClick={logout}>
          Deconectare
        </button>
      </div>
    </div>
  )
}
