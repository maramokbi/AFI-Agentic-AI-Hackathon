// Graphiques du tableau de bord : SVG dessinés à la main, données réelles de l'API uniquement.
// Règles : marques fines aux extrémités arrondies, 2 px d'écart entre segments, grille discrète, info-bulle au survol
// et au clavier sur chaque marque, légende dès deux séries, texte toujours dans les encres du thème.
import { useRef, useState, type ReactNode } from "react";

export interface Serie { cle: string; libelle: string; couleur: string }

export function useInfobulle() {
  const boite = useRef<HTMLDivElement>(null);
  const [info, setInfo] = useState<{ x: number; y: number; contenu: ReactNode } | null>(null);
  const montrer = (e: React.MouseEvent | React.FocusEvent, contenu: ReactNode) => {
    const b = boite.current?.getBoundingClientRect();
    const cible = (e.currentTarget as Element).getBoundingClientRect();
    if (!b) return;
    const x = "clientX" in e ? e.clientX - b.left : cible.left + cible.width / 2 - b.left;
    const y = ("clientY" in e ? e.clientY : cible.top) - b.top;
    setInfo({ x, y, contenu });
  };
  const bulle = info && (
    <div role="tooltip" className="pointer-events-none absolute z-10 max-w-64 -translate-x-1/2 -translate-y-[calc(100%+10px)] rounded-md bg-ink px-2.5 py-1.5 text-[12.5px] leading-snug text-white shadow-lg"
      style={{ left: Math.max(70, Math.min(info.x, (boite.current?.clientWidth ?? 0) - 70)), top: info.y }}>
      {info.contenu}
    </div>
  );
  return { boite, montrer, cacher: () => setInfo(null), bulle };
}

