import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Header } from '../components/Header'
import { Footer } from '../components/Footer'
import { ApiError, changePassword } from '../api/client'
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

export function ChangePasswordPage() {
  const { token, setSessionToken } = useAuth()
  const navigate = useNavigate()
  const { t } = useLanguage()
  const a = t.authPages.changePassword
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [passwordConfirmation, setPasswordConfirmation] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!token) navigate('/autentificare', { replace: true })
  }, [token, navigate])

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)

    if (!token) return
    if (newPassword.length < 8) {
      setError(a.minLength)
      return
    }
    if (newPassword !== passwordConfirmation) {
      setError(a.mismatch)
      return
    }

    setLoading(true)
    try {
      const response = await changePassword(token, currentPassword, newPassword)
      // Backend-ul a emis un JWT nou, cu auth_version actualizat.
      setSessionToken(response.access_token)
      setSuccessMessage(a.success)
      setCurrentPassword('')
      setNewPassword('')
      setPasswordConfirmation('')
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 429) {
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
              <Link to="/contul-meu" className="btn-confirma">
                {a.backToAccount}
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

              <form onSubmit={handleSubmit}>
                <div className="form-camp">
                  <label htmlFor="current-password">{a.currentPassword}</label>
                  <input
                    id="current-password"
                    type="password"
                    required
                    autoComplete="current-password"
                    placeholder="••••••••"
                    value={currentPassword}
                    onChange={(event) => setCurrentPassword(event.target.value)}
                  />
                </div>

                <div className="form-camp">
                  <label htmlFor="new-password">{a.newPassword}</label>
                  <input
                    id="new-password"
                    type="password"
                    required
                    minLength={8}
                    autoComplete="new-password"
                    placeholder="••••••••"
                    value={newPassword}
                    onChange={(event) => setNewPassword(event.target.value)}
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

              <p style={{ marginTop: '20px', textAlign: 'center', fontSize: '14px' }}>
                <Link to="/contul-meu" style={{ color: 'var(--roz)' }}>
                  {a.backToAccount}
                </Link>
              </p>
            </>
          )}
        </div>
      </main>

      <Footer minimal />
    </div>
  )
}