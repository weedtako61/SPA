import { useQuery } from "@tanstack/react-query";
import { ArrowDownRight, ArrowUpRight, Leaf, Waves } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { Faq } from "../components/Faq";
import { Footer } from "../components/Footer";
import { Header } from "../components/Header";
import { Hero } from "../components/Hero";
import { Masters } from "../components/Masters";
import { Meta } from "../components/Meta";
import { ReelExperience } from "../components/ReelExperience";
import { ServiceCatalog } from "../components/ServiceCatalog";
import { siteConfig } from "../config/site";

export function HomePage() {
  const navigate = useNavigate();
  const servicesQuery = useQuery({
    queryKey: ["services"],
    queryFn: () => api.services(),
    staleTime: 60_000
  });
  const categoriesQuery = useQuery({
    queryKey: ["service-categories"],
    queryFn: () => api.categories(),
    staleTime: 60_000
  });
  const mastersQuery = useQuery({
    queryKey: ["masters"],
    queryFn: () => api.masters(),
    staleTime: 60_000
  });
  const videosQuery = useQuery({
    queryKey: ["promo-videos"],
    queryFn: () => api.promoVideos(),
    staleTime: 60_000
  });

  const services = servicesQuery.data?.items ?? [];
  const categories = categoriesQuery.data ?? [];
  const masters = mastersQuery.data?.items ?? [];
  const videos = videosQuery.data ?? [];
  const currency = servicesQuery.data?.currency ?? siteConfig.currency;
  const heroVideo = videos.find((video) => video.slot_key === "hero_ambient");

  function openBooking(slug?: string) {
    const service = slug
      ? services.find((item) => item.slug === slug)
      : undefined;
    navigate(service ? `/booking?service=${encodeURIComponent(service.slug)}` : "/booking");
  }

  const businessSchema = {
    "@context": "https://schema.org",
    "@type": "HealthAndBeautyBusiness",
    name: "AQUASPA",
    description: "Премиальный SPA-комплекс: русская баня, финская сауна, турецкий хаммам и термальные ритуалы.",
    url: siteConfig.publicUrl,
    ...(siteConfig.phone ? { telephone: siteConfig.phone } : {}),
    ...(siteConfig.address ? { address: siteConfig.address } : {}),
    priceRange: "Премиальный ценовой сегмент",
    currenciesAccepted: currency
  };

  return (
    <>
      <Meta
        title="Премиальный SPA-комплекс"
        description="AQUASPA — пространство тепла и восстановления. Русская баня, хаммам, кедровая сауна и термальные ритуалы с онлайн-записью."
      />
      <script type="application/ld+json">{JSON.stringify(businessSchema)}</script>
      <Header />
      <main>
        <Hero video={heroVideo} onBook={() => openBooking()} />

        <section className="intro-strip" aria-label="Философия AQUASPA">
          <div className="container intro-strip-inner">
            <p><span className="intro-number">01</span> Тепло, которое возвращает к себе</p>
            <span className="intro-divider" aria-hidden="true" />
            <p><span className="intro-number">02</span> Внимание к каждому ощущению</p>
            <span className="intro-divider" aria-hidden="true" />
            <p><span className="intro-number">03</span> Время, принадлежащее только вам</p>
          </div>
        </section>

        <section className="section section-rituals" id="rituals" aria-labelledby="rituals-title">
          <div className="container">
            <div className="section-heading section-heading-row">
              <div>
                <span className="eyebrow">АТМОСФЕРА И РИТУАЛЫ</span>
                <h2 id="rituals-title">Почувствуйте <em>пространство</em></h2>
              </div>
              <p>Не просто процедуры, а целая культура бережного отношения к себе.</p>
            </div>
            {videosQuery.isError ? (
              <div className="inline-error" role="status">
                Видео временно недоступны. Атмосфера AQUASPA остаётся с вами.
              </div>
            ) : (
              <ReelExperience videos={videos} onBook={openBooking} />
            )}
          </div>
        </section>

        {servicesQuery.isLoading ? (
          <section className="section"><div className="container loading-state" role="status">Загружаем коллекцию ритуалов…</div></section>
        ) : servicesQuery.isError ? (
          <section className="section"><div className="container error-state" role="alert">Не удалось загрузить услуги. Обновите страницу чуть позже.</div></section>
        ) : (
          <ServiceCatalog
            services={services}
            categories={categories}
            currency={currency}
            onBook={(service) => openBooking(service.slug)}
          />
        )}

        <section className="section section-philosophy">
          <div className="container philosophy-grid">
            <div className="philosophy-art" aria-hidden="true">
              <div className="philosophy-orbit orbit-one" />
              <div className="philosophy-orbit orbit-two" />
              <div className="philosophy-center"><Waves size={38} strokeWidth={1} /></div>
            </div>
            <div className="philosophy-copy">
              <span className="eyebrow">ФИЛОСОФИЯ AQUASPA</span>
              <h2>Равновесие начинается <em>с тишины</em></h2>
              <p>
                Мы объединили традиции разных культур и современный подход к отдыху.
                Здесь не нужно спешить, соответствовать или выбирать между заботой
                о теле и покоем ума.
              </p>
              <div className="philosophy-note"><Leaf size={17} /> Ваш собственный ритм — главный ориентир</div>
              <button className="text-action" type="button" onClick={() => openBooking()}>
                Найти свой ритуал <ArrowUpRight size={16} />
              </button>
            </div>
          </div>
        </section>

        {mastersQuery.isLoading ? (
          <section className="section"><div className="container loading-state" role="status">Знакомимся с мастерами…</div></section>
        ) : mastersQuery.isError ? (
          <section className="section"><div className="container error-state" role="alert">Не удалось загрузить информацию о мастерах.</div></section>
        ) : (
          <Masters masters={masters} onBook={() => openBooking()} />
        )}

        <Faq />

        <section className="closing-cta">
          <div className="closing-cta-inner">
            <span className="eyebrow">ВАШЕ ВРЕМЯ НАЧИНАЕТСЯ ЗДЕСЬ</span>
            <h2>Позвольте себе <em>передышку</em></h2>
            <button className="button button-primary button-large" type="button" onClick={() => openBooking()}>
              Записаться в AQUASPA <ArrowDownRight size={17} />
            </button>
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
