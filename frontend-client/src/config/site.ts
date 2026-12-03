export const siteConfig = {
  name: "AQUASPA",
  tagline: "Искусство быть в тепле",
  publicUrl: (import.meta.env.VITE_PUBLIC_WEB_URL ?? "http://localhost:5173").replace(/\/$/, ""),
  phone: import.meta.env.VITE_SALON_PHONE?.trim() || null,
  address: import.meta.env.VITE_SALON_ADDRESS?.trim() || null,
  mapUrl: import.meta.env.VITE_SALON_MAP_URL?.trim() || null,
  hours: import.meta.env.VITE_SALON_HOURS?.trim() || "Ежедневно, по предварительной записи",
  currency: import.meta.env.VITE_CURRENCY?.trim().toUpperCase() || "RUB"
} as const;

export const contraindications = [
  "Острые воспалительные и инфекционные заболевания, повышенная температура.",
  "Состояния, при которых врач рекомендовал исключить тепловые процедуры.",
  "Беременность и хронические заболевания в стадии обострения — требуется предварительная консультация врача.",
  "Алкогольное опьянение, выраженное недомогание или головокружение."
] as const;
