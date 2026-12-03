import { Award, ArrowUpRight } from "lucide-react";
import type { Master } from "../api/types";

interface MastersProps {
  masters: Master[];
  onBook: () => void;
}

export function Masters({ masters, onBook }: MastersProps) {
  return (
    <section className="section section-masters" id="masters" aria-labelledby="masters-title">
      <div className="container">
        <div className="section-heading section-heading-row">
          <div>
            <span className="eyebrow">ЛЮДИ AQUASPA</span>
            <h2 id="masters-title">В руках <em>мастеров</em></h2>
          </div>
          <p>Опыт, деликатность и уважение к индивидуальному ритму каждого гостя.</p>
        </div>
        {masters.length === 0 ? (
          <div className="empty-state"><p>Информация о мастерах скоро появится.</p></div>
        ) : (
          <div className="masters-grid">
            {masters.map((master, index) => (
              <article className="master-card" key={master.id}>
                <div className={`master-portrait portrait-${index % 4}`}>
                  {master.avatar_url ? (
                    <img src={master.avatar_url} alt={`Портрет мастера ${master.full_name}`} loading="lazy" />
                  ) : (
                    <span aria-hidden="true">{master.full_name.split(" ").map((part) => part[0]).join("")}</span>
                  )}
                </div>
                <div className="master-info">
                  <span className="eyebrow">{master.specialty}</span>
                  <h3>{master.full_name}</h3>
                  <p>{master.bio}</p>
                  <div className="master-experience"><Award size={15} /> Опыт {master.experience_years} лет</div>
                  <button type="button" onClick={onBook}>Выбрать мастера <ArrowUpRight size={15} /></button>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
