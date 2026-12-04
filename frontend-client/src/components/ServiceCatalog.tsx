import { useMemo, useState } from "react";
import { ArrowUpRight, Clock3, Droplets, Thermometer } from "lucide-react";
import type { ServiceCategory, SpaService } from "../api/types";
import { formatMoney } from "../features/booking/bookingLogic";

interface ServiceCatalogProps {
  services: SpaService[];
  categories: ServiceCategory[];
  currency: string;
  onBook: (service: SpaService) => void;
}

export function ServiceCatalog({
  services,
  categories,
  currency,
  onBook
}: ServiceCatalogProps) {
  const [category, setCategory] = useState("all");
  const visible = useMemo(
    () => category === "all"
      ? services
      : services.filter((service) => service.category === category),
    [services, category]
  );

  return (
    <section className="section section-catalog" id="services" aria-labelledby="catalog-title">
      <div className="container">
        <div className="section-heading section-heading-row">
          <div>
            <span className="eyebrow">КОЛЛЕКЦИЯ РИТУАЛОВ</span>
            <h2 id="catalog-title">Меню бань, хаммама <em>и ритуалов</em></h2>
          </div>
          <p>Выберите пространство и ритуал, который подходит вашему состоянию сегодня.</p>
        </div>

        <div className="catalog-tabs" role="tablist" aria-label="Категории услуг">
          <button
            className={category === "all" ? "is-active" : ""}
            role="tab"
            aria-selected={category === "all"}
            aria-controls="catalog-panel"
            id="tab-all"
            type="button"
            onClick={() => setCategory("all")}
          >
            Все ритуалы
          </button>
          {categories.map((item) => (
            <button
              className={category === item.slug ? "is-active" : ""}
              role="tab"
              aria-selected={category === item.slug}
              aria-controls="catalog-panel"
              id={`tab-${item.slug}`}
              key={item.id}
              type="button"
              onClick={() => setCategory(item.slug)}
            >
              {item.title}
            </button>
          ))}
        </div>

        <div
          id="catalog-panel"
          role="tabpanel"
          aria-labelledby={`tab-${category}`}
        >
          {visible.length === 0 ? (
            <div className="empty-state">
              <span className="eyebrow">СКОРО В AQUASPA</span>
              <p>В этом разделе пока нет опубликованных программ.</p>
            </div>
          ) : (
            <div className="service-grid">
              {visible.map((service, index) => {
                const media = (service.media ?? []).slice(0, 4);
                return (
                  <article className="service-card" key={service.id}>
                    <div className={`service-card-media media-count-${Math.max(1, media.length)}`}>
                      {media.length > 0 ? media.map((asset) => (
                        asset.media_type === "video" ? (
                          <video
                            key={asset.id}
                            className="service-card-video"
                            controls
                            playsInline
                            preload="metadata"
                            aria-label={asset.alt_text || `Видео: ${service.title}`}
                          >
                            <source src={asset.url} type={asset.mime_type} />
                          </video>
                        ) : (
                          <img
                            key={asset.id}
                            className="service-card-image"
                            src={asset.url}
                            alt={asset.alt_text || service.title}
                            loading="lazy"
                            decoding="async"
                          />
                        )
                      )) : (
                        <div className={`service-card-placeholder service-tone-${service.category}`}>
                          <span className="service-placeholder-index">AQUASPA / 0${index + 1}</span>
                          <span>{service.title}</span>
                          <small>{categories.find((item) => item.slug === service.category)?.title ?? service.category}</small>
                        </div>
                      )}
                    </div>
                    <div className="service-card-content">
                      <div className="service-card-top">
                        <span className="eyebrow">РИТУАЛ / 0{index + 1}</span>
                        {service.is_featured ? <span className="service-featured">Выбор гостей</span> : null}
                      </div>
                      <h3>{service.title}</h3>
                      <p className="service-description">{service.short_desc}</p>
                      {service.description ? <p className="service-long-description">{service.description}</p> : null}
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
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
