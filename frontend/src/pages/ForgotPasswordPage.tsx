import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Header } from '../components/Header'
import { Footer } from '../components/Footer'
import { ApiError, forgotPassword } from '../api/client'
import { useLanguage } from '../context/LanguageContext'

function formatRetry(template: string, retryAfter: number | null): string {
  if (!retryAfter) return ''
  const time =
    retryAfter < 60
      ? `${retryAfter}s`
      : `${Math.ceil(retryAfter / 60)}min`
  return ` ${template.replace('{time}', time)}`
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const { t } = useLanguage()
  const a = t.authPages.forgotPassword

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    setLoading(true)

    try {
      await forgotPassword(email.trim())
      setSuccessMessage(a.success)
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 429) {
        setError(`${a.tooMany}${formatRetry(a.retryIn, err.retryAfter)}`)
      } else if (err instanceof ApiError && (err.status === 400 || err.status === 422)) {
        setError(a.invalidEmail)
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
                {a.backToLogin}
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
                  <label htmlFor="forgot-email">{a.emailLabel}</label>
                  <input
                    id="forgot-email"
                    type="email"
                    required
                    autoComplete="email"
                    placeholder={a.emailPlaceholder}
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                  />
                </div>

                <button type="submit" className="btn-confirma" disabled={loading}>
                  {loading ? a.submitting : a.submit}
                </button>
              </form>

              <p style={{ marginTop: '20px', textAlign: 'center', fontSize: '14px' }}>
                <Link to="/autentificare" style={{ color: 'var(--roz)' }}>
                  {a.backToLogin}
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
