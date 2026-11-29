// Graphiques ajoutés : courbe (aire), jauge, entonnoir des étapes, calendrier des échéances, mini-courbe.
// Mêmes règles que Graphiques.tsx : données réelles uniquement, info-bulle au survol et au clavier, encres du thème.
import { useId, useState } from "react";
import { useInfobulle, type Serie } from "./Graphiques";

const idSvg = (id: string) => "g" + id.replace(/[^a-zA-Z0-9]/g, "");

/** Pas de graduation « rond » (1, 2, 5 × 10ⁿ) pour environ quatre lignes de grille. */
export function pasJoli(max: number) {
  const brut = Math.max(max, 1) / 4;
  const p = 10 ** Math.floor(Math.log10(brut));
  const n = brut / p;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p;
}

/** Courbe lisse sans dépassement (interpolation monotone de Fritsch–Carlson). */
function cheminLisse(pts: [number, number][]) {
  const n = pts.length;
  if (n === 0) return "";
  if (n === 1) return `M${pts[0][0]},${pts[0][1]}`;
  const s: number[] = [], t: number[] = [];
  for (let i = 0; i < n - 1; i++) s.push((pts[i + 1][1] - pts[i][1]) / (pts[i + 1][0] - pts[i][0] || 1));
  t[0] = s[0]; t[n - 1] = s[n - 2];
  for (let i = 1; i < n - 1; i++) t[i] = s[i - 1] * s[i] <= 0 ? 0 : (s[i - 1] + s[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (s[i] === 0) { t[i] = 0; t[i + 1] = 0; continue; }
    const a = t[i] / s[i], b = t[i + 1] / s[i], h = a * a + b * b;
    if (h > 9) { const k = 3 / Math.sqrt(h); t[i] = k * a * s[i]; t[i + 1] = k * b * s[i]; }
  }
  let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 0; i < n - 1; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[i + 1], dx = (x1 - x0) / 3;
    d += ` C${x0 + dx},${y0 + t[i] * dx} ${x1 - dx},${y1 - t[i + 1] * dx} ${x1},${y1}`;
  }
  return d;
}

