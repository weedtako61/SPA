import { Link } from "react-router-dom";
import { ArrowUpRight, MapPin, Phone } from "lucide-react";
import { siteConfig } from "../config/site";

const copyrightYear = 2026;

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="container footer-grid">
        <div>
          <Link className="brand footer-brand" to="/">
            <span className="brand-mark">A</span>
            <span className="brand-word">AQUASPA</span>
          </Link>
          <p className="footer-quote">
            Пространство, где тепло становится искусством заботы о себе.
          </p>
        </div>

        <div className="footer-column">
          <span className="eyebrow">ПРОСТРАНСТВО</span>
          <a href="/#services">Ритуалы</a>
          <a href="/#masters">Мастера</a>
          <a href="/#faq">Частые вопросы</a>
          <Link to="/booking">Онлайн-запись</Link>
        </div>

        <div className="footer-column">
          <span className="eyebrow">КОНТАКТЫ</span>
          {siteConfig.address ? (
            <a href={siteConfig.mapUrl ?? undefined} target={siteConfig.mapUrl ? "_blank" : undefined} rel={siteConfig.mapUrl ? "noreferrer" : undefined}>
              <MapPin size={15} /> {siteConfig.address}
              {siteConfig.mapUrl ? <ArrowUpRight size={14} /> : null}
            </a>
          ) : (
            <span><MapPin size={15} /> Адрес — по предварительному запросу</span>
          )}
          {siteConfig.phone ? (
            <a href={`tel:${siteConfig.phone}`}><Phone size={15} /> {siteConfig.phone}</a>
          ) : (
            <span><Phone size={15} /> Контактный номер уточняется</span>
          )}
          <span>{siteConfig.hours}</span>
        </div>
      </div>
      <div className="container footer-bottom">
        <span>© {copyrightYear} AQUASPA. Все права защищены.</span>
        <Link to="/privacy">Политика конфиденциальности</Link>
        <span>Тепло. Тишина. Равновесие.</span>
      </div>
    </footer>
  );
}
