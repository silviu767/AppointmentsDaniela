import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Header } from '../components/Header'
import { Footer } from '../components/Footer'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import { getServices, getAvailableSlots, createAppointment } from '../api/client'
import { useApiErrorHandler } from '../hooks/useApiErrorHandler'
import { clearBookingDraft, loadBookingDraft, saveBookingDraft } from '../utils/bookingDraft'
import type { Service, Slot } from '../types'
import { StepServiceSelect } from '../components/booking/StepServiceSelect'
import { StepDateAndSlot } from '../components/booking/StepDateAndSlot'
import { StepClientDetails } from '../components/booking/StepClientDetails'
import { StepBookingSuccess } from '../components/booking/StepBookingSuccess'
import { SessionErrorNotice } from '../components/SessionErrorNotice'
import { BookingAuthGate } from '../components/auth/BookingAuthGate'

export function BookingPage() {
  const [searchParams] = useSearchParams()
  const preselectedId = searchParams.get('service_id')

  const { user, token, refreshUser } = useAuth()
  const { t } = useLanguage()
  const b = t.booking
  const apiError = useApiErrorHandler()

  const [pas, setPas] = useState<number>(1)
  const [services, setServices] = useState<Service[]>([])
  const [loadingServices, setLoadingServices] = useState<boolean>(true)
  const [selectedService, setSelectedService] = useState<Service | null>(null)
  const [draftMessage, setDraftMessage] = useState<string | null>(null)
  const [isRestoringDraft, setIsRestoringDraft] = useState(false)

  const azi = new Date()
  const [calAn, setCalAn] = useState<number>(azi.getFullYear())
  const [calLuna, setCalLuna] = useState<number>(azi.getMonth())

  const [selectedDateKey, setSelectedDateKey] = useState<string | null>(null)
  const [slots, setSlots] = useState<Slot[]>([])
  const [loadingSlots, setLoadingSlots] = useState<boolean>(false)
  const [selectedSlot, setSelectedSlot] = useState<Slot | null>(null)

  const [notes, setNotes] = useState('')
  const [honeypot, setHoneypot] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [verificationMessage, setVerificationMessage] = useState<string | null>(null)
  const navigate = useNavigate()

  useEffect(() => {
    let cancelled = false
    getServices()
      .then((data) => {
        if (cancelled) return
        setServices(data)

        const draft = loadBookingDraft()
        if (draft) {
          const found = data.find((s) => s.service_id === draft.serviceId)
          if (found) {
            const [year, month] = draft.dateKey.split('-').map(Number)
            setSelectedService(found)
            setSelectedDateKey(draft.dateKey)
            setNotes(draft.notes)
            setCalAn(year)
            setCalLuna(month - 1)
            setIsRestoringDraft(true)
            return
          }
          clearBookingDraft()
        }

        if (preselectedId) {
          const found = data.find((s) => String(s.service_id) === preselectedId)
          if (found) {
            setSelectedService(found)
            setPas(2)
          }
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setErrorMsg(apiError(err, b.noActiveServices))
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingServices(false)
      })

    return () => {
      cancelled = true
    }
  }, [preselectedId, b.noActiveServices, apiError, t.booking.restoringDraft])

  useEffect(() => {
    if (!token) return

    const refresh = () => {
      if (document.visibilityState === 'visible') {
        void refreshUser().catch(() => undefined)
      }
    }

    document.addEventListener('visibilitychange', refresh)
    window.addEventListener('focus', refresh)
    return () => {
      document.removeEventListener('visibilitychange', refresh)
      window.removeEventListener('focus', refresh)
    }
  }, [token, refreshUser])

  useEffect(() => {
    if (!isRestoringDraft || !selectedService || !selectedDateKey) return

    const draft = loadBookingDraft()
    if (!draft) {
      void Promise.resolve().then(() => setIsRestoringDraft(false))
      return
    }

    let cancelled = false
    let timedOut = false

    const timeoutId = window.setTimeout(() => {
      timedOut = true
      if (!cancelled) {
        setIsRestoringDraft(false)
        setLoadingSlots(false)
        setDraftMessage(null)
        setErrorMsg(t.booking.slotsTimeout)
        setPas(2)
      }
    }, 15000)

    const restoreDraft = async () => {
      setLoadingSlots(true)

      try {
        const available = await getAvailableSlots(
          selectedService.service_id,
          selectedDateKey,
        )
        if (cancelled || timedOut) return

        setSlots(available)
        const matchingSlot = available.find(
          (slot) => slot.starts_at === draft.slotStart,
        )

        if (matchingSlot) {
          setSelectedSlot(matchingSlot)
          setPas(3)
          setDraftMessage(t.booking.draftRestored)
        } else {
          setSelectedSlot(null)
          setPas(2)
          setDraftMessage(t.booking.slotTaken)
          setErrorMsg(t.booking.slotTaken)
        }
      } catch (err: unknown) {
        if (!cancelled && !timedOut) {
          const message = apiError(err, b.noSlots)
          setErrorMsg(message)
          setDraftMessage(message)
          setPas(2)
        }
      } finally {
        window.clearTimeout(timeoutId)
        if (!cancelled) {
          setLoadingSlots(false)
          setIsRestoringDraft(false)
        }
      }
    }

    void restoreDraft()

    return () => {
      cancelled = true
      window.clearTimeout(timeoutId)
    }
  }, [
    isRestoringDraft,
    selectedService,
    selectedDateKey,
    apiError,
    b.noSlots,
    t.booking.draftRestored,
    t.booking.slotTaken,
    t.booking.slotsTimeout,
  ])

  const schimbaLuna = (dir: number) => {
    let newLuna = calLuna + dir
    let newAn = calAn
    if (newLuna < 0) {
      newLuna = 11
      newAn--
    }
    if (newLuna > 11) {
      newLuna = 0
      newAn++
    }
    setCalLuna(newLuna)
    setCalAn(newAn)
  }

  const selectedDateLabel = (() => {
    if (!selectedDateKey) return ''
    const [y, m, d] = selectedDateKey.split('-').map(Number)
    return `${d} ${b.months[m - 1]} ${y}`
  })()

  const handleSelectZi = async (key: string) => {
    if (!selectedService) return
    setSelectedDateKey(key)
    setSelectedSlot(null)
    setLoadingSlots(true)
    setErrorMsg(null)
    saveBookingDraft({
      serviceId: selectedService.service_id,
      dateKey: key,
      slotStart: '',
      notes,
    })

    try {
      const available = await getAvailableSlots(selectedService.service_id, key)
      setSlots(available)
    } catch (err: unknown) {
      setSlots([])
      setErrorMsg(apiError(err, b.noSlots))
    } finally {
      setLoadingSlots(false)
    }
  }

  const handleConfirmBooking = async () => {
    if (!selectedService || !selectedSlot) return
    if (honeypot.trim() !== '') {
      setPas(4)
      return
    }

    setErrorMsg(null)
    setVerificationMessage(null)
    setSubmitting(true)

    saveBookingDraft({
      serviceId: selectedService.service_id,
      dateKey: selectedDateKey ?? selectedSlot.starts_at.slice(0, 10),
      slotStart: selectedSlot.starts_at,
      notes,
    })

    try {
      if (!user || !token) {
        throw new Error(b.errAuthFailed)
      }

      if (!user.email_verified) {
        saveBookingDraft({
          serviceId: selectedService.service_id,
          dateKey: selectedDateKey ?? selectedSlot.starts_at.slice(0, 10),
          slotStart: selectedSlot.starts_at,
          notes,
          email: user.email ?? undefined,
        })
        setVerificationMessage(t.authPages.emailVerification.verifyBeforeBooking)
        setDraftMessage(null)
        window.scrollTo({ top: 0, behavior: 'smooth' })
        return
      }

      await createAppointment(
        token,
        selectedService.service_id,
        selectedSlot.starts_at,
        notes.trim() || undefined,
      )

      clearBookingDraft()
      setDraftMessage(null)
      setVerificationMessage(null)
      navigate('/contul-meu?booking=created', { replace: true })
    } catch (err: unknown) {
      const message = apiError(err, b.errAuthFailed)
      setErrorMsg(message)
      setDraftMessage(message)
    } finally {
      setSubmitting(false)
    }
  }

  const goToCalendar = () => {
    setPas(2)
    setErrorMsg(null)
    setDraftMessage(t.booking.slotTaken)
    setSelectedSlot(null)
    if (selectedService && selectedDateKey) {
      void handleSelectZi(selectedDateKey)
    }
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const resetApp = () => {
    setPas(1)
    setSelectedService(null)
    setSelectedDateKey(null)
    setSelectedSlot(null)
    setNotes('')
    setErrorMsg(null)
    setVerificationMessage(null)
    setDraftMessage(null)
    setIsRestoringDraft(false)
    clearBookingDraft()
  }

  return (
    <div className="booking-page">
      <Header />

      <main className="pg-wrap">
        <div className="pg-hero">
          <div className="pg-eyebrow">
            <span className="eyebrow-line"></span>
            <span>{b.eyebrow}</span>
          </div>
          <h1 className="pg-titlu">
            {b.titleLine1}
            <br />
            <em>{b.titleLine2}</em>
          </h1>
          <p className="pg-sub">{b.subtitle}</p>
        </div>

        {(verificationMessage || draftMessage) && (
          <div
          className='pg-card'
          role='status'
          style={{marginBottom:' 16px'}}
          >
            {verificationMessage || draftMessage}
          </div>
        )}

        <SessionErrorNotice />

        {isRestoringDraft && (
          <p className="loading-text">{t.booking.restoringDraft}</p>
        )}

        <div className="steps-bar">
          {b.steps.map((label, i) => {
            const nr = i + 1
            const isDone = nr < pas
            const isActiv = nr === pas
            return (
              <div key={label} style={{ display: 'flex', alignItems: 'center' }}>
                <div className="step-dot">
                  <div className={`step-circle ${isDone ? 'done' : isActiv ? 'activ' : ''}`}>
                    {isDone ? '✓' : nr}
                  </div>
                  <div className={`step-label ${isActiv ? 'activ' : ''}`}>{label}</div>
                </div>
                {i < b.steps.length - 1 && (
                  <div className={`step-line ${isDone ? 'done' : ''}`}></div>
                )}
              </div>
            )
          })}
        </div>

        <div className="pg-card">
          {errorMsg && (
            <div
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
              <p style={{ margin: 0 }}>{errorMsg}</p>
              {pas === 2 && selectedService && (
                <button
                  type="button"
                  className="setup-btn"
                  onClick={goToCalendar}
                  style={{ marginTop: '10px' }}
                >
                  {t.booking.rebook}
                </button>
              )}
            </div>
          )}

          <BookingAuthGate>
            {pas === 1 && (
              <StepServiceSelect
                services={services}
                loading={loadingServices}
                onSelectService={(s) => {
                  setSelectedService(s)
                  setSelectedDateKey(null)
                  setSelectedSlot(null)
                  setErrorMsg(null)
                  setPas(2)
                  window.scrollTo({ top: 0, behavior: 'smooth' })
                }}
              />
            )}

            {pas === 2 && selectedService && (
              <StepDateAndSlot
                selectedService={selectedService}
                calAn={calAn}
                calLuna={calLuna}
                selectedDateKey={selectedDateKey}
                selectedDateLabel={selectedDateLabel}
                slots={slots}
                loadingSlots={loadingSlots}
                selectedSlot={selectedSlot}
                onBack={() => {
                  setPas(1)
                  setErrorMsg(null)
                }}
                onChangeMonth={schimbaLuna}
                onSelectDay={handleSelectZi}
                onSelectSlot={(slot) => {
                  setSelectedSlot(slot)
                  setErrorMsg(null)
                  if (selectedService && selectedDateKey) {
                    saveBookingDraft({
                      serviceId: selectedService.service_id,
                      dateKey: selectedDateKey,
                      slotStart: slot.starts_at,
                      notes,
                    })
                  }
                  setTimeout(() => {
                    setPas(3)
                    window.scrollTo({ top: 0, behavior: 'smooth' })
                  }, 200)
                }}
              />
            )}

            {pas === 3 && selectedService && selectedSlot && user && (
              <StepClientDetails
                selectedService={selectedService}
                selectedSlot={selectedSlot}
                selectedDateLabel={selectedDateLabel}
                user={user}
                notes={notes}
                setNotes={setNotes}
                honeypot={honeypot}
                setHoneypot={setHoneypot}
                submitting={submitting}
                onBack={() => {
                  setPas(2)
                  setErrorMsg(null)
                }}
                onConfirm={handleConfirmBooking}
              />
            )}

            {pas === 4 && selectedService && selectedSlot && (
              <StepBookingSuccess
                selectedService={selectedService}
                selectedSlot={selectedSlot}
                selectedDateLabel={selectedDateLabel}
                clientDisplayName={user?.first_name || ''}
                onReset={resetApp}
              />
            )}
          </BookingAuthGate>
        </div>
      </main>

      <Footer minimal />
    </div>
  )
}