/** Courbes : la 1re série en aire dégradée, les suivantes en traits ; libellé direct au bout ; repère « aujourd'hui ». */
export function Courbe({ points, series, hauteur = 220, repere, format = (v: number) => String(v), libelleRepere = "aujourd'hui" }:
  { points: { cle: string; libelle: string; valeurs: Record<string, number> }[]; series: Serie[]; hauteur?: number;
    repere?: string; format?: (v: number) => string; libelleRepere?: string }) {
  const uid = idSvg(useId());
  const [actif, setActif] = useState<number | null>(null);
  const { boite, montrer, cacher, bulle } = useInfobulle();
  if (points.length < 2) return <p className="text-[13px] text-ink-3">Pas assez de points.</p>;
  const W = 520, H = hauteur, G = 34, D = 96, B = 22, T = 18;
  const max = Math.max(1, ...points.flatMap((p) => series.map((s) => p.valeurs[s.cle] || 0)));
  const pas = pasJoli(max), haut = Math.ceil(max / pas) * pas;
  const x = (i: number) => G + (i * (W - G - D)) / (points.length - 1);
  const y = (v: number) => H - B - (v / haut) * (H - B - T);
  const grad = Array.from({ length: Math.round(haut / pas) + 1 }, (_, i) => i * pas);
  const ir = repere ? points.findIndex((p) => p.cle === repere) : -1;
  const larg = (W - G - D) / (points.length - 1);
  // libellés de fin : écartés verticalement s'ils se chevauchent
  const fins = series.map((s) => ({ s, y: y(points.at(-1)!.valeurs[s.cle] || 0) }));
  [...fins].sort((a, b) => a.y - b.y).forEach((f, i, arr) => { if (i && f.y - arr[i - 1].y < 30) f.y = arr[i - 1].y + 30; });
  return (
    <div ref={boite} className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full overflow-visible" role="img"
        aria-label={series.map((s) => `${s.libelle} : ${points.map((p) => `${p.libelle} ${p.valeurs[s.cle] ?? 0}`).join(", ")}`).join(" ; ")}>
        <defs>
          {series.map((s, k) => (
            <linearGradient key={s.cle} id={`${uid}-${k}`} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor={s.couleur} stopOpacity={0.3} /><stop offset="100%" stopColor={s.couleur} stopOpacity={0} />
            </linearGradient>
          ))}
        </defs>
        {grad.map((g) => (
          <g key={g}>
            <line x1={G} x2={W - D + 6} y1={y(g)} y2={y(g)} stroke="var(--color-line)" strokeWidth={g === 0 ? 1.2 : 0.7} strokeDasharray={g === 0 ? undefined : "3 4"} />
            <text x={G - 7} y={y(g) + 4} textAnchor="end" fontSize="10.5" fill="var(--color-ink-3)">{format(g)}</text>
          </g>
        ))}
        {ir >= 0 && (
          <g>
            <line x1={x(ir)} x2={x(ir)} y1={T - 4} y2={H - B} stroke="var(--color-ink-3)" strokeWidth={1} strokeDasharray="2 3" />
            <text x={x(ir)} y={T - 8} textAnchor="middle" fontSize="10" fontWeight="600" fill="var(--color-ink-2)">{libelleRepere}</text>
          </g>
        )}
        {series.map((s, k) => {
          const pts = points.map((p, i) => [x(i), y(p.valeurs[s.cle] || 0)] as [number, number]);
          const d = cheminLisse(pts);
          const fin = fins[k];
          return (
            <g key={s.cle}>
              {k === 0 && <path d={`${d} L${pts.at(-1)![0]},${y(0)} L${pts[0][0]},${y(0)} Z`} fill={`url(#${uid}-${k})`} className="fondu" />}
              <path d={d} pathLength={1} fill="none" stroke={s.couleur} strokeWidth={2.6} strokeLinecap="round" strokeLinejoin="round"
                className="tracer" style={{ animationDelay: `${0.15 + k * 0.25}s` }} />
              <circle cx={pts.at(-1)![0]} cy={pts.at(-1)![1]} r={4} fill={s.couleur} stroke="var(--color-panel)" strokeWidth={2} className="fondu" />
              <text x={pts.at(-1)![0] + 10} y={fin.y + 2} fontSize="12" fontWeight="700" fill={s.couleur}>{format(points.at(-1)!.valeurs[s.cle] || 0)}</text>
              <text x={pts.at(-1)![0] + 10} y={fin.y + 15} fontSize="10" fill="var(--color-ink-3)">{s.libelle.length > 15 ? s.libelle.slice(0, 14) + "…" : s.libelle}</text>
            </g>
          );
        })}
        {actif != null && (
          <g pointerEvents="none">
            <line x1={x(actif)} x2={x(actif)} y1={T} y2={H - B} stroke="var(--color-ink)" strokeOpacity={0.22} />
            {series.map((s) => <circle key={s.cle} cx={x(actif)} cy={y(points[actif].valeurs[s.cle] || 0)} r={4.5} fill={s.couleur} stroke="var(--color-panel)" strokeWidth={2} />)}
          </g>
        )}
        {points.map((p, i) => {
          const contenu = <><b>{p.libelle}</b>{series.map((s) => <div key={s.cle}>{s.libelle} : {format(p.valeurs[s.cle] || 0)}</div>)}</>;
          return (
            <g key={p.cle}>
              <rect x={x(i) - larg / 2} y={0} width={larg} height={H - B} fill="transparent" tabIndex={0} className="outline-none"
                onMouseMove={(e) => { setActif(i); montrer(e, contenu); }} onMouseLeave={() => { setActif(null); cacher(); }}
                onFocus={(e) => { setActif(i); montrer(e, contenu); }} onBlur={() => { setActif(null); cacher(); }} />
              {(points.length <= 12 || i % 2 === 0) && <text x={x(i)} y={H - 6} textAnchor="middle" fontSize="10.5"
                fill={i === ir ? "var(--color-ink)" : "var(--color-ink-3)"} fontWeight={i === ir ? 600 : 400}>{p.libelle}</text>}
            </g>
          );
        })}
      </svg>
      {bulle}
    </div>
  );
}

