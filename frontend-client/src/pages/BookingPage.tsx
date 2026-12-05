import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, CalendarDays, Check, Download, ShieldCheck } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { BookingCreated, Slot, SpaService } from "../api/types";
import { Footer } from "../components/Footer";
import { Header } from "../components/Header";
import { Meta } from "../components/Meta";
import { siteConfig, contraindications } from "../config/site";
import { WaitlistForm } from "../features/booking/WaitlistForm";
import {
  INITIAL_DRAFT,
  buildBookingPayload,
  calculateQuote,
  canAdvance,
  clearBookingDraft,
  createIdempotencyKey,
  formatMoney,
  formatSlotTime,
  loadBookingDraft,
  saveBookingDraft,
  toggleAddon,
  type BookingDraft,
  type BookingGuest
} from "../features/booking/bookingLogic";

function todayLocal(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

function addDays(date: string, days: number): string {
  const [year, month, day] = date.split("-").map(Number);
  const result = new Date(year, month - 1, day);
  result.setDate(result.getDate() + days);
  return [
    result.getFullYear(),
    String(result.getMonth() + 1).padStart(2, "0"),
    String(result.getDate()).padStart(2, "0")
  ].join("-");
}

const initialGuest: BookingGuest = {
  name: "",
  phone: "",
  email: "",
  healthNotes: "",
  contraindicationsAck: false,
  personalDataConsent: false,
  honeypot: ""
};

function StepProgress({ step }: { step: BookingDraft["step"] }) {
  const labels = ["Ритуал", "Время", "Гость", "Готово"];
  return (
    <ol className="booking-progress" aria-label="Шаги оформления записи">
      {labels.map((label, index) => {
        const number = index + 1;
        const active = number === step;
        const complete = number < step;
        return (
          <li className={active ? "is-current" : complete ? "is-complete" : ""} key={label}>
            <span className="progress-number">{complete ? <Check size={13} /> : number}</span>
            <span>{label}</span>
          </li>
        );
      })}
    </ol>
  );
}

function SlotButton({
  slot,
  timezone,
  selected,
  onSelect
}: {
  slot: Slot;
  timezone: string;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      className={`slot-button ${selected ? "is-selected" : ""}`}
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
    >
      <span>{formatSlotTime(slot.start_at, timezone)}</span>
      {selected ? <Check size={14} /> : null}
    </button>
  );
}

export function BookingPage() {
  const [searchParams] = useSearchParams();
  const [draft, setDraft] = useState<BookingDraft>(() => {
    const stored = loadBookingDraft();
    const queryDate = searchParams.get("date");
    return {
      ...stored,
      masterId: searchParams.get("master_id") &&
        Number.isInteger(Number(searchParams.get("master_id"))) &&
        Number(searchParams.get("master_id")) > 0
        ? Number(searchParams.get("master_id"))
        : stored.masterId,
      date: queryDate && /^\d{4}-\d{2}-\d{2}$/.test(queryDate) ? queryDate : stored.date,
      selectedStart: searchParams.get("time") ? "" : stored.selectedStart,
      step: queryDate && searchParams.get("time") ? 2 : stored.step
    };
  });
  const [guest, setGuest] = useState<BookingGuest>(initialGuest);
  const [selectedStart, setSelectedStart] = useState(draft.selectedStart);
  const [result, setResult] = useState<BookingCreated | null>(null);
  const [formError, setFormError] = useState("");
  const idempotencyKey = useRef<string | null>(null);

  const servicesQuery = useQuery({
    queryKey: ["services"],
    queryFn: () => api.services(),
    staleTime: 60_000
  });
  const services = servicesQuery.data?.items ?? [];
  const serviceFromUrl = searchParams.get("service");

  useEffect(() => {
    if (!services.length || !serviceFromUrl) return;
    const matching = services.find((service) => service.slug === serviceFromUrl);
    if (matching && matching.id !== draft.serviceId) {
      setSelectedStart("");
      setDraft((current) => ({
        ...current,
        serviceId: matching.id,
        addonIds: [],
        masterId: searchParams.get("master_id") &&
          Number.isInteger(Number(searchParams.get("master_id"))) &&
          Number(searchParams.get("master_id")) > 0
          ? Number(searchParams.get("master_id"))
          : null,
        selectedStart: "",
        step: searchParams.get("date") && searchParams.get("time") ? 2 : 1
      }));
    }
  }, [services, serviceFromUrl, draft.serviceId]);

  useEffect(() => {
    if (result) {
      clearBookingDraft();
    } else {
      saveBookingDraft(draft);
    }
  }, [draft, result]);

  const service = services.find((item) => item.id === draft.serviceId);
  const mastersQuery = useQuery({
    queryKey: ["masters", service?.id],
    queryFn: () => api.masters(service?.id),
    enabled: Boolean(service?.requires_master),
    staleTime: 60_000
  });
  const masters = mastersQuery.data?.items ?? [];

  const availabilityQuery = useQuery({
    queryKey: ["availability", service?.id, draft.date, draft.masterId, draft.addonIds],
    queryFn: () =>
      api.availability(
        service!.id,
        draft.date,
        draft.masterId,
        draft.addonIds
      ),
    enabled: Boolean(service && draft.date && draft.step >= 2),
    staleTime: 15_000,
    refetchOnWindowFocus: true
  });

  useEffect(() => {
    const preferredTime = searchParams.get("time");
    if (!preferredTime || selectedStart || !availabilityQuery.data) return;
    const matchingSlot = availabilityQuery.data.slots.find(
      (slot) => formatSlotTime(slot.start_at, availabilityQuery.data.timezone) === preferredTime
    );
    if (matchingSlot) {
      setSelectedStart(matchingSlot.start_at);
      setDraft((current) => ({ ...current, selectedStart: matchingSlot.start_at }));
    }
  }, [availabilityQuery.data, searchParams, selectedStart]);

  const bookingMutation = useMutation({
    mutationFn: () => {
      if (!service || !selectedStart) throw new Error("Сначала выберите услугу и время.");
      const key = idempotencyKey.current ?? createIdempotencyKey();
      idempotencyKey.current = key;
      return api.createBooking(
        buildBookingPayload(service, selectedStart, draft.masterId, draft.addonIds, guest),
        key
      );
    },
    onSuccess: (booking) => {
      setResult(booking);
      setDraft((current) => ({ ...current, step: 4 }));
      clearBookingDraft();
    },
    onError: (error) => {
      setFormError(
        error instanceof ApiError
          ? error.message
          : "Не удалось создать запись. Проверьте выбранное время и попробуйте ещё раз."
      );
    }
  });

  const slots = availabilityQuery.data?.slots ?? [];
  const currency = servicesQuery.data?.currency ?? siteConfig.currency;
  const quote = useMemo(
    () => service ? calculateQuote(service, draft.addonIds) : null,
    [service, draft.addonIds]
  );
  const minimumDate = todayLocal();
  const maximumDate = addDays(minimumDate, 90);
  const canContinueFromTime = Boolean(
    draft.date && slots.some((slot) => slot.start_at === selectedStart)
  );

  function chooseService(nextService: SpaService) {
    idempotencyKey.current = null;
    setDraft((current) => ({
      ...current,
      serviceId: nextService.id,
      addonIds: [],
      masterId: null,
      selectedStart: "",
      step: 1
    }));
    setSelectedStart("");
    setResult(null);
  }

  function updateDraft(patch: Partial<BookingDraft>) {
    if (
      "serviceId" in patch ||
      "addonIds" in patch ||
      "masterId" in patch ||
      "date" in patch ||
      "selectedStart" in patch
    ) {
      idempotencyKey.current = null;
    }
    setDraft((current) => ({ ...current, ...patch }));
  }

  function goToStep(step: BookingDraft["step"]) {
    setFormError("");
    updateDraft({ step });
  }

  function updateGuest<K extends keyof BookingGuest>(key: K, value: BookingGuest[K]) {
    idempotencyKey.current = null;
    setGuest((current) => ({ ...current, [key]: value }));
  }

  function submitBooking(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    bookingMutation.mutate();
  }

  const selectedSlot = slots.find((slot) => slot.start_at === selectedStart);

  return (
    <>
      <Meta
        title="Онлайн-запись"
        description="Выберите ритуал, мастера и свободное время для посещения AQUASPA."
        path="/booking"
      />
      <Header />
      <main className="booking-page">
        <div className="container booking-container">
          <Link className="back-link" to="/"><ArrowLeft size={15} /> На главную</Link>
          <div className="booking-title">
            <span className="eyebrow">ВАШЕ ВРЕМЯ В AQUASPA</span>
            <h1>Запись на <em>ритуал</em></h1>
            <p>Четыре простых шага — и время для себя уже в календаре.</p>
          </div>

          <div className="booking-panel">
            <StepProgress step={draft.step} />

            {result ? (
              <section className="booking-success" aria-labelledby="booking-success-title" aria-live="polite">
                <div className="success-icon"><Check size={28} /></div>
                <span className="eyebrow">ЗАПИСЬ СОЗДАНА</span>
                <h2 id="booking-success-title">Ваше время <em>сохранено</em></h2>
                <p className="success-lead">
                  {result.status === "pending"
                    ? "Мы удерживаем выбранное время до подтверждения администратором."
                    : "Ваша запись подтверждена."}
                </p>
                <div className="booking-code">
                  <span>КОД БРОНИРОВАНИЯ</span>
                  <strong>{result.code}</strong>
                </div>
                <div className="success-summary">
                  <div><span>Ритуал</span><strong>{result.service_title}</strong></div>
                  <div><span>Дата и время</span><strong>{new Intl.DateTimeFormat("ru-RU", { dateStyle: "long", timeStyle: "short", timeZone: availabilityQuery.data?.timezone ?? "Europe/Moscow" }).format(new Date(result.start_at))}</strong></div>
                  <div><span>Продолжительность</span><strong>{result.duration_min} минут</strong></div>
                  <div><span>Стоимость</span><strong>{formatMoney(result.price_minor, result.currency)}</strong></div>
                  {result.hold_expires_at ? (
                    <div><span>Время удержания</span><strong>{new Intl.DateTimeFormat("ru-RU", { dateStyle: "short", timeStyle: "short" }).format(new Date(result.hold_expires_at))}</strong></div>
                  ) : null}
                </div>
                <div className="success-actions">
                  <a className="button button-primary" href={`/api/v1/bookings/${encodeURIComponent(result.code)}/ics?token=${encodeURIComponent(result.cancel_token)}`}>
                    <Download size={16} /> Добавить в календарь
                  </a>
                  <a className="button button-quiet" href={result.cancel_url}>Управление записью</a>
                </div>
                <p className="success-note">
                  Сохраните код и письмо с подтверждением. Ссылка управления содержит секретный токен — не передавайте её другим.
                </p>
                <button
                  className="text-action"
                  type="button"
                  onClick={() => {
                    setResult(null);
                    setSelectedStart("");
                    setGuest(initialGuest);
                    setDraft(INITIAL_DRAFT);
                    idempotencyKey.current = null;
                  }}
                >
                  Создать ещё одну запись <ArrowRight size={15} />
                </button>
              </section>
            ) : (
              <form className="booking-form" onSubmit={submitBooking}>
                <label className="honeypot-field" aria-hidden="true">
                  Оставьте это поле пустым
                  <input
                    type="text"
                    tabIndex={-1}
                    autoComplete="off"
                    value={guest.honeypot}
                    onChange={(event) => updateGuest("honeypot", event.target.value)}
                  />
                </label>
                {draft.step === 1 ? (
                  <section className="booking-step" aria-labelledby="step-one-title">
                    <div className="step-heading">
                      <span className="eyebrow">ШАГ 01 / 04</span>
                      <h2 id="step-one-title">Выберите <em>ритуал</em></h2>
                      <p>Начните с ощущения, которое хотите получить.</p>
                    </div>

                    {servicesQuery.isLoading ? <div className="loading-state" role="status">Загружаем услуги…</div> : null}
                    {servicesQuery.isError ? <div className="error-state" role="alert">Не удалось загрузить каталог. Обновите страницу.</div> : null}
                    <div className="booking-service-list">
                      {services.map((item) => (
                        <button
                          className={`booking-service-option ${draft.serviceId === item.id ? "is-selected" : ""}`}
                          key={item.id}
                          type="button"
                          onClick={() => chooseService(item)}
                          aria-pressed={draft.serviceId === item.id}
                        >
                          <span className="booking-service-main">
                            <span className="eyebrow">{item.category.toUpperCase()}</span>
                            <strong>{item.title}</strong>
                            <small>{item.short_desc}</small>
                          </span>
                          <span className="booking-service-price">
                            <strong>{formatMoney(item.price_minor, currency)}</strong>
                            <small>{item.duration_min} мин</small>
                          </span>
                          <span className="selection-indicator">{draft.serviceId === item.id ? <Check size={15} /> : null}</span>
                        </button>
                      ))}
                    </div>

                    {service && service.addons.length > 0 ? (
                      <div className="addon-selection">
                        <div className="subsection-heading">
                          <h3>Дополните впечатление</h3>
                          <span className="optional-label">по желанию</span>
                        </div>
                        {service.addons.map((addon) => (
                          <label className="addon-row" key={addon.id}>
                            <input
                              type="checkbox"
                              checked={draft.addonIds.includes(addon.id)}
                              onChange={() => {
                                updateDraft({
                                  addonIds: toggleAddon(draft.addonIds, addon.id),
                                  selectedStart: ""
                                });
                                setSelectedStart("");
                              }}
                            />
                            <span>{addon.title}</span>
                            <small>+{addon.extra_duration_min} мин</small>
                            <strong>+{formatMoney(addon.price_minor, currency)}</strong>
                          </label>
                        ))}
                      </div>
                    ) : null}

                    {service && quote ? (
                      <div className="quote-preview">
                        <span>Предварительный расчёт</span>
                        <strong>{formatMoney(quote.priceMinor, currency)}</strong>
                        <small>{quote.durationMinutes} минут · итоговую стоимость сервер подтвердит при создании записи</small>
                      </div>
                    ) : null}

                    <div className="step-actions">
                      <button className="button button-primary" type="button" disabled={!canAdvance(1, draft)} onClick={() => goToStep(2)}>
                        Выбрать время <ArrowRight size={16} />
                      </button>
                    </div>
                  </section>
                ) : null}

                {draft.step === 2 ? (
                  <section className="booking-step" aria-labelledby="step-two-title">
                    <div className="step-heading">
                      <span className="eyebrow">ШАГ 02 / 04</span>
                      <h2 id="step-two-title">Выберите <em>время</em></h2>
                      <p>Показываем только реальные свободные слоты с учётом длительности ритуала.</p>
                    </div>

                    <div className="selected-service-summary">
                      <div><span>Ритуал</span><strong>{service?.title ?? "Услуга не выбрана"}</strong></div>
                      {quote ? <div><span>Время</span><strong>{quote.durationMinutes} минут</strong></div> : null}
                    </div>

                    {service?.requires_master ? (
                      <label className="field">
                        Мастер
                        <select
                          value={draft.masterId === null ? "any" : String(draft.masterId)}
                          onChange={(event) => {
                            updateDraft({
                              masterId: event.target.value === "any" ? null : Number(event.target.value),
                              selectedStart: ""
                            });
                            setSelectedStart("");
                          }}
                        >
                          <option value="any">Любой свободный мастер</option>
                          {masters.map((master) => <option key={master.id} value={master.id}>{master.full_name} — {master.specialty}</option>)}
                        </select>
                      </label>
                    ) : null}
                    {mastersQuery.isError ? <p className="form-error" role="alert">Не удалось загрузить список мастеров.</p> : null}

                    <label className="field date-field">
                      <span><CalendarDays size={16} /> Дата визита</span>
                      <input
                        type="date"
                        min={minimumDate}
                        max={maximumDate}
                        value={draft.date}
                        onChange={(event) => {
                          updateDraft({ date: event.target.value, selectedStart: "" });
                          setSelectedStart("");
                        }}
                        required
                      />
                    </label>

                    {availabilityQuery.isFetching ? <div className="loading-state" role="status">Проверяем свободное время…</div> : null}
                    {availabilityQuery.isError ? (
                      <div className="error-state" role="alert">
                        {availabilityQuery.error instanceof ApiError ? availabilityQuery.error.message : "Не удалось получить доступные слоты."}
                        <button className="text-action" type="button" onClick={() => void availabilityQuery.refetch()}>Повторить <ArrowRight size={14} /></button>
                      </div>
                    ) : null}

                    {draft.date && !availabilityQuery.isFetching && availabilityQuery.isSuccess ? (
                      slots.length > 0 ? (
                        <div className="slot-section">
                          <div className="subsection-heading">
                            <h3>Свободное время</h3>
                            <span>{slots.length} вариантов</span>
                          </div>
                          <div className="slot-grid">
                            {slots.map((slot) => (
                              <SlotButton
                                key={slot.start_at}
                                slot={slot}
                                timezone={availabilityQuery.data.timezone}
                                selected={selectedStart === slot.start_at}
                                onSelect={() => {
                                  setSelectedStart(slot.start_at);
                                  updateDraft({ selectedStart: slot.start_at });
                                }}
                              />
                            ))}
                          </div>
                          <p className="timezone-note">Время указано для {availabilityQuery.data.timezone}.</p>
                        </div>
                      ) : (
                        <div className="no-slots-state">
                          <span className="eyebrow">НЕТ СВОБОДНОГО ВРЕМЕНИ</span>
                          <h3>На эту дату все слоты заняты</h3>
                          <p>Оставьте контакт — мы сообщим, когда появится подходящее время.</p>
                          {service ? (
                            <WaitlistForm
                              serviceId={service.id}
                              masterId={draft.masterId}
                              date={draft.date}
                            />
                          ) : null}
                        </div>
                      )
                    ) : null}

                    <div className="step-actions step-actions-split">
                      <button className="button button-quiet" type="button" onClick={() => goToStep(1)}>
                        <ArrowLeft size={15} /> Назад
                      </button>
                      <button className="button button-primary" type="button" disabled={!canContinueFromTime} onClick={() => goToStep(3)}>
                        Продолжить <ArrowRight size={16} />
                      </button>
                    </div>
                  </section>
                ) : null}

                {draft.step === 3 ? (
                  <section className="booking-step" aria-labelledby="step-three-title">
                    <div className="step-heading">
                      <span className="eyebrow">ШАГ 03 / 04</span>
                      <h2 id="step-three-title">Данные <em>гостя</em></h2>
                      <p>Регистрация не нужна. Достаточно контактов для подтверждения визита.</p>
                    </div>

                    <div className="guest-fields">
                      <label className="field">
                        Имя
                        <input value={guest.name} onChange={(event) => updateGuest("name", event.target.value)} minLength={2} maxLength={80} required autoComplete="name" />
                      </label>
                      <label className="field">
                        Телефон
                        <input value={guest.phone} onChange={(event) => updateGuest("phone", event.target.value)} type="tel" minLength={5} maxLength={40} required autoComplete="tel" placeholder="Введите номер с кодом страны" />
                        <small>Номер будет нормализован в международный формат при обработке записи.</small>
                      </label>
                      <label className="field">
                        Email <span className="optional-label">необязательно</span>
                        <input value={guest.email} onChange={(event) => updateGuest("email", event.target.value)} type="email" maxLength={254} autoComplete="email" />
                      </label>
                      <label className="field">
                        Пожелания и заметки о самочувствии <span className="optional-label">необязательно</span>
                        <textarea value={guest.healthNotes} onChange={(event) => updateGuest("healthNotes", event.target.value)} rows={3} maxLength={1000} placeholder="Только то, что важно знать мастеру перед процедурой." />
                        <small>Эти сведения видны только уполномоченному сотруднику в карточке вашей записи.</small>
                      </label>
                    </div>

                    <div className="contraindications">
                      <h3>Перед посещением важно</h3>
                      <p>Тепловые процедуры имеют противопоказания. При сомнениях заранее проконсультируйтесь с врачом.</p>
                      <ul>{contraindications.map((item) => <li key={item}>{item}</li>)}</ul>
                      <label className="check-row">
                        <input
                          type="checkbox"
                          checked={guest.contraindicationsAck}
                          onChange={(event) => updateGuest("contraindicationsAck", event.target.checked)}
                          required
                        />
                        Я ознакомился(лась) с противопоказаниями и понимаю ограничения тепловых процедур.
                      </label>
                    </div>

                    <label className="check-row consent-check">
                      <input
                        type="checkbox"
                        checked={guest.personalDataConsent}
                        onChange={(event) => updateGuest("personalDataConsent", event.target.checked)}
                        required
                      />
                      Я согласен(на) на обработку персональных данных согласно <Link to="/privacy" target="_blank" rel="noreferrer">политике конфиденциальности</Link>.
                    </label>
                    <p className="secure-note"><ShieldCheck size={16} /> Данные передаются по защищённому соединению и используются для организации визита.</p>

                    {formError ? <p className="form-error" role="alert">{formError}</p> : null}

                    <div className="step-actions step-actions-split">
                      <button className="button button-quiet" type="button" onClick={() => goToStep(2)}>
                        <ArrowLeft size={15} /> Назад
                      </button>
                      <button className="button button-primary" type="button" disabled={!canAdvance(3, draft, guest)} onClick={() => goToStep(4)}>
                        Проверить запись <ArrowRight size={16} />
                      </button>
                    </div>
                  </section>
                ) : null}

                {draft.step === 4 ? (
                  <section className="booking-step" aria-labelledby="step-four-title">
                    <div className="step-heading">
                      <span className="eyebrow">ШАГ 04 / 04</span>
                      <h2 id="step-four-title">Проверьте <em>детали</em></h2>
                      <p>Убедитесь, что всё верно, и создайте запись.</p>
                    </div>

                    <div className="review-card">
                      <div className="review-row"><span>Ритуал</span><strong>{service?.title}</strong></div>
                      {service?.addons.filter((addon) => draft.addonIds.includes(addon.id)).map((addon) => (
                        <div className="review-row review-subrow" key={addon.id}><span>Дополнение · {addon.title}</span><strong>+{formatMoney(addon.price_minor, currency)}</strong></div>
                      ))}
                      <div className="review-row"><span>Дата</span><strong>{draft.date}</strong></div>
                      <div className="review-row"><span>Начало</span><strong>{selectedSlot ? formatSlotTime(selectedSlot.start_at, availabilityQuery.data?.timezone) : "—"}</strong></div>
                      <div className="review-row"><span>Гость</span><strong>{guest.name}</strong></div>
                      <div className="review-row"><span>Телефон</span><strong>{guest.phone}</strong></div>
                      {guest.email ? <div className="review-row"><span>Email</span><strong>{guest.email}</strong></div> : null}
                      <div className="review-total">
                        <div><span>Предварительная стоимость</span><strong>{quote ? formatMoney(quote.priceMinor, currency) : "—"}</strong></div>
                        <small>Сервер повторно проверит слот и рассчитает итоговую стоимость.</small>
                      </div>
                    </div>

                    {formError ? <p className="form-error" role="alert">{formError}</p> : null}
                    <div className="step-actions step-actions-split">
                      <button className="button button-quiet" type="button" onClick={() => goToStep(3)} disabled={bookingMutation.isPending}>
                        <ArrowLeft size={15} /> Назад
                      </button>
                      <button className="button button-primary" type="submit" disabled={bookingMutation.isPending}>
                        {bookingMutation.isPending ? "Создаём запись…" : "Подтвердить запись"}
                        {!bookingMutation.isPending ? <Check size={16} /> : null}
                      </button>
                    </div>
                  </section>
                ) : null}
              </form>
            )}
          </div>
          <p className="booking-reassurance"><ShieldCheck size={15} /> Без регистрации · Подтверждение по контактам · Прозрачные условия отмены</p>
        </div>
      </main>
      <Footer />
    </>
  );
}
