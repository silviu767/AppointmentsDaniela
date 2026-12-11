import { Link } from 'react-router-dom'
import type { Service, Slot, User } from '../../types'
import { useLanguage, translateServiceName } from '../../context/LanguageContext'
import { formatPrice, formatSlotTime } from './bookingUtils'

interface StepClientDetailsProps {
  selectedService: Service
  selectedSlot: Slot
  selectedDateLabel: string
  user: User
  notes: string
  setNotes: (v: string) => void
  honeypot: string
  setHoneypot: (v: string) => void
  submitting: boolean
  onBack: () => void
  onConfirm: () => void
}

export function StepClientDetails({
  selectedService,
  selectedSlot,
  selectedDateLabel,
  user,
  notes,
  setNotes,
  honeypot,
  setHoneypot,
  submitting,
  onBack,
  onConfirm,
}: StepClientDetailsProps) {
  const { lang, t } = useLanguage()
  const b = t.booking

  return (
    <div>
      <button type="button" className="btn-back" onClick={onBack}>
        {b.back}
      </button>
      <h2>{b.step3Title}</h2>
      <p className="pg-card-sub">{b.step3Sub}</p>

      <div className="rezumat-box">
        <strong>{translateServiceName(selectedService.name, lang)}</strong> ·{' '}
        {formatPrice(selectedService.price)} ({selectedService.duration_minutes} {t.home.minutes})
        <br />
        {b.dateLabel} {selectedDateLabel} {b.atHour}{' '}
        <strong>{formatSlotTime(selectedSlot.starts_at)}</strong>
      </div>

      <div
        style={{
          background: 'var(--roz-pale)',
          border: '1px solid var(--border-mid)',
          borderRadius: '16px',
          padding: '16px 20px',
          marginBottom: '22px',
          fontSize: '14px',
        }}
      >
        {b.loggedInAs}{' '}
        <strong style={{ color: 'var(--roz)' }}>
          {user.first_name} {user.last_name}
        </strong>{' '}
        ({user.email})
      </div>

      <div className="form-camp">
        <label>{b.notes}</label>
        <input
          type="text"
          placeholder={b.notesPlaceholder}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
        />
      </div>

      {/* Honeypot */}
      <div style={{ position: 'absolute', left: '-9999px', opacity: 0, pointerEvents: 'none' }} aria-hidden="true">
        <input
          type="text"
          tabIndex={-1}
          autoComplete="off"
          value={honeypot}
          onChange={(e) => setHoneypot(e.target.value)}
        />
      </div>

      <p
        className="privacy-notice"
        style={{ fontSize: '12px', color: '#999', marginTop: '16px', lineHeight: 1.6 }}
      >
        {b.privacyPrefix}
        <Link to="/privacy" target="_blank" style={{ color: 'var(--roz)', textDecoration: 'underline' }}>
          {b.privacyLink}
        </Link>
        {b.privacySuffix}
      </p>

      <button
        type="button"
        className="btn-confirma"
        disabled={submitting}
        onClick={onConfirm}
      >
        {submitting ? b.submittingBtn : b.confirmBtn}
      </button>
    </div>
  )
}
