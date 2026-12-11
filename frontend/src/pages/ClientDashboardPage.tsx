import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Header } from '../components/Header'
import { Footer } from '../components/Footer'
import { useAuth } from '../context/AuthContext'
import { useLanguage, translateServiceName } from '../context/LanguageContext'
import {
  getMyAppointments,
  cancelMyAppointment,
  getServices,
  createReview,
} from '../api/client'
import type { Appointment, Service } from '../types'
import { ReviewModal } from '../components/client/ReviewModal'
import { UnverifiedEmailBanner } from '../components/UnverifiedEmailBanner'
import { SessionErrorNotice } from '../components/SessionErrorNotice'
import { useApiErrorHandler } from '../hooks/useApiErrorHandler'

export function ClientDashboardPage() {
  const { user, token, loading: authLoading } = useAuth()
  const { lang, t, locale } = useLanguage()
  const c = t.client
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const apiError = useApiErrorHandler()
  const [showBookingCreated, setShowBookingCreated] = useState(
    () => searchParams.get('booking') === 'created',
  )

  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [servicesMap, setServicesMap] = useState<Record<number, Service>>({})
  const [reviewedApps, setReviewedApps] = useState<Record<number, boolean>>({})
  const [loading, setLoading] = useState(true)
  const [feedback, setFeedback] = useState<{ text: string; type: 'ok' | 'err' } | null>(null)

  // Review modal state
  const [reviewAppId, setReviewAppId] = useState<number | null>(null)
  const [rating, setRating] = useState<number>(5)
  const [comment, setComment] = useState<string>('')
  const [reviewPhotoFile, setReviewPhotoFile] = useState<File | null>(null)
  const [reviewModalErr, setReviewModalErr] = useState<string | null>(null)
  const [submittingReview, setSubmittingReview] = useState(false)

  function formatDateTime(iso: string) {
    try {
      const d = new Date(iso)
      return d.toLocaleString(locale, {
        day: '2-digit',
        month: 'long',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
        timeZone: 'Europe/Paris',
      })
    } catch {
      return iso
    }
  }

  useEffect(() => {
    if (authLoading) return
    if (!token) {
      navigate('/autentificare', { replace: true })
      return
    }
    if (user?.role === 'admin') {
      navigate('/admin', { replace: true })
    }
  }, [authLoading, token, user, navigate])

  const loadData = useCallback(async () => {
    if (!token) return
    try {
      const [apps, svcs] = await Promise.all([getMyAppointments(token), getServices()])
      const map: Record<number, Service> = {}
      svcs.forEach((s) => {
        map[s.service_id] = s
      })
      setServicesMap(map)
      setAppointments(apps)
    } catch (err: unknown) {
      setFeedback({
        text: apiError(err, 'Nu am putut încărca programările.'),
        type: 'err',
      })
    } finally {
      setLoading(false)
    }
  }, [token, apiError])

  useEffect(() => {
    if (token && user?.role !== 'admin') {
      void Promise.resolve().then(() => loadData())
    }
  }, [token, user?.role, loadData])

  const handleCancel = async (appointmentId: number) => {
    if (!token) return
    if (!window.confirm(c.cancelConfirm)) {
      return
    }
    setFeedback(null)
    try {
      await cancelMyAppointment(token, appointmentId)
      setFeedback({ text: c.cancelSuccess, type: 'ok' })
      loadData()
    } catch (err: unknown) {
      setFeedback({
        text: apiError(err, 'Nu am putut anula programarea.'),
        type: 'err',
      })
    }
  }

  const handleReviewSubmit = async () => {
    if (!token || !reviewAppId) return
    setSubmittingReview(true)
    setReviewModalErr(null)
    setFeedback(null)
    try {
      await createReview(
        token,
        reviewAppId,
        rating,
        comment.trim() || undefined,
        reviewPhotoFile
      )

      setReviewedApps((prev) => ({ ...prev, [reviewAppId]: true }))

      setReviewAppId(null)
      setComment('')
      setRating(5)
      setReviewPhotoFile(null)

      setFeedback({
        text: c.reviewConfirmSuccess,
        type: 'ok',
      })
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (err: unknown) {
      const msg = apiError(err, 'Nu am putut trimite recenzia.')
      if (msg.toLowerCase().includes('exista deja')) {
        setReviewedApps((prev) => ({ ...prev, [reviewAppId]: true }))
      }
      setReviewModalErr(msg)
    } finally {
      setSubmittingReview(false)
    }
  }

  if (authLoading) {
    return (
      <div className="booking-page">
        <Header />
        <main className="pg-wrap">
          <p className="loading-text">{c.loadingAccount}</p>
        </main>
      </div>
    )
  }

  if (!user) {
    return (
      <div className="booking-page">
        <Header />
        <main className="pg-wrap" style={{ maxWidth: '720px' }}>
          <SessionErrorNotice />
        </main>
        <Footer minimal />
      </div>
    )
  }

  if (user.role === 'admin') {
    return (
      <div className="booking-page">
        <Header />
        <main className="pg-wrap">
          <p className="loading-text">{c.loadingAccount}</p>
        </main>
      </div>
    )
  }

  const statusMap = c.status as Record<string, string>

  return (
    <div className="booking-page">
      <Header />

      <main className="pg-wrap" style={{ maxWidth: '880px' }}>
        <div className="pg-hero">
          <div className="pg-eyebrow">
            <span className="eyebrow-line"></span>
            <span>{c.eyebrow}</span>
          </div>
          <h1 className="pg-titlu">
            {c.hello} <em>{user.first_name}</em>
          </h1>
          <p className="pg-sub">
            {user.email} {user.phone ? `· ${user.phone}` : ''}
          </p>
          <div style={{ marginTop: '18px' }}>
            <Link
              to="/schimba-parola"
              className="setup-btn"
              style={{ textDecoration: 'none', display: 'inline-block' }}
            >
              {c.changePassword}
            </Link>
          </div>
        </div>

        <UnverifiedEmailBanner />

        <SessionErrorNotice />

        {showBookingCreated && (
          <div
            style={{
              background: 'var(--green-pale)',
              border: '1px solid var(--green-border)',
              color: 'var(--green)',
              padding: '14px 20px',
              borderRadius: '14px',
              fontSize: '14px',
              marginBottom: '24px',
              fontWeight: 500,
            }}
          >
            <p style={{ margin: 0 }}>{c.bookingPendingNotice}</p>
            <button
              type="button"
              className="setup-btn"
              onClick={() => setShowBookingCreated(false)}
              style={{ marginTop: '10px' }}
            >
              OK
            </button>
          </div>
        )}

        {feedback && (
          <div
            style={{
              background: feedback.type === 'ok' ? 'var(--green-pale)' : 'var(--red-pale)',
              border: `1px solid ${feedback.type === 'ok' ? 'var(--green-border)' : 'var(--red-border)'}`,
              color: feedback.type === 'ok' ? 'var(--green)' : 'var(--red)',
              padding: '14px 20px',
              borderRadius: '14px',
              fontSize: '14px',
              marginBottom: '24px',
              fontWeight: 500,
            }}
          >
            {feedback.text}
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
          <h2 style={{ fontFamily: "'Cormorant Garamond', serif", fontSize: '30px', fontWeight: 400 }}>
            {c.myAppointments}
          </h2>
          <Link to="/programare" className="btn-book" style={{ padding: '10px 22px', fontSize: '13.5px', minWidth: 'auto' }}>
            {c.newBooking}
          </Link>
        </div>

        {loading ? (
          <div className="empty-state">
            <p>{c.loadingAppointments}</p>
          </div>
        ) : appointments.length === 0 ? (
          <div className="empty-state">
            <p style={{ marginBottom: '20px' }}>{c.noAppointments}</p>
            <Link to="/programare" className="btn-book">
              {c.bookFirstVisit}
            </Link>
          </div>
        ) : (
          <div className="cards-list">
            {appointments.map((app) => {
              const svc = servicesMap[app.service_id]
              const alreadyReviewed = Boolean(app.has_review || reviewedApps[app.appointment_id])
              return (
                <div key={app.appointment_id} className={`prog-card status-${app.status}`}>
                  <div className="prog-info">
                    <div className="prog-top">
                      <span className="prog-name">
                        {svc ? translateServiceName(svc.name, lang) : `${c.serviceFallback} #${app.service_id}`}
                      </span>
                      <span className="prog-tel">{Number(app.price_at_booking).toFixed(0)}€</span>
                      <span className={`status-pill pill-${app.status}`}>
                        {statusMap[app.status] || app.status}
                      </span>
                    </div>
                    <div className="prog-details">
                      <span>
                        {c.dateLabel} {formatDateTime(app.starts_at)}
                      </span>
                      {app.notes && (
                        <span>
                          {c.noteLabel} {app.notes}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="prog-actions">
                    {(app.status === 'pending' || app.status === 'confirmed') && (
                      <button
                        type="button"
                        className="btn-cancel"
                        onClick={() => handleCancel(app.appointment_id)}
                      >
                        {c.cancelBtn}
                      </button>
                    )}

                    {app.status === 'completed' && (
                      <>
                        {alreadyReviewed ? (
                          <span className="status-pill pill-confirmed">{c.reviewSentBadge}</span>
                        ) : (
                          <button
                            type="button"
                            className="btn-complete"
                            onClick={() => {
                              setReviewAppId(app.appointment_id)
                              setRating(5)
                              setComment('')
                              setReviewPhotoFile(null)
                              setReviewModalErr(null)
                            }}
                          >
                            {c.leaveReviewBtn}
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </main>

      {reviewAppId !== null && (
        <ReviewModal
          rating={rating}
          setRating={setRating}
          comment={comment}
          setComment={setComment}
          setReviewPhotoFile={setReviewPhotoFile}
          reviewModalErr={reviewModalErr}
          submittingReview={submittingReview}
          onClose={() => setReviewAppId(null)}
          onSubmit={handleReviewSubmit}
        />
      )}

      <Footer minimal />
    </div>
  )
}
