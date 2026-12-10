import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Header } from '../components/Header'
import { Footer } from '../components/Footer'
import { ApiError, resetPassword } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'

function formatRetry(template: string, retryAfter: number | null): string {
  if (!retryAfter) return ''
  const time =
    retryAfter < 60
      ? `${retryAfter}s`
      : `${Math.ceil(retryAfter / 60)}min`
  return ` ${template.replace('{time}', time)}`
}

export function ResetPasswordPage() {
  const [token] = useState(
    () => new URLSearchParams(window.location.search).get('token'),
  )
  const [password, setPassword] = useState('')
  const [passwordConfirmation, setPasswordConfirmation] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [tokenInvalid, setTokenInvalid] = useState(!token)
  const [loading, setLoading] = useState(false)
  const { logout } = useAuth()
  const { t } = useLanguage()
  const a = t.authPages.resetPassword

  useEffect(() => {
    window.history.replaceState(window.history.state, '', window.location.pathname)
  }, [])

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)

    if (!token) {
      setTokenInvalid(true)
      setError(a.invalidToken)
      return
    }
    if (password.length < 8) {
      setError(a.minLength)
      return
    }
    if (password !== passwordConfirmation) {
      setError(a.mismatch)
      return
    }

    setLoading(true)
    try {
      await resetPassword(token, password)
      // Resetarea parolei revocă sesiunile existente; utilizatorul se autentifică din nou.
      logout()
      setSuccessMessage(a.success)
      setPassword('')
      setPasswordConfirmation('')
    } catch (err: unknown) {
      if (err instanceof ApiError && (err.status === 400 || err.status === 422)) {
        setTokenInvalid(true)
        setError(a.expired)
      } else if (err instanceof ApiError && err.status === 429) {
        setError(`${a.tooMany}${formatRetry(a.retryIn, err.retryAfter)}`)
      } else {
        setError(err instanceof Error ? err.message : a.genericError)
      }
    } finally {
      setLoading(false)
    }
  }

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
          <p className="pg-sub">{a.subtitle}</p>
        </div>

        <div className="pg-card">
          {successMessage ? (
            <div className="success-wrap">
              <div className="success-icon">✓</div>
              <h2 style={{ fontSize: '28px' }}>{a.successTitle}</h2>
              <p className="pg-card-sub">{successMessage}</p>
              <Link to="/autentificare" className="btn-confirma">
                {a.goToLogin}
              </Link>
            </div>
          ) : (
            <>
              {error && (
                <div
                  role="alert"
                  style={{
                    background: 'var(--red-pale)',
                    border: '1px solid var(--red-border)',
                    color: 'var(--red)',
                    padding: '12px 16px',
                    borderRadius: '12px',
                    fontSize: '13.5px',
                    marginBottom: '20px',
                  }}
                >
                  {error}
                </div>
              )}

              {tokenInvalid && (
                <p style={{ marginBottom: '20px' }}>
                  <Link to="/parola-uitata" style={{ color: 'var(--roz)' }}>
                    {a.requestNew}
                  </Link>
                </p>
              )}

              {token && !tokenInvalid && (
                <form onSubmit={handleSubmit}>
                  <div className="form-camp">
                    <label htmlFor="new-password">{a.newPassword}</label>
                    <input
                      id="new-password"
                      type="password"
                      required
                      minLength={8}
                      autoComplete="new-password"
                      placeholder="••••••••"
                      value={password}
                      onChange={(event) => setPassword(event.target.value)}
                    />
                  </div>

                  <div className="form-camp">
                    <label htmlFor="confirm-password">{a.confirmPassword}</label>
                    <input
                      id="confirm-password"
                      type="password"
                      required
                      minLength={8}
                      autoComplete="new-password"
                      placeholder="••••••••"
                      value={passwordConfirmation}
                      onChange={(event) => setPasswordConfirmation(event.target.value)}
                    />
                  </div>

                  <button type="submit" className="btn-confirma" disabled={loading}>
                    {loading ? a.submitting : a.submit}
                  </button>
                </form>
              )}

              {!token && (
                <Link to="/autentificare" className="btn-confirma">
                  {a.goToLogin}
                </Link>
              )}
            </>
          )}
        </div>
      </main>

      <Footer minimal />
    </div>
  )
}