/** Jauge en demi-cercle : part réalisée d'un total (pourcentage au centre, valeur / total dessous). */
export function Jauge({ valeur, total, libelle, detail, couleur = "var(--color-afi-2)", taille = 210, unite }:
  { valeur: number; total: number; libelle?: string; detail?: string; couleur?: string; taille?: number; unite?: (v: number) => string }) {
  const uid = idSvg(useId());
  const pct = total ? Math.max(0, Math.min(100, (valeur / total) * 100)) : 0;
  const arc = "M20,104 A84,84 0 0 1 188,104";
  const f = unite ?? ((v: number) => String(v));
  return (
    <figure className="mx-auto flex w-full flex-col items-center" style={{ maxWidth: taille }}>
      <svg viewBox="0 0 208 118" className="block h-auto w-full" role="img" aria-label={`${libelle ?? ""} ${Math.round(pct)} %`}>
        <defs><linearGradient id={uid} x1="0" x2="1"><stop offset="0%" stopColor={couleur} stopOpacity={0.5} /><stop offset="100%" stopColor={couleur} /></linearGradient></defs>
        <path d={arc} fill="none" stroke="var(--color-line)" strokeWidth={15} strokeLinecap="round" />
        <path d={arc} fill="none" stroke={`url(#${uid})`} strokeWidth={15} strokeLinecap="round" pathLength={100}
          strokeDasharray="100" strokeDashoffset={100 - pct} className="jauge-arc" />
        <text x="104" y="86" textAnchor="middle" fontSize="33" fontWeight="700" fill="var(--color-ink)">{Math.round(pct)}<tspan fontSize="17" dx="2">%</tspan></text>
        <text x="104" y="107" textAnchor="middle" fontSize="11.5" fill="var(--color-ink-3)">{f(valeur)} / {f(total)}</text>
      </svg>
      {libelle && <figcaption className="mt-1 text-center text-[14px] font-semibold text-ink">{libelle}</figcaption>}
      {detail && <p className="mt-0.5 text-center text-[12px] leading-snug text-ink-3">{detail}</p>}
    </figure>
  );
}

