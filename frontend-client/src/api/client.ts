import type {
  ApiErrorBody,
  AvailabilityResponse,
  BookingCreatePayload,
  BookingCreated,
  BookingPublic,
  MasterListResponse,
  PromoVideo,
  ServiceCategory,
  ServiceListResponse,
  WaitlistPayload
} from "./types";

const API_BASE = "/api/v1";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(message: string, code: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers
  });

  if (!response.ok) {
    let body: ApiErrorBody = {
      code: "request_failed",
      message: "Не удалось выполнить запрос. Попробуйте ещё раз."
    };
    try {
      const candidate: unknown = await response.json();
      if (
        typeof candidate === "object" &&
        candidate !== null &&
        "code" in candidate &&
        "message" in candidate
      ) {
        body = candidate as ApiErrorBody;
      }
    } catch {
      // A non-JSON upstream error is represented by the stable fallback message.
    }
    throw new ApiError(body.message, body.code, response.status);
  }

  return (await response.json()) as T;
}

export const api = {
  categories(): Promise<ServiceCategory[]> {
    return request<ServiceCategory[]>("/categories");
  },

  services(category?: string): Promise<ServiceListResponse> {
    const query = new URLSearchParams();
    if (category) query.set("category", category);
    return request<ServiceListResponse>(`/services?${query.toString()}`);
  },

  masters(serviceId?: number): Promise<MasterListResponse> {
    const query = new URLSearchParams();
    if (serviceId !== undefined) query.set("service_id", String(serviceId));
    return request<MasterListResponse>(`/masters?${query.toString()}`);
  },

  promoVideos(): Promise<PromoVideo[]> {
    return request<PromoVideo[]>("/promo-videos");
  },

  availability(
    serviceId: number,
    date: string,
    masterId: number | null,
    addonIds: number[]
  ): Promise<AvailabilityResponse> {
    const query = new URLSearchParams({
      service_id: String(serviceId),
      date
    });
    if (masterId !== null) query.set("master_id", String(masterId));
    addonIds.forEach((id) => query.append("addon_ids", String(id)));
    return request<AvailabilityResponse>(`/availability?${query.toString()}`);
  },

  createBooking(payload: BookingCreatePayload, idempotencyKey: string): Promise<BookingCreated> {
    return request<BookingCreated>("/bookings", {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload)
    });
  },

  booking(code: string, token: string): Promise<BookingPublic> {
    const query = new URLSearchParams({ token });
    return request<BookingPublic>(`/bookings/${encodeURIComponent(code)}?${query}`);
  },

  cancelBooking(code: string, token: string): Promise<{ code: string; status: string; message: string }> {
    const query = new URLSearchParams({ token });
    return request<{ code: string; status: string; message: string }>(`/bookings/${encodeURIComponent(code)}/cancel?${query}`, {
      method: "POST"
    });
  },

  createWaitlist(payload: WaitlistPayload): Promise<{ status: string; message: string }> {
    return request<{ status: string; message: string }>("/waitlist", {
      method: "POST",
      body: JSON.stringify(payload)
    });
  }
};

export function absoluteMediaUrl(path: string | null): string | null {
  if (!path) return null;
  return path.startsWith("/") ? path : `/${path}`;
}
