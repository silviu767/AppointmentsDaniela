import type { ReactNode } from 'react'
import { useAuth } from '../../context/AuthContext'
import { useBookingAuth } from '../../context/BookingAuthContext'
import { useLanguage } from '../../context/LanguageContext'

export function BookingAuthGate({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  const { openAuthModal } = useBookingAuth()
  const { t } = useLanguage()
  const a = t.auth

  if (loading) {
    return (
      <div className="pg-card" style={{ textAlign: 'center' }}>
        <p className="loading-text">{a.processing}</p>
      </div>
    )
  }

  if (!user) {
    return (
      <div className="pg-card" style={{ textAlign: 'center' }}>
        <h2>{a.modalTitle}</h2>
        <p className="pg-card-sub">{a.modalSubtitle}</p>
        <button
          type="button"
          className="btn-confirma"
          style={{ maxWidth: '320px', margin: '0 auto' }}
          onClick={() => openAuthModal('/programare')}
        >
          {a.loginTab} / {a.registerTab}
        </button>
      </div>
    )
  }

  if (!user.email_verified) {
    return (
      <div className="pg-card" style={{ textAlign: 'center' }}>
        <h2>{t.emailVerification.bannerText}</h2>
        <p className="pg-card-sub">
          {t.authPages.emailVerification.verifyBeforeBooking}
        </p>
      </div>
    )
  }

  return <>{children}</>
}