/** Entonnoir des étapes : une barre centrée par étape, l'écart avec l'étape précédente signalé. */
export function Entonnoir({ etapes, couleur = "var(--color-afi-2)", surClic }:
  { etapes: { cle: string; libelle: string; valeur: number; detail?: string }[]; couleur?: string; surClic?: (cle: string) => void }) {
  const max = Math.max(1, ...etapes.map((e) => e.valeur));
  const { boite, montrer, cacher, bulle } = useInfobulle();
  return (
    <div ref={boite} className="relative space-y-1">
      {etapes.map((e, k) => {
        const precedent = etapes[k - 1]?.valeur;
        const perte = precedent != null && e.valeur < precedent ? precedent - e.valeur : 0;
        const teinte = 42 + Math.round((58 * k) / Math.max(1, etapes.length - 1));
        const large = e.valeur / max > 0.14;
        const contenu = <><b>{e.libelle}</b> : {e.valeur}{e.detail ? <><br />{e.detail}</> : null}
          {perte ? <><br />−{perte} par rapport à l'étape précédente</> : null}</>;
        return (
          <button key={e.cle} type="button" onClick={() => surClic?.(e.cle)} disabled={!surClic}
            onMouseMove={(ev) => montrer(ev, contenu)} onMouseLeave={cacher} onFocus={(ev) => montrer(ev, contenu)} onBlur={cacher}
            className="grid w-full grid-cols-[minmax(8.5rem,32%)_1fr_3.4rem] items-center gap-3 rounded-lg px-1 py-0.5 text-start enabled:cursor-pointer enabled:hover:bg-paper">
            <span className="truncate text-[13px] text-ink-2" title={e.libelle}>{e.libelle}</span>
            <span className="flex h-8 items-center justify-center">
              <span className="grandir-x flex h-full items-center justify-center rounded-md text-[12.5px] font-semibold text-white [transform-origin:50%_50%]"
                style={{ width: `${Math.max(e.valeur ? 5 : 1.2, (e.valeur / max) * 100)}%`, animationDelay: `${k * 60}ms`,
                  background: e.valeur ? `color-mix(in srgb, ${couleur} ${teinte}%, white)` : "var(--color-stamp)" }}>
                {large ? e.valeur : ""}
              </span>
            </span>
            <span className={`text-end text-[12px] ${perte || e.valeur === 0 ? "font-semibold text-stamp" : "text-ink-3"}`}>
              {!large && <b className="me-1 text-ink">{e.valeur}</b>}{perte ? `−${perte}` : ""}
            </span>
          </button>
        );
      })}
      {bulle}
    </div>
  );
}

const JOURS_COURTS = { fr: ["L", "M", "M", "J", "V", "S", "D"], ar: ["ن", "ث", "ع", "خ", "ج", "س", "ح"] };
const MOIS_COURTS = { fr: ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
  ar: ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"] };
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** Calendrier des échéances (une case par jour, semaines en colonnes) : plus la case est foncée, plus il y a d'échéances. */
export function CalendrierEcheances({ echeances, aujourdHui, semaines = 18, avant = 3, langue = "fr", surClic }:
  { echeances: { date: string | null; libelle: string; marche: string; statut: string }[]; aujourdHui: string;
    semaines?: number; avant?: number; langue?: "fr" | "ar"; surClic?: (date: string) => void }) {
  const { boite, montrer, cacher, bulle } = useInfobulle();
  const [a, m, j] = aujourdHui.slice(0, 10).split("-").map(Number);
  const jour0 = new Date(a, m - 1, j);
  const lundi = new Date(jour0); lundi.setDate(jour0.getDate() - ((jour0.getDay() + 6) % 7) - avant * 7);
  const parJour = new Map<string, typeof echeances>();
  for (const e of echeances) if (e.date) parJour.set(e.date.slice(0, 10), [...(parJour.get(e.date.slice(0, 10)) ?? []), e]);
  const cols = Array.from({ length: semaines }, (_, w) => Array.from({ length: 7 }, (_, d) => {
    const x = new Date(lundi); x.setDate(lundi.getDate() + w * 7 + d); return x;
  }));
  const auj = iso(jour0);
  const debut = iso(lundi);
  const anterieures = echeances.filter((e) => e.date && e.date.slice(0, 10) < debut);
  const teinte = (n: number, passe: boolean) => !n ? "#e9eef3" : passe
    ? ["", "#f3c4bf", "#e48b82", "#b8322a"][Math.min(3, n)] : ["", "#bfe6f4", "#5fbde3", "#0a6fa9"][Math.min(3, n)];
  return (
    <div ref={boite} className="relative">
      <div className="flex gap-2">
        <div className="grid grid-rows-[16px_repeat(7,1fr)] gap-[3px] text-[10px] text-ink-3">
          <span />{JOURS_COURTS[langue].map((x, i) => <span key={i} className="flex items-center leading-none">{i % 2 === 0 ? x : ""}</span>)}
        </div>
        <div className="grid flex-1 gap-[3px]" style={{ gridTemplateColumns: `repeat(${semaines}, minmax(0, 1fr))` }}>
          {cols.map((col, w) => (
            <div key={w} className="grid grid-rows-[16px_repeat(7,1fr)] gap-[3px]">
              <span className="overflow-visible whitespace-nowrap text-[10px] leading-4 text-ink-3">
                {w === 0 || col.some((x) => x.getDate() === 1) ? MOIS_COURTS[langue][(col.find((x) => x.getDate() === 1) ?? col[0]).getMonth()] : ""}</span>
              {col.map((x) => {
                const k = iso(x), items = parJour.get(k) ?? [], passe = k < auj;
                const contenu = <><b>{x.toLocaleDateString(langue === "ar" ? "ar-TN" : "fr-FR", { weekday: "long", day: "numeric", month: "long" })}</b>
                  {items.length ? items.slice(0, 5).map((e, i) => <div key={i}>{e.marche} — {e.libelle.length > 46 ? e.libelle.slice(0, 45) + "…" : e.libelle}</div>)
                    : <div>{langue === "ar" ? "لا آجال" : "Aucune échéance"}</div>}{items.length > 5 && <div>+ {items.length - 5}</div>}</>;
                return (
                  <button key={k} type="button" aria-label={`${k} : ${items.length}`} onClick={() => items.length && surClic?.(k)}
                    onMouseMove={(e) => montrer(e, contenu)} onMouseLeave={cacher} onFocus={(e) => montrer(e, contenu)} onBlur={cacher}
                    className={`fondu aspect-square w-full rounded-[4px] transition-transform hover:scale-125 ${k === auj ? "ring-2 ring-ink ring-offset-1" : ""} ${x.getDay() % 6 === 0 && !items.length ? "opacity-50" : ""}`}
                    style={{ background: teinte(items.length, passe), animationDelay: `${w * 18}ms` }} />
                );
              })}
            </div>
          ))}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap items-center justify-end gap-x-4 gap-y-1 text-[11.5px] text-ink-3">
        {anterieures.length > 0 && (
          <button type="button" onClick={() => surClic?.(anterieures[0].date!.slice(0, 10))}
            className="me-auto inline-flex items-center gap-1.5 rounded-full bg-stamp-soft px-2.5 py-1 text-[12px] font-semibold text-stamp hover:bg-stamp/15"
            title={anterieures.slice(0, 8).map((e) => `${e.marche} — ${e.libelle}`).join("\n")}>
            <span className="inline-block h-2.5 w-2.5 rounded-[3px] bg-stamp" />
            {langue === "ar" ? `${anterieures.length} آجال منقضية قبل هذه الفترة` : `${anterieures.length} échéance(s) dépassée(s) avant cette période`}
          </button>
        )}
        <span className="flex items-center gap-1">{langue === "ar" ? "أقل" : "Moins"}
          {[0, 1, 2, 3].map((n) => <span key={n} className="inline-block h-3 w-3 rounded-[3px]" style={{ background: teinte(n, false) }} />)}{langue === "ar" ? "أكثر" : "Plus"}</span>
        <span className="flex items-center gap-1"><span className="inline-block h-3 w-3 rounded-[3px]" style={{ background: teinte(2, true) }} />{langue === "ar" ? "منقضية" : "Dépassées"}</span>
        <span className="flex items-center gap-1.5"><span className="inline-block h-3 w-3 rounded-[3px] ring-2 ring-ink ring-offset-1" />{langue === "ar" ? "اليوم" : "Aujourd'hui"}</span>
      </div>
      {bulle}
    </div>
  );
}

/** Mini-courbe (cartes indicateurs) : tendance seule, sans axes. */
export function Sparkline({ valeurs, couleur = "var(--color-afi-2)", hauteur = 38, largeur = 132 }:
  { valeurs: number[]; couleur?: string; hauteur?: number; largeur?: number }) {
  const uid = idSvg(useId());
  if (valeurs.length < 2) return null;
  const max = Math.max(1, ...valeurs);
  const pts = valeurs.map((v, i) => [3 + (i * (largeur - 6)) / (valeurs.length - 1), hauteur - 4 - (v / max) * (hauteur - 10)] as [number, number]);
  const d = cheminLisse(pts);
  return (
    <svg viewBox={`0 0 ${largeur} ${hauteur}`} width={largeur} height={hauteur} aria-hidden className="overflow-visible">
      <defs><linearGradient id={uid} x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor={couleur} stopOpacity={0.3} /><stop offset="100%" stopColor={couleur} stopOpacity={0} /></linearGradient></defs>
      <path d={`${d} L${pts.at(-1)![0]},${hauteur} L${pts[0][0]},${hauteur} Z`} fill={`url(#${uid})`} className="fondu" />
      <path d={d} pathLength={1} fill="none" stroke={couleur} strokeWidth={2} strokeLinecap="round" className="tracer" />
      <circle cx={pts.at(-1)![0]} cy={pts.at(-1)![1]} r={3} fill={couleur} stroke="white" strokeWidth={1.5} />
    </svg>
  );
}
