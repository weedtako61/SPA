import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, XCircle } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import { Footer } from "../components/Footer";
import { Header } from "../components/Header";
import { Meta } from "../components/Meta";
import { formatMoney } from "../features/booking/bookingLogic";

export function CancelBookingPage() {
  const [params] = useSearchParams();
  const code = params.get("code") ?? "";
  const token = params.get("token") ?? "";
  const [cancelled, setCancelled] = useState(false);
  const bookingQuery = useQuery({
    queryKey: ["public-booking", code, token],
    queryFn: () => api.booking(code, token),
    enabled: Boolean(code && token),
    retry: false
  });
  const mutation = useMutation({
    mutationFn: () => api.cancelBooking(code, token),
    onSuccess: () => setCancelled(true)
  });

  return (
    <>
      <Meta title="Управление записью" description="Просмотр и отмена вашей записи в AQUASPA." path="/booking/cancel" />
      <Header />
      <main className="booking-page">
        <div className="container booking-container">
          <div className="booking-title">
            <span className="eyebrow">AQUASPA / МОЯ ЗАПИСЬ</span>
            <h1>Управление <em>визитом</em></h1>
          </div>
          <section className="booking-panel cancel-panel">
            {!code || !token ? (
              <div className="error-state" role="alert">Ссылка управления неполная. Откройте ссылку из сообщения с подтверждением.</div>
            ) : bookingQuery.isLoading ? (
              <div className="loading-state" role="status">Загружаем вашу запись…</div>
            ) : bookingQuery.isError ? (
              <div className="error-state" role="alert">
                {bookingQuery.error instanceof ApiError ? bookingQuery.error.message : "Запись не найдена или ссылка недействительна."}
              </div>
            ) : cancelled ? (
              <div className="booking-success">
                <div className="success-icon"><CheckCircle2 size={27} /></div>
                <span className="eyebrow">ОТМЕНА ВЫПОЛНЕНА</span>
                <h2>Запись <em>отменена</em></h2>
                <p>Освободившееся время может быть предложено гостям из листа ожидания.</p>
              </div>
            ) : bookingQuery.data ? (
              <div className="cancel-booking-card">
                <span className="eyebrow">БРОНЬ {bookingQuery.data.code}</span>
                <h2>{bookingQuery.data.service_title}</h2>
                <div className="review-row"><span>Дата и время</span><strong>{new Intl.DateTimeFormat("ru-RU", { dateStyle: "long", timeStyle: "short" }).format(new Date(bookingQuery.data.start_at))}</strong></div>
                <div className="review-row"><span>Продолжительность</span><strong>{bookingQuery.data.duration_min} минут</strong></div>
                <div className="review-row"><span>Стоимость</span><strong>{formatMoney(bookingQuery.data.price_minor, bookingQuery.data.currency)}</strong></div>
                <div className="review-row"><span>Статус</span><strong>{bookingQuery.data.status}</strong></div>
                {mutation.isError ? (
                  <p className="form-error" role="alert">
                    {mutation.error instanceof ApiError ? mutation.error.message : "Не удалось отменить запись."}
                  </p>
                ) : null}
                <button className="button button-primary" type="button" onClick={() => mutation.mutate()} disabled={mutation.isPending || !["pending", "confirmed"].includes(bookingQuery.data.status)}>
                  {mutation.isPending ? "Отменяем…" : "Отменить запись"}
                </button>
                <p className="success-note">Отмена возможна в пределах срока, установленного правилами салона. Перенос оформляется как отмена и новая запись.</p>
              </div>
            ) : null}
            <Link className="text-action" to="/">Вернуться на главную</Link>
          </section>
        </div>
      </main>
      <Footer />
    </>
  );
}