export function Legende({ series }: { series: Serie[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[12.5px] text-ink-2">
      {series.map((s) => (
        <li key={s.cle} className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-[3px]" style={{ background: s.couleur }} aria-hidden />{s.libelle}
        </li>
      ))}
    </ul>
  );
}

/** Barres horizontales (une série) : libellé à gauche, valeur au bout de la barre. Chaque barre peut être un lien. */
export function BarresHorizontales({ items, couleur = "var(--color-afi-2)", format = (v: number) => String(v), surClic }:
  { items: { cle: string; libelle: string; valeur: number; detail?: string }[]; couleur?: string;
    format?: (v: number) => string; surClic?: (cle: string) => void }) {
  const max = Math.max(1, ...items.map((i) => i.valeur));
  const { boite, montrer, cacher, bulle } = useInfobulle();
  if (!items.length) return <p className="text-[13px] text-ink-3">Aucune donnée.</p>;
  return (
    <div ref={boite} className="relative space-y-1.5">
      {items.map((i, k) => {
        const contenu = <><b>{i.libelle}</b> : {format(i.valeur)}{i.detail ? <><br />{i.detail}</> : null}</>;
        const Balise = surClic ? "button" : "div";
        return (
          <Balise key={i.cle} {...(surClic ? { type: "button", onClick: () => surClic(i.cle) } : {})}
            onMouseMove={(e: React.MouseEvent) => montrer(e, contenu)} onMouseLeave={cacher}
            onFocus={(e: React.FocusEvent) => montrer(e, contenu)} onBlur={cacher}
            className={`grid w-full grid-cols-[minmax(7rem,38%)_1fr] items-center gap-3 rounded text-start ${surClic ? "cursor-pointer hover:bg-paper" : ""}`}>
            <span className="truncate text-[13px] text-ink-2" title={i.libelle}>{i.libelle}</span>
            <span className="flex items-center gap-2">
              <span className="grandir-x h-3.5 rounded-e-[5px]" style={{ width: `${Math.max(2, (i.valeur / max) * 82)}%`,
                background: `linear-gradient(90deg, color-mix(in srgb, ${couleur} 70%, white), ${couleur})`, animationDelay: `${k * 45}ms` }} />
              <span className="shrink-0 text-[12.5px] font-medium text-ink tnum">{format(i.valeur)}</span>
            </span>
          </Balise>
        );
      })}
      {bulle}
    </div>
  );
}

/** Colonnes empilées (ex. échéances par semaine selon l'urgence). */
export function ColonnesEmpilees({ colonnes, series, hauteur = 150, surClic }:
  { colonnes: { cle: string; libelle: string; valeurs: Record<string, number>; detail?: string }[]; series: Serie[];
    hauteur?: number; surClic?: (cle: string) => void }) {
  const totaux = colonnes.map((c) => series.reduce((a, s) => a + (c.valeurs[s.cle] || 0), 0));
  const max = Math.max(1, ...totaux);
  const pas = max <= 5 ? 1 : max <= 10 ? 2 : Math.ceil(max / 5);
  const graduations = Array.from({ length: Math.floor(max / pas) + 1 }, (_, i) => i * pas);
  const W = 400, H = hauteur, G = 24, B = 20, larg = (W - G) / colonnes.length;
  const y = (v: number) => H - B - (v / (graduations.at(-1)! || 1)) * (H - B - 14);
  const { boite, montrer, cacher, bulle } = useInfobulle();
  return (
    <div ref={boite} className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img"
        aria-label={colonnes.map((c, i) => `${c.libelle} : ${totaux[i]}`).join(", ")}>
        {graduations.map((g) => (
          <g key={g}>
            <line x1={G} x2={W} y1={y(g)} y2={y(g)} stroke="var(--color-line)" strokeWidth={g === 0 ? 1.2 : 0.8} />
            <text x={G - 6} y={y(g) + 4} textAnchor="end" fontSize="10.5" fill="var(--color-ink-3)">{g}</text>
          </g>
        ))}
        {colonnes.map((c, i) => {
          let base = 0;
          const x = G + i * larg + larg * 0.22, w = larg * 0.56;
          const contenu = <><b>{c.detail ?? c.libelle}</b>{series.filter((s) => c.valeurs[s.cle]).map((s) =>
            <div key={s.cle}>{s.libelle} : {c.valeurs[s.cle]}</div>)}{!totaux[i] && <div>Aucune échéance</div>}</>;
          return (
            <g key={c.cle} tabIndex={0} role="button" aria-label={`${c.libelle} : ${totaux[i]} échéance(s)`}
              onMouseMove={(e) => montrer(e, contenu)} onMouseLeave={cacher} onFocus={(e) => montrer(e, contenu)} onBlur={cacher}
              onClick={() => surClic?.(c.cle)} className={surClic ? "cursor-pointer outline-none" : "outline-none"}>
              <rect x={G + i * larg} y={0} width={larg} height={H - B} fill="transparent" className={surClic ? "hover:fill-paper" : ""} />
              <g className="grandir-y" style={{ animationDelay: `${i * 55}ms` }}>
              {series.map((s) => {
                const v = c.valeurs[s.cle] || 0;
                if (!v) return null;
                const y1 = y(base + v), y0 = y(base);
                base += v;
                const haut = base === totaux[i];
                const h = Math.max(1, y0 - y1 - 2);
                return haut
                  ? <path key={s.cle} d={`M${x},${y0 - 2} v${-(h - 4)} q0,-4 4,-4 h${w - 8} q4,0 4,4 v${h - 4} z`} fill={s.couleur} />
                  : <rect key={s.cle} x={x} y={y1} width={w} height={h} fill={s.couleur} />;
              })}
              </g>
              {totaux[i] > 0 && <text x={x + w / 2} y={y(totaux[i]) - 5} textAnchor="middle" fontSize="11" fontWeight="600" fill="var(--color-ink)">{totaux[i]}</text>}
              <text x={x + w / 2} y={H - 6} textAnchor="middle" fontSize="10.5" fill="var(--color-ink-2)">{c.libelle}</text>
            </g>
          );
        })}
      </svg>
      {bulle}
    </div>
  );
}

/** Colonnes groupées (ex. ouvertures prévues au plan / réalisées, par mois). */
export function ColonnesGroupees({ groupes, series, hauteur = 170, repere }:
  { groupes: { cle: string; libelle: string; valeurs: Record<string, number> }[]; series: Serie[]; hauteur?: number;
    repere?: string }) {
  const max = Math.max(1, ...groupes.flatMap((g) => series.map((s) => g.valeurs[s.cle] || 0)));
  const haut = max <= 4 ? 4 : max <= 8 ? 8 : Math.ceil(max / 4) * 4;
  const W = 460, H = hauteur, G = 22, B = 20, larg = (W - G) / groupes.length;
  const y = (v: number) => H - B - (v / haut) * (H - B - 12);
  const w = Math.min(14, (larg * 0.7) / series.length);
  const { boite, montrer, cacher, bulle } = useInfobulle();
  return (
    <div ref={boite} className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img"
        aria-label={groupes.map((g) => `${g.libelle} : ${series.map((s) => `${s.libelle} ${g.valeurs[s.cle] || 0}`).join(", ")}`).join(" ; ")}>
        {[0, haut / 2, haut].map((g) => (
          <g key={g}>
            <line x1={G} x2={W} y1={y(g)} y2={y(g)} stroke="var(--color-line)" strokeWidth={g === 0 ? 1.2 : 0.8} />
            <text x={G - 6} y={y(g) + 4} textAnchor="end" fontSize="10.5" fill="var(--color-ink-3)">{g}</text>
          </g>
        ))}
        {groupes.map((g, i) => {
          const x0 = G + i * larg + (larg - w * series.length - 2 * (series.length - 1)) / 2;
          const contenu = <><b>{g.libelle}</b>{series.map((s) => <div key={s.cle}>{s.libelle} : {g.valeurs[s.cle] || 0}</div>)}</>;
          return (
            <g key={g.cle} tabIndex={0} aria-label={contenu ? g.libelle : undefined} className="outline-none"
              onMouseMove={(e) => montrer(e, contenu)} onMouseLeave={cacher} onFocus={(e) => montrer(e, contenu)} onBlur={cacher}>
              <rect x={G + i * larg} y={0} width={larg} height={H - B} fill={repere === g.cle ? "var(--color-ciel-soft)" : "transparent"} />
              {series.map((s, k) => {
                const v = g.valeurs[s.cle] || 0;
                const yv = y(v), h = y(0) - yv;
                const x = x0 + k * (w + 2);
                return v ? <path key={s.cle} className="grandir-y" style={{ animationDelay: `${i * 40 + k * 60}ms` }}
                  d={`M${x},${y(0)} v${-(h - 3)} q0,-3 3,-3 h${w - 6} q3,0 3,3 v${h - 3} z`} fill={s.couleur} />
                  : <line key={s.cle} x1={x} x2={x + w} y1={y(0) - 0.5} y2={y(0) - 0.5} stroke={s.couleur} strokeWidth={1.5} opacity={0.5} />;
              })}
              <text x={G + i * larg + larg / 2} y={H - 6} textAnchor="middle" fontSize="10.5"
                fill={repere === g.cle ? "var(--color-ink)" : "var(--color-ink-2)"} fontWeight={repere === g.cle ? 600 : 400}>{g.libelle}</text>
            </g>
          );
        })}
      </svg>
      {bulle}
    </div>
  );
}

/** Durées entre deux étapes : un point par marché, la médiane en trait vertical. */
export function BandeDurees({ etapes, couleur = "var(--color-afi-2)", surClic }:
  { etapes: { code: string; libelle: string; n: number; mediane: number; min: number; max: number;
    points: { jours: number; reference: string }[] }[]; couleur?: string; surClic?: (ref: string) => void }) {
  const max = Math.max(10, ...etapes.map((e) => e.max));
  const haut = Math.ceil(max / 30) * 30;
  const { boite, montrer, cacher, bulle } = useInfobulle();
  if (!etapes.length) return <p className="text-[13px] text-ink-3">Pas assez d'étapes datées.</p>;
  const ticks = Array.from({ length: haut / 30 + 1 }, (_, i) => i * 30).filter((_t, i, a) => a.length <= 8 || i % 2 === 0);
  return (
    <div ref={boite} className="relative">
      <div className="grid grid-cols-[minmax(8rem,30%)_1fr] gap-x-3">
        <span />
        <div className="relative mb-1 h-4 text-[10.5px] text-ink-3">
          {ticks.map((t) => <span key={t} className="absolute -translate-x-1/2 tnum rtl:translate-x-1/2" style={{ insetInlineStart: `${(t / haut) * 100}%` }}>{t} j</span>)}
        </div>
        {etapes.map((e) => (
          <div key={e.code} className="contents">
            <p className="py-2 text-[13px] leading-tight text-ink-2">{e.libelle}<br />
              <span className="text-[11.5px] text-ink-3 tnum">{e.n} marchés · {e.min} à {e.max} j</span></p>
            <div className="relative my-2 h-9 border-y border-line/0">
              <div className="absolute inset-x-0 top-1/2 h-px bg-line" />
              {ticks.map((t) => <div key={t} className="absolute top-0 h-full w-px bg-line/60" style={{ insetInlineStart: `${(t / haut) * 100}%` }} />)}
              {/* étendue observée (du plus court au plus long) */}
              <div className="absolute top-1/2 h-3 -translate-y-1/2 rounded-full bg-steel-soft" title={`De ${e.min} à ${e.max} jours`}
                style={{ insetInlineStart: `${(e.min / haut) * 100}%`, width: `${Math.max(1, ((e.max - e.min) / haut) * 100)}%` }} />
              <div className="absolute top-0 h-full w-[3px] -translate-x-1/2 rounded bg-ink rtl:translate-x-1/2" style={{ insetInlineStart: `${(e.mediane / haut) * 100}%` }}
                title={`Médiane : ${e.mediane} jours`} />
              <span className="absolute -top-1.5 -translate-x-1/2 rounded bg-ink px-1 text-[10.5px] font-semibold leading-4 text-white tnum rtl:translate-x-1/2"
                style={{ insetInlineStart: `${(e.mediane / haut) * 100}%` }}>{e.mediane} j</span>
              {e.points.map((p, i) => {
                const contenu = <><b>{p.reference}</b> : {p.jours} jours</>;
                return (
                  <button key={i} type="button" onClick={() => surClic?.(p.reference)} aria-label={`${p.reference} : ${p.jours} jours`}
                    onMouseMove={(ev) => montrer(ev, contenu)} onMouseLeave={cacher} onFocus={(ev) => montrer(ev, contenu)} onBlur={cacher}
                    className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 cursor-pointer rounded-full ring-2 ring-panel hover:scale-125 rtl:translate-x-1/2"
                    style={{ insetInlineStart: `${(p.jours / haut) * 100}%`, background: couleur, opacity: 0.85 }} />
                );
              })}
            </div>
          </div>
        ))}
      </div>
      {bulle}
    </div>
  );
}

/** Barre segmentée unique (ex. lots attribués / infructueux / en cours), avec libellés et pourcentages. */
export function BarreSegmentee({ segments }: { segments: { cle: string; libelle: string; valeur: number; couleur: string }[] }) {
  const total = segments.reduce((a, s) => a + s.valeur, 0) || 1;
  const { boite, montrer, cacher, bulle } = useInfobulle();
  return (
    <div ref={boite} className="relative">
      <div className="flex h-4 gap-[2px] overflow-hidden rounded-[4px]" role="img"
        aria-label={segments.map((s) => `${s.libelle} : ${s.valeur}`).join(", ")}>
        {segments.filter((s) => s.valeur).map((s) => {
          const contenu = <><b>{s.libelle}</b> : {s.valeur} ({Math.round((s.valeur / total) * 100)} %)</>;
          return <div key={s.cle} tabIndex={0} style={{ width: `${(s.valeur / total) * 100}%`, background: s.couleur }}
            onMouseMove={(e) => montrer(e, contenu)} onMouseLeave={cacher} onFocus={(e) => montrer(e, contenu)} onBlur={cacher} />;
        })}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[12.5px] text-ink-2">
        {segments.map((s) => (
          <li key={s.cle} className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-[3px]" style={{ background: s.couleur }} aria-hidden />
            {s.libelle} <span className="font-semibold text-ink tnum">{s.valeur}</span>
          </li>
        ))}
      </ul>
      {bulle}
    </div>
  );
}

// ordre fixe des couleurs catégorielles (charte AFI), jamais recyclé : au-delà de 6 valeurs, barres
export const PALETTE = ["#0A6FA9", "#CE651B", "#6B4FA0", "#00793A", "#04A3CF", "#B8322A"]; // validée (daltonisme compris)

/** Anneau (≤ 6 parts) avec légende directe : valeur et pourcentage toujours écrits. */
export function Anneau({ items, format = (v: number) => String(v) }:
  { items: { cle: string; libelle: string; valeur: number }[]; format?: (v: number) => string }) {
  const total = items.reduce((a, i) => a + i.valeur, 0) || 1;
  const { boite, montrer, cacher, bulle } = useInfobulle();
  let angle = -Math.PI / 2;
  const R = 70, r = 44, C = 90;
  const arcs = items.map((it, k) => {
    const a0 = angle, a1 = angle + (it.valeur / total) * Math.PI * 2 - 0.02;
    angle += (it.valeur / total) * Math.PI * 2;
    const p = (rad: number, a: number) => `${C + rad * Math.cos(a)},${C + rad * Math.sin(a)}`;
    const grand = a1 - a0 > Math.PI ? 1 : 0;
    return { it, couleur: PALETTE[k], d: `M${p(R, a0)} A${R},${R} 0 ${grand} 1 ${p(R, a1)} L${p(r, a1)} A${r},${r} 0 ${grand} 0 ${p(r, a0)} Z` };
  });
  return (
    <div ref={boite} className="relative flex flex-wrap items-center gap-6">
      <svg viewBox="0 0 180 180" className="h-44 w-44 shrink-0" role="img" aria-label={items.map((i) => `${i.libelle} : ${format(i.valeur)}`).join(", ")}>
        {arcs.map(({ it, couleur, d }, k) => (
          <path key={it.cle} d={d} fill={couleur} tabIndex={0} className="ouvrir-arc cursor-pointer outline-none transition-opacity hover:opacity-80"
            style={{ animationDelay: `${k * 70}ms` }}
            onMouseMove={(e) => montrer(e, <><b>{it.libelle}</b> : {format(it.valeur)} ({Math.round((it.valeur / total) * 100)} %)</>)}
            onMouseLeave={cacher} onFocus={(e) => montrer(e, <><b>{it.libelle}</b> : {format(it.valeur)}</>)} onBlur={cacher} />
        ))}
        <text x={C} y={C - 2} textAnchor="middle" fontSize={format(total).length > 7 ? 14 : format(total).length > 4 ? 18 : 22} fontWeight="700" fill="var(--color-ink)">{format(total)}</text>
        <text x={C} y={C + 16} textAnchor="middle" fontSize="10.5" fill="var(--color-ink-3)">total</text>
      </svg>
      <ul className="min-w-40 flex-1 space-y-2 text-[13.5px]">
        {arcs.map(({ it, couleur }) => (
          <li key={it.cle} className="flex items-center gap-2">
            <span className="h-3 w-3 shrink-0 rounded-[3px]" style={{ background: couleur }} aria-hidden />
            <span className="flex-1 truncate text-ink-2" dir="auto" title={it.libelle}>{it.libelle}</span>
            <span className="font-semibold text-ink tnum">{format(it.valeur)}</span>
            <span className="w-10 text-end text-[12px] text-ink-3 tnum">{Math.round((it.valeur / total) * 100)} %</span>
          </li>
        ))}
      </ul>
      {bulle}
    </div>
  );
}
