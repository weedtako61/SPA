import type { Addon, BookingCreatePayload, SpaService } from "../../api/types";

export interface BookingDraft {
  serviceId: number | null;
  addonIds: number[];
  masterId: number | null;
  date: string;
  selectedStart: string;
  step: 1 | 2 | 3 | 4;
}

export interface BookingGuest {
  name: string;
  phone: string;
  email: string;
  healthNotes: string;
  contraindicationsAck: boolean;
  personalDataConsent: boolean;
  honeypot: string;
}

export interface BookingQuote {
  priceMinor: number;
  durationMinutes: number;
}

export const INITIAL_DRAFT: BookingDraft = {
  serviceId: null,
  addonIds: [],
  masterId: null,
  date: "",
  selectedStart: "",
  step: 1
};

export function calculateQuote(service: SpaService, addonIds: number[]): BookingQuote {
  const selected = new Set(addonIds);
  const addons = service.addons.filter((addon) => selected.has(addon.id));
  return {
    priceMinor: service.price_minor + addons.reduce((total, addon) => total + addon.price_minor, 0),
    durationMinutes:
      service.duration_min +
      addons.reduce((total, addon) => total + addon.extra_duration_min, 0)
  };
}

export function toggleAddon(current: number[], addonId: number): number[] {
  return current.includes(addonId)
    ? current.filter((id) => id !== addonId)
    : [...current, addonId];
}

export function canAdvance(step: BookingDraft["step"], draft: BookingDraft, guest?: BookingGuest): boolean {
  if (step === 1) return draft.serviceId !== null;
  if (step === 2) return Boolean(draft.date);
  if (step === 3) {
    return Boolean(
      guest &&
      guest.name.trim().length >= 2 &&
      guest.phone.trim().length >= 5 &&
      guest.contraindicationsAck &&
      guest.personalDataConsent
    );
  }
  return false;
}

const DRAFT_STORAGE_KEY = "aquaspa.booking-draft.v1";

export function saveBookingDraft(draft: BookingDraft): void {
  if (typeof window === "undefined") return;
  const safeDraft: BookingDraft = {
    serviceId: draft.serviceId,
    addonIds: [...new Set(draft.addonIds)],
    masterId: draft.masterId,
    date: draft.date,
    selectedStart: draft.selectedStart,
    step: draft.step > 2 ? 2 : draft.step
  };
  window.sessionStorage.setItem(DRAFT_STORAGE_KEY, JSON.stringify(safeDraft));
}

export function loadBookingDraft(): BookingDraft {
  if (typeof window === "undefined") return INITIAL_DRAFT;
  try {
    const raw = window.sessionStorage.getItem(DRAFT_STORAGE_KEY);
    if (!raw) return INITIAL_DRAFT;
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null) return INITIAL_DRAFT;
    const candidate = value as Partial<BookingDraft>;
    const step: BookingDraft["step"] =
      candidate.step === 1 ? 1 :
      candidate.step === 2 ? 2 :
      candidate.step === 3 ? 2 :
      candidate.step === 4 ? 2 : 1;
    return {
      serviceId: Number.isInteger(candidate.serviceId) ? candidate.serviceId ?? null : null,
      addonIds: Array.isArray(candidate.addonIds)
        ? candidate.addonIds.filter((id): id is number => Number.isInteger(id))
        : [],
      masterId: Number.isInteger(candidate.masterId) ? candidate.masterId ?? null : null,
      date: typeof candidate.date === "string" ? candidate.date : "",
      selectedStart: typeof candidate.selectedStart === "string" ? candidate.selectedStart : "",
      step
    };
  } catch {
    return INITIAL_DRAFT;
  }
}

export function clearBookingDraft(): void {
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(DRAFT_STORAGE_KEY);
  }
}

export function buildBookingPayload(
  service: SpaService,
  startAt: string,
  masterId: number | null,
  addonIds: number[],
  guest: BookingGuest
): BookingCreatePayload {
  return {
    service_id: service.id,
    start_at: startAt,
    master_id: masterId,
    addon_ids: [...new Set(addonIds)],
    guest_name: guest.name.trim(),
    guest_phone: guest.phone.trim(),
    guest_email: guest.email.trim() || null,
    health_notes: guest.healthNotes.trim() || null,
    contraindications_ack: guest.contraindicationsAck,
    personal_data_consent: guest.personalDataConsent,
    honeypot: guest.honeypot
  };
}

export function currencyMinorUnitScale(currency: string): number {
  try {
    const digits = new Intl.NumberFormat("en", {
      style: "currency",
      currency
    }).resolvedOptions().maximumFractionDigits;
    return 10 ** (digits ?? 2);
  } catch {
    return 100;
  }
}

export function formatMoney(priceMinor: number, currency: string): string {
  const scale = currencyMinorUnitScale(currency);
  return new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency,
    minimumFractionDigits: 0,
    maximumFractionDigits: Math.round(Math.log10(scale))
  }).format(priceMinor / scale);
}

export function formatSlotTime(value: string, timeZone?: string): string {
  return new Intl.DateTimeFormat("ru-RU", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone
  }).format(new Date(value));
}

export function createIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  const random = Math.random().toString(36).slice(2);
  return `aq-${Date.now().toString(36)}-${random}`;
}

export function selectedAddons(service: SpaService, addonIds: number[]): Addon[] {
  const selected = new Set(addonIds);
  return service.addons.filter((addon) => selected.has(addon.id));
}
