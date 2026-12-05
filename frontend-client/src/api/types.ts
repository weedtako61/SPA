export type ZoneCategory = "banya" | "hammam" | "sauna" | "spa";

export interface Addon {
  id: number;
  title: string;
  price_minor: number;
  extra_duration_min: number;
}

export interface ServiceCategory {
  id: number;
  slug: string;
  title: string;
  description: string;
  sort_order: number;
}

export interface ServiceMedia {
  id: number;
  url: string;
  media_type: "image" | "video";
  mime_type: string;
  size_bytes: number;
  alt_text: string;
  sort_order: number;
}

export interface SpaService {
  id: number;
  category: string;
  slug: string;
  title: string;
  short_desc: string;
  description: string;
  duration_min: number;
  buffer_min: number;
  price_minor: number;
  requires_master: boolean;
  is_featured: boolean;
  temperature_c: number | null;
  humidity_pct: number | null;
  addons: Addon[];
  media: ServiceMedia[];
}

export interface ServiceListResponse {
  items: SpaService[];
  page: number;
  page_size: number;
  total: number;
  currency?: string;
}

export interface Master {
  id: number;
  full_name: string;
  specialty: string;
  experience_years: number;
  bio: string;
  avatar_url: string | null;
}

export interface MasterListResponse {
  items: Master[];
  page: number;
  page_size: number;
  total: number;
}

export interface PromoVideo {
  slot_key: "hero_ambient" | "reel_banya" | "reel_hammam" | "reel_thermal";
  title: string;
  subtitle: string;
  video_url: string | null;
  webm_url: string | null;
  poster_url: string | null;
  duration_sec: number | null;
  is_active: boolean;
  sort_order: number;
}

export interface Slot {
  start_at: string;
  end_at: string;
  master_id: number | null;
  room_id: number;
}

export interface AvailabilityResponse {
  service_id: number;
  date: string;
  timezone: string;
  slots: Slot[];
}

export interface BookingCreatePayload {
  service_id: number;
  start_at: string;
  master_id: number | null;
  addon_ids: number[];
  guest_name: string;
  guest_phone: string;
  guest_email?: string | null;
  health_notes?: string | null;
  contraindications_ack: boolean;
  personal_data_consent: boolean;
  honeypot: string;
}

export interface BookingCreated {
  code: string;
  status: "pending" | "confirmed";
  service_title: string;
  start_at: string;
  end_at: string;
  duration_min: number;
  price_minor: number;
  currency: string;
  hold_expires_at: string | null;
  cancel_token: string;
  cancel_url: string;
}

export interface BookingPublic {
  code: string;
  status: string;
  service_title: string;
  start_at: string;
  end_at: string;
  duration_min: number;
  price_minor: number;
  currency: string;
  room_name: string;
  master_name: string | null;
}

export interface WaitlistPayload {
  service_id: number;
  master_id: number | null;
  desired_date: string;
  time_from: string;
  time_to: string;
  guest_name: string;
  guest_phone: string;
  guest_email?: string | null;
  personal_data_consent: boolean;
  honeypot: string;
}

export interface ApiErrorBody {
  code: string;
  message: string;
}
