import { describe, expect, it } from "vitest";
import type { SpaService } from "../../api/types";
import {
  INITIAL_DRAFT,
  buildBookingPayload,
  calculateQuote,
  canAdvance,
  clearBookingDraft,
  formatMoney,
  currencyMinorUnitScale,
  loadBookingDraft,
  saveBookingDraft,
  toggleAddon
} from "./bookingLogic";

const service: SpaService = {
  id: 7,
  category: "banya",
  slug: "russian-banya",
  title: "Русская баня",
  short_desc: "Ритуал парения",
  description: "Тестовое описание",
  duration_min: 90,
  buffer_min: 30,
  price_minor: 900000,
  requires_master: true,
  is_featured: true,
  temperature_c: 90,
  humidity_pct: 35,
  addons: [
    { id: 1, title: "Веник", price_minor: 80000, extra_duration_min: 10 },
    { id: 2, title: "Уход", price_minor: 120000, extra_duration_min: 15 }
  ],
  media: []
};

describe("booking quote", () => {
  it("calculates price and duration using catalog values", () => {
    expect(calculateQuote(service, [1, 2])).toEqual({
      priceMinor: 1100000,
      durationMinutes: 115
    });
  });

  it("ignores duplicate addon identifiers", () => {
    expect(calculateQuote(service, [1, 1]).priceMinor).toBe(980000);
  });

  it("toggles add-ons without duplicate values", () => {
    expect(toggleAddon([1], 2)).toEqual([1, 2]);
    expect(toggleAddon([1, 2], 1)).toEqual([2]);
  });

  it("formats currencies with and without fractional minor units", () => {
    expect(currencyMinorUnitScale("RUB")).toBe(100);
    expect(currencyMinorUnitScale("VND")).toBe(1);
    expect(formatMoney(450000, "RUB").replace(/[\s\u00a0\u202f]/g, "")).toContain("4500");
    expect(formatMoney(450000, "VND").replace(/[\s\u00a0\u202f]/g, "")).toContain("450000");
  });
});

describe("booking steps and draft", () => {
  it("only advances with the required values for each step", () => {
    expect(canAdvance(1, INITIAL_DRAFT)).toBe(false);
    expect(canAdvance(1, { ...INITIAL_DRAFT, serviceId: 7 })).toBe(true);
    expect(canAdvance(2, { ...INITIAL_DRAFT, date: "2027-01-01" })).toBe(true);
    expect(
      canAdvance(
        3,
        INITIAL_DRAFT,
        {
          name: "Анна",
          phone: "+79991234567",
          email: "",
          healthNotes: "",
          contraindicationsAck: true,
          personalDataConsent: true,
          honeypot: ""
        }
      )
    ).toBe(true);
  });

  it("persists only a non-personal booking draft", () => {
    saveBookingDraft({
      serviceId: 7,
      addonIds: [1],
      masterId: null,
      date: "2027-01-01",
      selectedStart: "2027-01-01T07:00:00Z",
      step: 2
    });
    expect(loadBookingDraft()).toEqual({
      serviceId: 7,
      addonIds: [1],
      masterId: null,
      date: "2027-01-01",
      selectedStart: "2027-01-01T07:00:00Z",
      step: 2
    });
    clearBookingDraft();
    expect(loadBookingDraft()).toEqual(INITIAL_DRAFT);
  });

  it("does not copy guest details into the booking payload from a draft", () => {
    const payload = buildBookingPayload(service, "2027-01-01T10:00:00Z", 3, [1], {
      name: "Анна",
      phone: "+79991234567",
      email: "anna@example.test",
      healthNotes: "Не использовать цитрусовые масла",
      contraindicationsAck: true,
      personalDataConsent: true,
      honeypot: ""
    });
    expect(payload.guest_name).toBe("Анна");
    expect(payload.health_notes).toContain("цитрусовые");
    expect(payload.honeypot).toBe("");
  });
});
