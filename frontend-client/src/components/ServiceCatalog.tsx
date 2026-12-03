import { useMemo, useState } from "react";
import { ArrowUpRight, Clock3, Droplets, Thermometer } from "lucide-react";
import type { SpaService } from "../api/types";
import { formatMoney } from "../features/booking/bookingLogic";

const tabs = [
  { key: "banya", label: "Бани" },
  { key: "hammam", label: "Хаммам" },
  { key: "sauna", label: "Сауны" },
  { key: "spa", label: "SPA-ритуалы" }
] as const;

interface ServiceCatalogProps {
  services: SpaService[];
  currency: string;
  onBook: (service: SpaService) => void;
}

export function ServiceCatalog({ services, currency, onBook }: ServiceCatalogProps) {
  const [category, setCategory] = useState<string>("banya");
  const visible = useMemo(
    () => services.filter((service) => service.category === category),
    [services, category]
  );

  return (
    <section className="section section-catalog" id="services" aria-labelledby="catalog-title">
      <div className="container">
        <div className="section-heading section-heading-row">
          <div>
            <span className="eyebrow">КОЛЛЕКЦИЯ РИТУАЛОВ</span>
            <h2 id="catalog-title">Выберите своё <em>состояние</em></h2>
          </div>
          <p>Каждая программа создана, чтобы вернуть телу лёгкость, а мыслям — тишину.</p>
        </div>

        <div className="catalog-tabs" role="tablist" aria-label="Категории услуг">
          {tabs.map((tab) => (
            <button
              className={category === tab.key ? "is-active" : ""}
              role="tab"
              aria-selected={category === tab.key}
              aria-controls="catalog-panel"
              id={`tab-${tab.key}`}
              key={tab.key}
              type="button"
              onClick={() => setCategory(tab.key)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div id="catalog-panel" role="tabpanel" aria-labelledby={`tab-${category}`}>
          {visible.length === 0 ? (
            <div className="empty-state">
              <span className="eyebrow">СКОРО В AQUASPA</span>
              <p>В этой коллекции пока нет доступных программ.</p>
            </div>
          ) : (
            <div className="service-grid">
              {visible.map((service, index) => (
                <article className="service-card" key={service.id}>
                  <div className="service-card-top">
                    <span className="eyebrow">РИТУАЛ / 0{index + 1}</span>
                    {service.is_featured ? <span className="service-featured">Выбор гостей</span> : null}
                  </div>
                  <h3>{service.title}</h3>
                  <p className="service-description">{service.short_desc}</p>
                  <div className="service-climate">
                    {service.temperature_c !== null ? (
                      <span><Thermometer size={15} /> {service.temperature_c}°C</span>
                    ) : null}
                    {service.humidity_pct !== null ? (
                      <span><Droplets size={15} /> {service.humidity_pct}%</span>
                    ) : null}
                  </div>
                  <div className="service-card-bottom">
                    <div className="service-meta">
                      <span><Clock3 size={15} /> {service.duration_min} мин</span>
                      <strong>{formatMoney(service.price_minor, currency)}</strong>
                    </div>
                    <button className="service-book-link" type="button" onClick={() => onBook(service)}>
                      Записаться <ArrowUpRight size={16} />
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
