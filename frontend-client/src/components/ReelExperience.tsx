import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, Play, Volume2, VolumeX, X } from "lucide-react";
import type { PromoVideo } from "../api/types";

interface ReelItem {
  slot: PromoVideo["slot_key"];
  title: string;
  subtitle: string;
  label: string;
  tone: string;
  serviceSlug: string;
}

const reels: ReelItem[] = [
  {
    slot: "reel_banya",
    title: "Русская баня",
    subtitle: "Искусство правильного пара",
    label: "01 / ПАР",
    tone: "reel-banya",
    serviceSlug: "russkaya-banya-s-pareniem"
  },
  {
    slot: "reel_hammam",
    title: "Восточный хаммам",
    subtitle: "Ритуал очищения и покоя",
    label: "02 / ВОДА",
    tone: "reel-hammam",
    serviceSlug: "korolevskiy-hammam"
  },
  {
    slot: "reel_thermal",
    title: "Термальные ритуалы",
    subtitle: "Баланс тепла и прохлады",
    label: "03 / БАЛАНС",
    tone: "reel-thermal",
    serviceSlug: "termalnyy-kontrast"
  }
];

interface ReelExperienceProps {
  videos: PromoVideo[];
  onBook: (serviceSlug: string) => void;
}

export function ReelExperience({ videos, onBook }: ReelExperienceProps) {
  const [active, setActive] = useState<ReelItem | null>(null);
  const [muted, setMuted] = useState(false);
  const [previewSlot, setPreviewSlot] = useState<string | null>(null);
  const previousFocus = useRef<HTMLElement | null>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const playerRef = useRef<HTMLVideoElement>(null);

  const activeVideo = active ? videos.find((video) => video.slot_key === active.slot) : undefined;

  useEffect(() => {
    if (!active) return;
    previousFocus.current = document.activeElement instanceof HTMLElement
      ? document.activeElement
      : null;
    const dialog = dialogRef.current;
    const firstFocusable = dialog?.querySelector<HTMLElement>(
      "button, a[href], video[tabindex='0']"
    );
    firstFocusable?.focus();

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setActive(null);
        return;
      }
      if (event.key !== "Tab" || !dialog) return;
      const focusable = Array.from(
        dialog.querySelectorAll<HTMLElement>(
          "button:not([disabled]), a[href], video[tabindex='0']"
        )
      );
      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", onKeyDown);
    document.body.classList.add("modal-open");
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.classList.remove("modal-open");
      previousFocus.current?.focus();
    };
  }, [active]);

  useEffect(() => {
    if (!active || !playerRef.current) return;
    playerRef.current.muted = muted;
    void playerRef.current.play().catch(() => undefined);
  }, [active, muted]);

  function openReel(reel: ReelItem) {
    setMuted(false);
    setActive(reel);
  }

  return (
    <>
      <div className="reel-grid">
        {reels.map((reel) => {
          const video = videos.find((item) => item.slot_key === reel.slot);
          const hasVideo = Boolean(video?.video_url || video?.webm_url);
          const isPreviewing = previewSlot === reel.slot;
          return (
            <button
              className={`reel-card ${reel.tone} ${isPreviewing ? "is-previewing" : ""}`}
              type="button"
              key={reel.slot}
              onMouseEnter={() => {
                if (window.matchMedia("(hover: hover)").matches) setPreviewSlot(reel.slot);
              }}
              onMouseLeave={() => {
                if (window.matchMedia("(hover: hover)").matches) setPreviewSlot(null);
              }}
              onFocus={() => setPreviewSlot(reel.slot)}
              onBlur={() => setPreviewSlot(null)}
              onClick={() => {
                if (
                  window.matchMedia("(hover: none)").matches &&
                  hasVideo &&
                  previewSlot !== reel.slot
                ) {
                  setPreviewSlot(reel.slot);
                  return;
                }
                openReel(reel);
              }}
              aria-label={`Открыть видео: ${reel.title}`}
            >
              <span className="reel-background" aria-hidden="true" />
              {hasVideo && isPreviewing ? (
                <video
                  className="reel-preview"
                  muted
                  loop
                  playsInline
                  autoPlay
                  preload="metadata"
                  poster={video?.poster_url ?? undefined}
                >
                  {video?.webm_url ? <source src={video.webm_url} type="video/webm" /> : null}
                  {video?.video_url ? <source src={video.video_url} type="video/mp4" /> : null}
                </video>
              ) : video?.poster_url ? (
                <img className="reel-preview" src={video.poster_url} alt="" loading="lazy" />
              ) : null}
              <span className="reel-topline">
                <span>{reel.label}</span>
                <ArrowUpRight size={17} />
              </span>
              <span className="reel-play" aria-hidden="true"><Play size={19} fill="currentColor" /></span>
              <span className="reel-caption">
                <strong>{video?.title || reel.title}</strong>
                <small>{video?.subtitle || reel.subtitle}</small>
              </span>
            </button>
          );
        })}
      </div>

      {active ? (
        <div
          className="modal-backdrop"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setActive(null);
          }}
        >
          <div
            className="reel-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="reel-modal-title"
            ref={dialogRef}
          >
            <button className="modal-close" type="button" onClick={() => setActive(null)} aria-label="Закрыть видео">
              <X size={20} />
            </button>
            {activeVideo?.video_url || activeVideo?.webm_url ? (
              <video
                className="modal-video"
                ref={playerRef}
                controls
                autoPlay
                playsInline
                poster={activeVideo.poster_url ?? undefined}
              >
                {activeVideo.webm_url ? <source src={activeVideo.webm_url} type="video/webm" /> : null}
                {activeVideo.video_url ? <source src={activeVideo.video_url} type="video/mp4" /> : null}
              </video>
            ) : (
              <div className={`modal-artwork ${active.tone}`}>
                <span className="eyebrow">AQUASPA — {active.label}</span>
                <span className="modal-artwork-title">{active.title}</span>
                <span className="modal-artwork-caption">{active.subtitle}</span>
              </div>
            )}
            <div className="reel-modal-footer">
              <div>
                <span className="eyebrow">РИТУАЛ AQUASPA</span>
                <h3 id="reel-modal-title">{active.title}</h3>
              </div>
              <button
                className="button button-primary"
                type="button"
                onClick={() => {
                  const slug = active.serviceSlug;
                  setActive(null);
                  onBook(slug);
                }}
              >
                Записаться в эту зону
              </button>
              {activeVideo?.video_url || activeVideo?.webm_url ? (
                <button
                  className="icon-button"
                  type="button"
                  onClick={() => setMuted((value) => !value)}
                  aria-label={muted ? "Включить звук" : "Выключить звук"}
                >
                  {muted ? <VolumeX size={18} /> : <Volume2 size={18} />}
                </button>
              ) : null}
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}
