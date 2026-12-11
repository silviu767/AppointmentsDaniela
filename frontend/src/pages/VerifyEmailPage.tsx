import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Header } from '../components/Header'
import { Footer } from '../components/Footer'
import { ApiError, verifyEmail } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import { hasBookingDraft } from '../utils/bookingDraft'

type Status = 'loading' | 'success' | 'error'

function formatRetry(template: string, retryAfter: number | null): string {
  if (!retryAfter) return ''
  const time =
    retryAfter < 60
      ? `${retryAfter}s`
      : `${Math.ceil(retryAfter / 60)}min`
  return ` ${template.replace('{time}', time)}`
}

export function VerifyEmailPage() {
  const [token] = useState(
    () => new URLSearchParams(window.location.search).get('token'),
  )
  const [status, setStatus] = useState<Status>(token ? 'loading' : 'error')
  const [message, setMessage] = useState('')
  const startedRef = useRef(false)
  const { user, refreshUser } = useAuth()
  const { t } = useLanguage()
  const a = t.authPages.emailVerification
  const hasDraft = hasBookingDraft()

  useEffect(() => {
    window.history.replaceState(window.history.state, '', window.location.pathname)

    if (!token || startedRef.current) return
    startedRef.current = true

    void verifyEmail(token)
      .then(async () => {
        await refreshUser().catch(() => undefined)
        setStatus('success')
        setMessage(a.success)
      })
      .catch((err: unknown) => {
        setStatus('error')

        if (err instanceof ApiError && (err.status === 400 || err.status === 422)) {
          setMessage(a.expired)
          return
        }
        if (err instanceof ApiError && err.status === 429) {
          setMessage(`${a.tooMany}${formatRetry(a.retryIn, err.retryAfter)}`)
          return
        }
        setMessage(err instanceof Error ? err.message : a.genericError)
      })
  }, [a, refreshUser, token])

  const initialMessage = token ? a.verifying : a.invalidToken

  return (
    <div className="booking-page">
      <Header />

      <main className="pg-wrap" style={{ maxWidth: '560px' }}>
        <div className="pg-hero">
          <div className="pg-eyebrow">
            <span className="eyebrow-line"></span>
            <span>{a.eyebrow}</span>
          </div>
          <h1 className="pg-titlu">
            {a.title1} <em>{a.title2}</em>
          </h1>
        </div>

        <div className="pg-card">
          {status === 'success' ? (
            <div className="success-wrap">
              <div className="success-icon">✓</div>
              <h2 style={{ fontSize: '28px' }}>{a.successTitle}</h2>
              <p className="pg-card-sub" role="status">
                {message}
              </p>
              {user ? (
                <Link
                  to={hasDraft ? '/programare' : '/contul-meu'}
                  className="btn-confirma"
                >
                  {hasDraft ? a.continueBooking : a.continue}
                </Link>
              ) : (
                <Link to="/autentificare" className="btn-confirma">
                  {a.goToLogin}
                </Link>
              )}
            </div>
          ) : (
            <>
              <p
                role={status === 'error' ? 'alert' : 'status'}
                style={{ marginBottom: '24px', lineHeight: 1.6 }}
              >
                {status === 'loading' ? initialMessage : message || initialMessage}
              </p>
              <Link to="/autentificare" className="btn-confirma">
                {a.goToLogin}
              </Link>
            </>
          )}
        </div>
      </main>

      <Footer minimal />
    </div>
  )
}