import { FormEvent, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api, ApiError } from "../../api/client";

interface WaitlistFormProps {
  serviceId: number;
  masterId: number | null;
  date: string;
}

export function WaitlistForm({ serviceId, masterId, date }: WaitlistFormProps) {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [honeypot, setHoneypot] = useState("");
  const [personalDataConsent, setPersonalDataConsent] = useState(false);
  const mutation = useMutation({
    mutationFn: () =>
      api.createWaitlist({
        service_id: serviceId,
        master_id: masterId,
        desired_date: date,
        time_from: "10:00",
        time_to: "22:00",
        guest_name: name.trim(),
        guest_phone: phone.trim(),
        guest_email: email.trim() || null,
        personal_data_consent: personalDataConsent,
        honeypot
      })
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    mutation.mutate();
  }

  if (mutation.isSuccess) {
    return (
      <div className="waitlist-success" role="status">
        <span className="eyebrow">ЗАПРОС ПРИНЯТ</span>
        <h3>Вы в листе ожидания</h3>
        <p>{mutation.data.message}. Мы свяжемся с вами, когда появится подходящее время.</p>
      </div>
    );
  }

  return (
    <form className="waitlist-form" onSubmit={submit}>
      <div>
        <span className="eyebrow">ЛИСТ ОЖИДАНИЯ</span>
        <h3>Сообщить, когда появится время</h3>
        <p>Мы не резервируем слот автоматически. Вы получите ссылку, чтобы подтвердить запись самостоятельно.</p>
      </div>
      <label>
        Имя
        <input value={name} onChange={(event) => setName(event.target.value)} minLength={2} maxLength={80} required autoComplete="name" />
      </label>
      <label>
        Телефон
        <input value={phone} onChange={(event) => setPhone(event.target.value)} type="tel" minLength={5} maxLength={40} required autoComplete="tel" placeholder="Введите номер с кодом страны" />
      </label>
      <label>
        Email <span className="optional-label">необязательно</span>
        <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" maxLength={254} autoComplete="email" />
      </label>
      {mutation.isError ? (
        <p className="form-error" role="alert">
          {mutation.error instanceof ApiError ? mutation.error.message : "Не удалось отправить запрос. Попробуйте ещё раз."}
        </p>
      ) : null}
      <label className="consent-field">
        <input
          type="checkbox"
          required
          checked={personalDataConsent}
          onChange={(event) => setPersonalDataConsent(event.target.checked)}
        />
        <span>
          Согласен на обработку персональных данных для связи по листу ожидания.
          {" "}
          <a href="/privacy" target="_blank" rel="noreferrer">Политика конфиденциальности</a>
        </span>
      </label>
      <label className="honeypot-field" aria-hidden="true">
        Оставьте это поле пустым
        <input
          type="text"
          tabIndex={-1}
          autoComplete="off"
          value={honeypot}
          onChange={(event) => setHoneypot(event.target.value)}
        />
      </label>
      <button className="button button-primary" type="submit" disabled={mutation.isPending}>
        {mutation.isPending ? "Отправляем…" : "Встать в лист ожидания"}
      </button>
    </form>
  );
}
