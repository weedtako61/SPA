"""Strict Pydantic request and response contracts for AQUASPA API."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class ApiError(BaseModel):
    code: str
    message: str


class PromoVideoRead(BaseModel):
    slot_key: Literal["hero_ambient", "reel_banya", "reel_hammam", "reel_thermal"]
    title: str
    subtitle: str
    video_url: str | None
    webm_url: str | None
    poster_url: str | None
    duration_sec: int | None
    is_active: bool
    sort_order: int


class MediaAssetRead(BaseModel):
    id: int
    url: str
    media_type: Literal["image", "video"]
    mime_type: str
    size_bytes: int
    alt_text: str
    sort_order: int = 0


class CategoryWrite(BaseModel):
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    sort_order: int = Field(default=0, ge=0, le=10000)
    is_active: bool = True


class MediaAssetPatch(BaseModel):
    alt_text: str = Field(default="", max_length=255)


class AddonRead(BaseModel):
    id: int
    title: str
    price_minor: int
    extra_duration_min: int


class ServiceRead(BaseModel):
    id: int
    category: str
    slug: str
    title: str
    short_desc: str
    description: str
    duration_min: int
    buffer_min: int
    price_minor: int
    requires_master: bool
    is_featured: bool
    temperature_c: int | None
    humidity_pct: int | None
    addons: list[AddonRead]
    media: list[MediaAssetRead] = Field(default_factory=list)


class MasterRead(BaseModel):
    id: int
    full_name: str
    specialty: str
    experience_years: int
    bio: str
    avatar_url: str | None


class SlotRead(BaseModel):
    start_at: datetime
    end_at: datetime
    master_id: int | None
    room_id: int


class AvailabilityRead(BaseModel):
    service_id: int
    date: date
    timezone: str
    slots: list[SlotRead]


class BookingCreate(BaseModel):
    service_id: int
    start_at: datetime
    master_id: int | None = None
    addon_ids: list[int] = Field(default_factory=list, max_length=20)
    guest_name: str = Field(min_length=2, max_length=80)
    guest_phone: str = Field(min_length=5, max_length=40)
    guest_email: EmailStr | None = None
    health_notes: str | None = Field(default=None, max_length=1000)
    contraindications_ack: bool
    personal_data_consent: bool
    honeypot: str = Field(default="", max_length=200)
    turnstile_token: str | None = Field(default=None, max_length=2048)

    @field_validator("guest_name")
    @classmethod
    def normalize_guest_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("Укажите имя не короче двух символов")
        return normalized

    @field_validator("guest_phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        import phonenumbers

        try:
            parsed = phonenumbers.parse(value, "RU")
        except phonenumbers.NumberParseException as exc:
            raise ValueError("Укажите корректный номер телефона") from exc
        if not phonenumbers.is_valid_number(parsed):
            raise ValueError("Укажите корректный номер телефона")
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)

    @field_validator("addon_ids")
    @classmethod
    def unique_addons(cls, value: list[int]) -> list[int]:
        if len(value) != len(set(value)):
            raise ValueError("Дополнительные услуги не должны повторяться")
        return value

    @field_validator("start_at")
    @classmethod
    def require_aware_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("start_at должен содержать часовой пояс")
        return value


class BookingCreated(BaseModel):
    code: str
    status: Literal["pending", "confirmed"]
    service_title: str
    start_at: datetime
    end_at: datetime
    duration_min: int
    price_minor: int
    currency: str
    hold_expires_at: datetime | None
    cancel_token: str
    cancel_url: str


class BookingPublicRead(BaseModel):
    code: str
    status: str
    service_title: str
    start_at: datetime
    end_at: datetime
    duration_min: int
    price_minor: int
    currency: str
    room_name: str
    master_name: str | None


class WaitlistCreate(BaseModel):
    service_id: int
    master_id: int | None = None
    desired_date: date
    time_from: time
    time_to: time
    guest_name: str = Field(min_length=2, max_length=80)
    guest_phone: str = Field(min_length=5, max_length=40)
    guest_email: EmailStr | None = None
    honeypot: str = Field(default="", max_length=200)
    turnstile_token: str | None = Field(default=None, max_length=2048)

    @field_validator("guest_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("Укажите имя не короче двух символов")
        return normalized

    @field_validator("guest_phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        import phonenumbers

        try:
            parsed = phonenumbers.parse(value, "RU")
        except phonenumbers.NumberParseException as exc:
            raise ValueError("Укажите корректный номер телефона") from exc
        if not phonenumbers.is_valid_number(parsed):
            raise ValueError("Укажите корректный номер телефона")
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)

    @model_validator(mode="after")
    def validate_time_window(self) -> WaitlistCreate:
        if self.time_from >= self.time_to:
            raise ValueError("Время окончания должно быть позже времени начала")
        return self


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class AdminRead(BaseModel):
    id: int
    email: EmailStr
    role: Literal["owner", "manager"]


class ServiceWrite(BaseModel):
    category_id: int
    slug: str = Field(min_length=2, max_length=100, pattern=r"^[a-z0-9-]+$")
    title: str = Field(min_length=2, max_length=160)
    short_desc: str = Field(default="", max_length=300)
    description: str = Field(default="", max_length=10000)
    duration_min: int = Field(gt=0, le=600)
    buffer_min: int = Field(default=15, ge=0, le=180)
    price_minor: int = Field(ge=0)
    requires_master: bool = False
    min_lead_minutes: int = Field(default=60, ge=0, le=43200)
    is_featured: bool = False
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=10000)
    room_ids: list[int] = Field(default_factory=list, max_length=50)
    addon_ids: list[int] = Field(default_factory=list, max_length=50)
    media_ids: list[int] = Field(default_factory=list, max_length=30)


class RoomWrite(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    zone_type: Literal["banya", "hammam", "sauna", "spa_room"]
    temp_c: int | None = Field(default=None, ge=0, le=120)
    humidity_pct: int | None = Field(default=None, ge=0, le=100)
    capacity: int = Field(default=2, ge=1, le=50)
    is_active: bool = True


class AddonWrite(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    price_minor: int = Field(ge=0)
    extra_duration_min: int = Field(default=0, ge=0, le=240)
    is_active: bool = True


class MasterWrite(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    specialty: str = Field(default="", max_length=160)
    experience_years: int = Field(default=0, ge=0, le=80)
    bio: str = Field(default="", max_length=5000)
    avatar_url: str | None = Field(default=None, max_length=500)
    is_active: bool = True
    service_ids: list[int] = Field(default_factory=list)


class ScheduleWrite(BaseModel):
    master_id: int
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def validate_period(self) -> ScheduleWrite:
        if self.start_time >= self.end_time:
            raise ValueError("Время окончания должно быть позже начала")
        return self


class TimeBlockWrite(BaseModel):
    master_id: int | None = None
    room_id: int | None = None
    start_at: datetime
    end_at: datetime
    reason: str = Field(default="", max_length=300)

    @model_validator(mode="after")
    def validate_target_and_range(self) -> TimeBlockWrite:
        if self.master_id is None and self.room_id is None:
            raise ValueError("Необходимо указать мастера или помещение")
        if self.start_at.tzinfo is None or self.end_at.tzinfo is None:
            raise ValueError("Даты блокировки должны содержать часовой пояс")
        if self.start_at >= self.end_at:
            raise ValueError("Дата окончания должна быть позже начала")
        return self


class BookingStatusPatch(BaseModel):
    status: Literal["confirmed", "completed", "cancelled", "no_show", "expired"]


class WaitlistStatusPatch(BaseModel):
    status: Literal["waiting", "notified", "booked", "expired"]


class PromoVideoPatch(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    subtitle: str | None = Field(default=None, max_length=300)
    is_active: bool | None = None
    sort_order: int | None = None


class SalonSettingsPatch(BaseModel):
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    salon_timezone: str | None = Field(default=None, max_length=80)
    working_hours: dict[str, dict[str, str | bool]] | None = None
    slot_step_min: int | None = Field(default=None, ge=5, le=120)
    booking_horizon_days: int | None = Field(default=None, ge=1, le=365)
    pending_ttl_minutes: int | None = Field(default=None, ge=1, le=120)
    cancel_before_hours: int | None = Field(default=None, ge=0, le=720)
    auto_confirm: bool | None = None

    @field_validator("currency")
    @classmethod
    def validate_currency_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.upper()
        if len(normalized) != 3 or not normalized.isalpha():
            raise ValueError("Код валюты должен состоять из трёх латинских букв")
        return normalized

    @field_validator("salon_timezone")
    @classmethod
    def validate_salon_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Неизвестная таймзона") from exc
        return value

    @field_validator("working_hours")
    @classmethod
    def validate_working_hours(
        cls, value: dict[str, dict[str, str | bool]] | None
    ) -> dict[str, dict[str, str | bool]] | None:
        if value is None:
            return None
        if set(value) != {str(day) for day in range(7)}:
            raise ValueError("Рабочие часы должны содержать все семь дней недели")
        for day, hours in value.items():
            if hours.get("closed") is True:
                continue
            opening = hours.get("start")
            closing = hours.get("end")
            if not isinstance(opening, str) or not isinstance(closing, str):
                raise ValueError(f"Для дня {day} укажите start и end в формате HH:MM")
            try:
                start_time = time.fromisoformat(opening)
                end_time = time.fromisoformat(closing)
            except ValueError as exc:
                raise ValueError(f"Некорректный формат времени для дня {day}") from exc
            if start_time >= end_time:
                raise ValueError(f"Время закрытия для дня {day} должно быть позже открытия")
        return value


class PaginatedResponse(BaseModel):
    items: list[dict[str, Any]]
    page: int
    page_size: int
    total: int
