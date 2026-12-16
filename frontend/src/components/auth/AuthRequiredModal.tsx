import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { useBookingAuth } from '../../context/BookingAuthContext'
import { useLanguage } from '../../context/LanguageContext'
import { getApiErrorMessage } from '../../api/client'
import { EmailVerificationCode } from './EmailVerificationCode'

type AuthMode = 'login' | 'register'

export function AuthRequiredModal() {
  const { isAuthModalOpen, closeAuthModal, completeBookingAuth } = useBookingAuth()
  const { user, login, register } = useAuth()
  const { t } = useLanguage()
  const a = t.auth

  const [mode, setMode] = useState<AuthMode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [phone, setPhone] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const emailInputRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    if (!isAuthModalOpen) return

    const focusTimer = window.setTimeout(() => {
      emailInputRef.current?.focus()
    }, 0)

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        closeAuthModal()
      }
    }

    document.addEventListener('keydown', handleKeyDown)

    return () => {
      window.clearTimeout(focusTimer)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [isAuthModalOpen, closeAuthModal])

  if (!isAuthModalOpen) return null

  const switchMode = (nextMode: AuthMode) => {
    setMode(nextMode)
    setError(null)
  }

  const validate = (): string | null => {
    if (!email.trim() || !password) {
      return a.loginRequired
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      return a.emailInvalid
    }

    if (mode === 'register') {
      if (!firstName.trim() || !lastName.trim()) {
        return a.registerRequired
      }

      if (password.length < 8) {
        return a.errPass
      }
    }

    return null
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError(null)

    const validationError = validate()
    if (validationError) {
      setError(validationError)
      return
    }

    setLoading(true)

    try {
      if (mode === 'login') {
        const loggedInUser = await login(email.trim(), password)

        if (loggedInUser.email_verified) {
          completeBookingAuth()
        }

        return
      }

      await register({
        email: email.trim(),
        password,
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        phone: phone.trim() || undefined,
      })


    } catch (err: unknown) {
      setError(
        getApiErrorMessage(
          err,
          mode === 'login'
            ? 'Autentificarea a eșuat.'
            : 'Înregistrarea a eșuat.',
        ),
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div
      className="auth-modal-overlay"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          closeAuthModal()
        }
      }}
    >
      <div
        className="auth-modal-box"
        role="dialog"
        aria-modal="true"
        aria-labelledby="auth-required-title"
        aria-describedby="auth-required-subtitle"
      >
        <button
          type="button"
          className="auth-modal-close"
          onClick={closeAuthModal}
          aria-label={a.close}
        >
          ×
        </button>

        <h2 id="auth-required-title">{a.modalTitle}</h2>
        <p id="auth-required-subtitle" className="auth-modal-subtitle">
          {a.modalSubtitle}
        </p>

        {user && !user.email_verified ? (
          <EmailVerificationCode
            email={user.email}
            onVerified={() => {
              completeBookingAuth()
            }}
          />
        ) : (
          <>
            <div className="auth-modal-tabs">
              <button
                type="button"
                className={mode === 'login' ? 'active' : ''}
                onClick={() => switchMode('login')}
              >
                {a.loginTab}
              </button>
              <button
                type="button"
                className={mode === 'register' ? 'active' : ''}
                onClick={() => switchMode('register')}
              >
                {a.registerTab}
              </button>
            </div>

            {error && (
              <div className="auth-modal-error" role="alert">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit}>
              {mode === 'register' && (
                <>
                  <div className="auth-modal-grid">
                    <div className="form-camp">
                      <label htmlFor="auth-first-name">
                        {a.firstNameLabel}
                      </label>
                      <input
                        id="auth-first-name"
                        type="text"
                        autoComplete="given-name"
                        value={firstName}
                        onChange={(event) => setFirstName(event.target.value)}
                        placeholder={t.booking.firstNamePlaceholder}
                        required
                      />
                    </div>

                    <div className="form-camp">
                      <label htmlFor="auth-last-name">
                        {a.lastNameLabel}
                      </label>
                      <input
                        id="auth-last-name"
                        type="text"
                        autoComplete="family-name"
                        value={lastName}
                        onChange={(event) => setLastName(event.target.value)}
                        placeholder={t.booking.lastNamePlaceholder}
                        required
                      />
                    </div>
                  </div>

                  <div className="form-camp">
                    <label htmlFor="auth-phone">{a.phoneLabel}</label>
                    <input
                      id="auth-phone"
                      type="tel"
                      autoComplete="tel"
                      value={phone}
                      onChange={(event) => setPhone(event.target.value)}
                      placeholder={t.booking.phonePlaceholder}
                    />
                  </div>
                </>
              )}

              <div className="form-camp">
                <label htmlFor="auth-email">{a.emailLabel}</label>
                <input
                  ref={emailInputRef}
                  id="auth-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder={t.booking.emailPlaceholder}
                  required
                />
              </div>

              <div className="form-camp">
                <label htmlFor="auth-password">
                  {a.passwordLabel}{' '}
                  {mode === 'register' ? a.min8Chars : ''}
                </label>
                <input
                  id="auth-password"
                  type="password"
                  autoComplete={
                    mode === 'login' ? 'current-password' : 'new-password'
                  }
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="••••••••"
                  minLength={mode === 'register' ? 8 : 1}
                  required
                />
              </div>

              {mode === 'login' && (
                <div className="auth-modal-forgot">
                  <Link to="/parola-uitata" onClick={closeAuthModal}>
                    {a.forgotPassword}
                  </Link>
                </div>
              )}

              <button
                type="submit"
                className="btn-confirma"
                disabled={loading}
              >
                {loading
                  ? a.processing
                  : mode === 'login'
                    ? a.loginSubmit
                    : a.registerSubmit}
              </button>
            </form>
          </>
        )}
      </div>
    </div>
  )
}
