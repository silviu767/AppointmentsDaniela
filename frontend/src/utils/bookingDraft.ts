export interface BookingDraft {
  serviceId: number
  dateKey: string
  slotStart: string
  notes: string
  email?: string
  createdAt: number
}

const DRAFT_KEY = 'dn_booking_draft'
const DRAFT_TTL_MS = 60 * 60 * 1000

export function saveBookingDraft(draft: Omit<BookingDraft, 'createdAt'>): void {
  try {
    const value: BookingDraft = { ...draft, createdAt: Date.now() }
    localStorage.setItem(DRAFT_KEY, JSON.stringify(value))
  } catch {
    // Dacă stocarea este indisponibilă, rezervarea poate continua în tabul curent.
  }
}

export function loadBookingDraft(): BookingDraft | null {
  try {
    const raw = localStorage.getItem(DRAFT_KEY)
    if (!raw) return null

    const draft = JSON.parse(raw) as Partial<BookingDraft>
    if (
      typeof draft.serviceId !== 'number' ||
      typeof draft.dateKey !== 'string' ||
      typeof draft.slotStart !== 'string' ||
      typeof draft.notes !== 'string' ||
      typeof draft.createdAt !== 'number' ||
      (draft.email !== undefined && typeof draft.email !== 'string')
    ) {
      clearBookingDraft()
      return null
    }

    if (Date.now() - draft.createdAt > DRAFT_TTL_MS) {
      clearBookingDraft()
      return null
    }

    return draft as BookingDraft
  } catch {
    clearBookingDraft()
    return null
  }
}

export function clearBookingDraft(): void {
  try {
    localStorage.removeItem(DRAFT_KEY)
  } catch {
    // ignorăm erorile de stocare
  }
}

export function hasBookingDraft(): boolean {
  return loadBookingDraft() !== null
}