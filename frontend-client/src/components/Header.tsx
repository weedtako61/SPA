import { Link, useLocation } from "react-router-dom";
import { Menu, X } from "lucide-react";
import { useState } from "react";
import { siteConfig } from "../config/site";

const links = [
  { to: "/#rituals", label: "Атмосфера" },
  { to: "/#services", label: "Ритуалы" },
  { to: "/#masters", label: "Мастера" },
  { to: "/#faq", label: "Вопросы" }
];

export function Header() {
  const [open, setOpen] = useState(false);
  const location = useLocation();

  function closeMenu() {
    setOpen(false);
  }

  return (
    <header className="site-header">
      <div className="container header-inner">
        <Link className="brand" to="/" aria-label="AQUASPA — на главную" onClick={closeMenu}>
          <span className="brand-mark">A</span>
          <span className="brand-word">AQUASPA</span>
        </Link>

        <nav
          id="main-navigation"
          className={`main-nav ${open ? "is-open" : ""}`}
          aria-label="Основная навигация"
        >
          {links.map((link) => (
            <a
              href={link.to}
              key={link.to}
              onClick={closeMenu}
              aria-current={location.hash === link.to.slice(1) ? "location" : undefined}
            >
              {link.label}
            </a>
          ))}
          <div className="mobile-nav-actions">
            {siteConfig.phone ? <a href={`tel:${siteConfig.phone}`}>{siteConfig.phone}</a> : null}
            <Link className="button button-primary" to="/booking" onClick={closeMenu}>
              Записаться
            </Link>
          </div>
        </nav>

        <div className="header-actions">
          {siteConfig.phone ? (
            <a className="header-phone" href={`tel:${siteConfig.phone}`}>
              {siteConfig.phone}
            </a>
          ) : null}
          <Link className="button button-primary header-book" to="/booking">
            Записаться
          </Link>
        </div>

        <button
          className="mobile-menu-button"
          type="button"
          aria-label={open ? "Закрыть меню" : "Открыть меню"}
          aria-expanded={open}
          aria-controls="main-navigation"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X size={21} /> : <Menu size={21} />}
        </button>
      </div>
    </header>
  );
}
