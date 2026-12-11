import { useState } from 'react'
import { ApiError, resendVerificationEmail } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'

function retryMessage(retryAfter: number | null, template: string): string {
  if (!retryAfter) return template.replace('{time}', '')
  const time =
    retryAfter < 60
      ? `${retryAfter}s`
      : `${Math.ceil(retryAfter / 60)}min`
  return template.replace('{time}', time)
}

export function UnverifiedEmailBanner({ notice }: { notice?: string | null }) {
  const { user, token, refreshUser, handleAuthError } = useAuth()
  const { t } = useLanguage()
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [isError, setIsError] = useState(false)

  if (!user || user.email_verified) return null

  const handleResend = async () => {
    if (!token) return
    setLoading(true)
    setMessage(null)
    try {
      await resendVerificationEmail(token)
      await refreshUser().catch(() => undefined)
      setIsError(false)
      setMessage(t.emailVerification.resendSuccess)
    } catch (error: unknown) {
      setIsError(true)
      if (handleAuthError(error)) {
        setMessage(t.emailVerification.sessionExpired)
        return
      }
      if (error instanceof ApiError && error.status === 429) {
        setMessage(
          retryMessage(
            error.retryAfter,
            `${t.emailVerification.rateLimited} ${t.emailVerification.retryIn}`,
          ).trim(),
        )
      } else if (error instanceof ApiError && error.status === 403) {
        setMessage(t.emailVerification.forbidden)
      } else {
        setMessage(
          error instanceof Error
            ? error.message
            : t.emailVerification.resendError,
        )
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div
      role="status"
      style={{
        background: 'var(--roz-pale)',
        border: '1px solid var(--border-mid)',
        borderRadius: '14px',
        padding: '14px 18px',
        marginBottom: '24px',
        color: 'var(--text)',
        fontSize: '14px',
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '12px',
          flexWrap: 'wrap',
        }}
      >
        <span>{notice || t.emailVerification.bannerText}</span>
        <button
          type="button"
          className="setup-btn"
          onClick={handleResend}
          disabled={loading}
          style={{ flexShrink: 0 }}
        >
          {loading
            ? t.emailVerification.sending
            : t.emailVerification.resendButton}
        </button>
      </div>

      {message && (
        <p
          role={isError ? 'alert' : 'status'}
          style={{
            marginTop: '10px',
            marginBottom: 0,
            color: isError ? 'var(--red)' : 'var(--green)',
            fontSize: '13px',
          }}
        >
          {message}
        </p>
      )}
    </div>
  )
}