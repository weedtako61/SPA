import { useEffect, useRef, useState } from "react";
import { ArrowDown, Pause, Play, Volume2, VolumeX } from "lucide-react";
import type { PromoVideo } from "../api/types";

interface HeroProps {
  video: PromoVideo | undefined;
  onBook: () => void;
}

export function Hero({ video, onBook }: HeroProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [saveData, setSaveData] = useState(false);
  const [motionPreferenceReady, setMotionPreferenceReady] = useState(false);
  const [inView, setInView] = useState(true);
  const [muted, setMuted] = useState(true);
  const [paused, setPaused] = useState(false);

  const hasVideo = Boolean(video?.video_url || video?.webm_url);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const updateMotion = () => setReducedMotion(media.matches);
    updateMotion();
    media.addEventListener("change", updateMotion);
    setSaveData(Boolean(navigator.connection?.saveData));
    setMotionPreferenceReady(true);
    return () => media.removeEventListener("change", updateMotion);
  }, []);

  useEffect(() => {
    const element = videoRef.current;
    if (!element || !hasVideo) return;
    if (typeof IntersectionObserver === "undefined") {
      setInView(true);
      return;
    }
    const observer = new IntersectionObserver(
      ([entry]) => setInView(entry.isIntersecting),
      { threshold: 0.08 }
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [hasVideo]);

  useEffect(() => {
    const element = videoRef.current;
    if (!element || !hasVideo) return;
    if (reducedMotion || saveData || paused || !inView) {
      element.pause();
      return;
    }
    void element.play().catch(() => setPaused(true));
  }, [hasVideo, reducedMotion, saveData, paused, inView]);

  useEffect(() => {
    const element = videoRef.current;
    if (!element) return;
    element.muted = muted;
  }, [muted]);

  return (
    <section className="hero" aria-labelledby="hero-title">
      <div className="hero-media" aria-hidden="true">
        {video?.poster_url ? (
          <img
            className="hero-poster"
            src={video.poster_url}
            alt=""
            fetchPriority="high"
            decoding="async"
          />
        ) : null}
        {hasVideo && motionPreferenceReady && !reducedMotion && !saveData ? (
          <video
            ref={videoRef}
            className="hero-video"
            autoPlay={inView && !reducedMotion && !saveData && !paused}
            muted
            loop
            playsInline
            preload={inView ? "metadata" : "none"}
            poster={video?.poster_url ?? undefined}
            tabIndex={-1}
          >
            {video?.webm_url ? <source src={video.webm_url} type="video/webm" /> : null}
            {video?.video_url ? <source src={video.video_url} type="video/mp4" /> : null}
          </video>
        ) : null}
        <div className="hero-scrim" />
        <div className="hero-atmosphere" />
      </div>

      <div className="container hero-content">
        <span className="eyebrow hero-eyebrow">ПРЕМИАЛЬНОЕ ПРОСТРАНСТВО ТЕПЛА</span>
        <h1 id="hero-title">
          Искусство
          <br />
          быть <em>в тепле</em>
        </h1>
        <p className="hero-description">
          Ритуалы, в которых замедляется время. Русская баня, восточный хаммам
          и термальные практики — в пространстве тишины и внимания к деталям.
        </p>
        <div className="hero-actions">
          <button className="button button-primary button-large" onClick={onBook} type="button">
            Выбрать ритуал
          </button>
          <a className="hero-text-link" href="#rituals">
            Почувствовать атмосферу <ArrowDown size={15} />
          </a>
        </div>
      </div>

      {hasVideo && motionPreferenceReady && !reducedMotion && !saveData ? (
        <div className="hero-controls" aria-label="Управление атмосферным видео">
          <button
            className="icon-button"
            type="button"
            aria-label={muted ? "Включить звук" : "Выключить звук"}
            onClick={() => setMuted((value) => !value)}
          >
            {muted ? <VolumeX size={17} /> : <Volume2 size={17} />}
          </button>
          <button
            className="icon-button"
            type="button"
            aria-label={paused ? "Воспроизвести видео" : "Приостановить видео"}
            onClick={() => setPaused((value) => !value)}
          >
            {paused ? <Play size={17} /> : <Pause size={17} />}
          </button>
        </div>
      ) : null}
      <div className="hero-index" aria-hidden="true">01 — 04</div>
    </section>
  );
}
