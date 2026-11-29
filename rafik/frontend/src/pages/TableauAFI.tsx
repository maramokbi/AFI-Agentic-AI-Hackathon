// Vue « Tableau de suivi AFI » : le tableau que les agents connaissent (mêmes groupes de colonnes, mêmes titres, même
// ordre des lignes, lots sous leur consultation), plus lisible : en-têtes figés, filtres, tri, pastilles de statut,
// accès direct à la fiche du marché. La colonne « Suivi Rafik » est la seule ajoutée ; elle est signalée comme telle.
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronRight, Columns3, Search, X } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { refUrl } from "../api";
import { BoutonExcel, BoutonImprimer, CaseSelection } from "../composants/Outils";
import { OngletsPilotage } from "../composants/Pilotage";
import { useApp } from "../contexte";
import { dateCourte } from "../format";
import { Etat, useDonnees } from "../ui";

interface Colonne { cle: string; lettres: string[]; titre: string; groupe: string | null; type: string }
interface Ligne {
  ligne: number; reference: string | null; lot: number | null; numero: number | string | null; continuation: boolean;
  valeurs: Record<string, any>;
  rafik: { statut: string; statut_libelle: string; alertes?: number; depasses?: number; a_verifier?: number; signe?: boolean;
    prochaine_echeance?: { date: string; regle: string; statut: string; jours: number } | null };
}

const DATE = /^(\d{1,2})\/(\d{1,2})\/(\d{4})/;
const enCle = (v: any, type: string): number | string | null => {
  if (v == null || v === "") return null;
  if (type === "date") { const m = DATE.exec(String(v)); return m ? Number(m[3]) * 10000 + Number(m[2]) * 100 + Number(m[1]) : null; }
  if (type === "montant" || type === "nombre") {
    const n = typeof v === "number" ? v : Number(String(v).replace(/\s/g, "").replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }
  return String(v);
};
const montantAfi = (v: any) => {
  const n = enCle(v, "montant");
  return typeof n === "number" ? `${n.toLocaleString("fr-FR", { minimumFractionDigits: 3, maximumFractionDigits: 3 })}` : String(v);
};

const STATUT_RAFIK: Record<string, string> = {
  infructueux: "bg-stamp-soft text-stamp", non_lance: "bg-paper text-ink-3 ring-1 ring-line",
  attribution: "bg-olive-soft text-olive", execution: "bg-olive-soft text-olive",
};

const FILTRES: { cle: string; fr: string; ar: string; test: (l: Ligne) => boolean }[] = [
  { cle: "tous", fr: "Toutes les lignes", ar: "كل الأسطر", test: () => true },
  { cle: "alertes", fr: "Avec échéance dépassée ou proche", ar: "بآجال منقضية أو قريبة", test: (l) => (l.rafik.alertes ?? 0) > 0 },
  { cle: "verifier", fr: "Points à vérifier", ar: "نقاط للتثبت", test: (l) => (l.rafik.a_verifier ?? 0) > 0 },
  { cle: "non_signe", fr: "Attribués, non signés", ar: "مسندة وغير ممضاة", test: (l) => l.rafik.statut === "attribution" && !l.rafik.signe },
  { cle: "infructueux", fr: "Infructueux", ar: "غير مثمر", test: (l) => l.rafik.statut === "infructueux" || /غير مثمر/.test(String(Object.values(l.valeurs).join(" "))) },
  { cle: "non_lance", fr: "Pas encore lancés", ar: "لم تنطلق بعد", test: (l) => l.rafik.statut === "non_lance" },
];

function Cellule({ c, v, auj, langue }: { c: Colonne; v: any; auj: string; langue: string }) {
  if (v == null || v === "") return <span className="text-line-2">—</span>;
  const s = String(v);
  if (/^#(NUM|VALUE|REF|DIV)/.test(s)) return <span className="text-ink-3" title="Erreur de formule dans le classeur d'origine">{s}</span>;
  if (/J120/i.test(c.titre) && DATE.test(s)) {
    // le classeur écrit « jours restants » au moment de son export : Rafik recalcule à la date de référence
    const m = DATE.exec(s)!;
    const d = new Date(Number(m[3]), Number(m[2]) - 1, Number(m[1]));
    const [a, mo, j] = auj.split("-").map(Number);
    const reste = Math.round((d.getTime() - new Date(a, mo - 1, j).getTime()) / 86400000);
    return <span className="tnum">{`${m[1].padStart(2, "0")}/${m[2].padStart(2, "0")}/${m[3]}`}
      <span className={`ms-1 block text-[11.5px] ${reste < 0 ? "text-stamp" : reste <= 15 ? "text-saffron" : "text-ink-3"}`}>
        {langue === "ar" ? (reste < 0 ? `انقضت منذ ${-reste} يوما` : `بعد ${reste} يوما`) : (reste < 0 ? `expirée depuis ${-reste} j` : `dans ${reste} j`)}
      </span></span>;
  }
  if (c.type === "montant") return <span className="block text-end font-medium tnum">{montantAfi(v)}</span>;
  if (c.type === "date") return <span className="whitespace-nowrap tnum">{s}</span>;
  if (/غير مثمر|Infr/i.test(s)) return <span dir="auto" className="inline-block rounded bg-stamp-soft px-1.5 py-px text-[12.5px] text-stamp">{s}</span>;
  if (/^(Approuvé|Oui)$/i.test(s)) return <span className="inline-block rounded bg-olive-soft px-1.5 py-px text-[12.5px] text-olive">{s}</span>;
  if (/^Non$/i.test(s)) return <span className="inline-block rounded bg-saffron-soft px-1.5 py-px text-[12.5px] text-saffron">{s}</span>;
  if (/صاحب الصفقة/.test(s)) return <span dir="rtl" className="ar text-[13px] text-olive">{s}</span>;
  if (/لم يرد/.test(s)) return <span dir="rtl" className="ar text-[13px] text-ink-3">{s}</span>;
  if (typeof v === "number") return <span className="tnum">{v}</span>;
  return <span dir="auto" className={/[؀-ۿ]/.test(s) ? "ar" : ""}>{s}</span>;
}

export function TableauAFI() {
  const { langue } = useApp();
  const ar = langue === "ar";
  const nav = useNavigate();
  const { donnees: t, erreur } = useDonnees<{ colonnes: Colonne[]; lignes: Ligne[]; titre: string; feuille: string;
    aujourd_hui: string; filtres: Record<string, string[]>; version: any }>("/api/tableau-afi");
  const [q, setQ] = useState("");
  const [filtre, setFiltre] = useState("tous");
  const [nature, setNature] = useState<string>("");
  const [tri, setTri] = useState<{ cle: string; sens: 1 | -1 } | null>(null);
  const [cachees, setCachees] = useState<Set<string>>(new Set());
  const [menuCols, setMenuCols] = useState(false);
  const [sel, setSel] = useState<Set<string>>(new Set());

  const colNature = t?.colonnes.find((c) => /nature/i.test(c.titre));
  const groupesCols = useMemo(() => [...new Set((t?.colonnes ?? []).map((c) => c.groupe ?? "—"))], [t]);

  // consultations = groupes de lignes (une consultation et ses lots), dans l'ordre du classeur
  const groupes = useMemo(() => {
    if (!t) return [];
    const gs: { cle: string; lignes: Ligne[] }[] = [];
    for (const l of t.lignes) {
      const cle = l.reference ?? `ligne-${l.ligne}`;
      const dernier = gs.at(-1);
      if (dernier && dernier.cle === cle) dernier.lignes.push(l); else gs.push({ cle, lignes: [l] });
    }
    return gs;
  }, [t]);

  const visibles = useMemo(() => {
    if (!t) return [];
    const f = FILTRES.find((x) => x.cle === filtre)!;
    const mot = q.trim().toLowerCase();
    let gs = groupes.filter((g) => g.lignes.some((l) =>
      f.test(l) && (!nature || !colNature || String(g.lignes[0].valeurs[colNature.cle] ?? "") === nature)
      && (!mot || [l.reference, ...Object.values(l.valeurs)].some((v) => String(v ?? "").toLowerCase().includes(mot)))));
    if (tri) {
      const col = t.colonnes.find((c) => c.cle === tri.cle);
      const val = (g: typeof gs[number]) => tri.cle === "_rafik" ? (g.lignes[0].rafik.alertes ?? -1) * 100 + (g.lignes[0].rafik.a_verifier ?? 0)
        : enCle(g.lignes.find((l) => l.valeurs[tri.cle] != null)?.valeurs[tri.cle], col?.type ?? "texte");
      gs = [...gs].sort((a, b) => {
        const x = val(a), y = val(b);
        if (x == null && y == null) return 0;
        if (x == null) return 1;
        if (y == null) return -1;
        return (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "ar")) * tri.sens;
      });
    }
    return gs;
  }, [t, groupes, filtre, q, nature, tri, colNature]);

  if (!t) return <><OngletsPilotage /><Etat erreur={erreur} /></>;
  const cols = t.colonnes.filter((c) => !cachees.has(c.groupe ?? "—"));
  const figees = new Set(["N°", "Référence AO/CS"]);
  const colsFigees = cols.filter((c) => figees.has(c.titre));
  const colsLibres = cols.filter((c) => !figees.has(c.titre));
  // ligne des groupes : cellules fusionnées comme dans le classeur
  const bandes: { groupe: string | null; n: number }[] = [];
  for (const c of colsLibres) {
    const g = c.groupe;
    if (bandes.length && bandes.at(-1)!.groupe === g && g) bandes.at(-1)!.n++; else bandes.push({ groupe: g, n: 1 });
  }
  const nLignes = visibles.reduce((a, g) => a + g.lignes.length, 0);
  // export : la vue affichée (filtres, tri, groupes de colonnes visibles) ou seulement les consultations cochées
  const exportees = () => (sel.size ? visibles.filter((g) => sel.has(g.cle)) : visibles).flatMap((g) => g.lignes.map((l, li) => [
    ...colsFigees.map((c) => l.valeurs[c.cle] ?? ""),
    li === 0 ? `${l.rafik.statut_libelle}${l.rafik.depasses ? ` · ${l.rafik.depasses} dépassée(s)` : ""}${l.rafik.a_verifier ? ` · ${l.rafik.a_verifier} à vérifier` : ""}` : "",
    ...colsLibres.map((c) => l.valeurs[c.cle] ?? "")]));
  const titresExport = [...colsFigees.map((c) => c.titre), "Suivi Rafik (recalculé)", ...colsLibres.map((c) => c.groupe ? `${c.groupe} — ${c.titre}` : c.titre)];
  const trier = (cle: string) => setTri((x) => x?.cle === cle ? (x.sens === 1 ? { cle, sens: -1 } : null) : { cle, sens: 1 });
  const IconeTri = ({ cle }: { cle: string }) => tri?.cle === cle ? (tri.sens === 1 ? <ArrowUp size={12} /> : <ArrowDown size={12} />)
    : <ArrowUpDown size={12} className="opacity-30 group-hover:opacity-80" />;

  // colonnes figées à gauche (à droite en arabe) : N°, Référence, Suivi Rafik ; chacune à sa propre position
  const LARG: Record<string, number> = { "N°": 46, "Référence AO/CS": 136 };
  const pos: Record<string, number> = {};
  let cumul = 0;
  for (const c of colsFigees) { pos[c.cle] = cumul; cumul += LARG[c.titre] ?? 100; }
  const posRafik = cumul;
  const styleFige = (c: Colonne) => ({ insetInlineStart: pos[c.cle], minWidth: LARG[c.titre], width: LARG[c.titre] });
  // largeur selon le contenu : les textes longs (progression, titulaire, observations) ne doivent pas étirer les lignes
  const largeur = (c: Colonne) => /Objet/.test(c.titre) ? 320 : /Progression/.test(c.titre) ? 250 : /Société|Bureau/.test(c.titre) ? 180
    : /Observation/.test(c.titre) ? 150 : /Numéro/.test(c.titre) ? 120 : c.type === "montant" ? 130 : c.type === "date" ? 108 : 96;
  const enTete = (c: Colonne, extra = "") => (
    <th key={c.cle} scope="col" className={`border-b border-e border-white/15 bg-afi px-2 py-1.5 align-bottom text-[12px] font-semibold leading-tight text-white ${extra}`}
      style={extra.includes("fige") ? styleFige(c) : { minWidth: largeur(c) }}>
      <button type="button" onClick={() => trier(c.cle)} className="group flex w-full items-end justify-between gap-1 text-start"
        title={`Trier par « ${c.titre} » — colonne ${c.lettres.join(":")} du classeur`}>
        <span>{c.titre}</span><IconeTri cle={c.cle} />
      </button>
    </th>
  );

  return (
    <div>
      <OngletsPilotage />
      <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-[22px] font-bold leading-tight text-ink">{ar ? "جدول متابعة إعداد وإعلان وإبرام طلبات العروض" : "Tableau de suivi des appels d'offres"}</h1>
          {t.titre && <p dir="rtl" lang="ar" className="ar mt-1 text-[14px] text-ink-2">{t.titre}</p>}
          <p className="mt-1 text-[12.5px] text-ink-3">
            {ar ? "نفس الأعمدة والترتيب كالملف الأصلي" : "Mêmes colonnes et même ordre que le classeur d'origine"} (« {t.feuille} »)
            {t.version && <> · v{t.version.version} {ar ? "بتاريخ" : "du"} {dateCourte(t.version.cree_le)}</>}
            {" · "}{ar ? "اضغط على سطر لفتح الملف" : "cliquer une ligne ouvre la fiche du marché"}
          </p>
        </div>
      </div>

      {/* barre de filtres : une ligne, au-dessus du tableau */}
      <div className="carte mb-3 flex flex-wrap items-center gap-2 p-2.5">
        <label className="flex min-w-56 flex-1 items-center gap-2 rounded-md border border-line-2 bg-panel px-2.5 py-1.5 focus-within:border-steel">
          <Search size={15} className="text-ink-3" />
          <input value={q} onChange={(e) => setQ(e.target.value)} dir="auto" aria-label="Rechercher"
            placeholder={ar ? "مرجع، موضوع، صاحب الصفقة…" : "Référence, objet, titulaire, n° CA…"} className="w-full bg-transparent text-[14px] outline-none" />
          {q && <button type="button" onClick={() => setQ("")} aria-label="Effacer"><X size={14} className="text-ink-3" /></button>}
        </label>
        <select value={filtre} onChange={(e) => setFiltre(e.target.value)} aria-label="Filtre de suivi"
          className="rounded-md border border-line-2 bg-panel px-2 py-1.5 text-[13.5px]">
          {FILTRES.map((f) => <option key={f.cle} value={f.cle}>{ar ? f.ar : f.fr}</option>)}
        </select>
        {colNature && (
          <select value={nature} onChange={(e) => setNature(e.target.value)} aria-label={colNature.titre}
            className="rounded-md border border-line-2 bg-panel px-2 py-1.5 text-[13.5px]">
            <option value="">{colNature.titre} : {ar ? "الكل" : "toutes"}</option>
            {(t.filtres[colNature.cle] ?? []).map((v) => <option key={v} value={v}>{v}</option>)}
          </select>
        )}
        <div className="relative">
          <button type="button" onClick={() => setMenuCols(!menuCols)} aria-expanded={menuCols}
            className="inline-flex items-center gap-1.5 rounded-md border border-line-2 px-2.5 py-1.5 text-[13.5px] hover:border-ink">
            <Columns3 size={15} /> {ar ? "مجموعات الأعمدة" : "Groupes de colonnes"}{cachees.size ? ` (${groupesCols.length - cachees.size}/${groupesCols.length})` : ""}
          </button>
          {menuCols && (
            <div className="absolute end-0 z-20 mt-1 w-72 rounded-md border border-line bg-panel p-2 shadow-lg">
              {groupesCols.map((g) => (
                <label key={g} className="flex items-center gap-2 rounded px-1.5 py-1 text-[13.5px] hover:bg-paper">
                  <input type="checkbox" checked={!cachees.has(g)} onChange={() => setCachees((s) => {
                    const n = new Set(s); if (n.has(g)) n.delete(g); else n.add(g); return n; })} />
                  {g === "—" ? (ar ? "بدون مجموعة" : "Sans groupe") : g}
                </label>
              ))}
            </div>
          )}
        </div>
        <span className="flex items-center gap-2">
          {sel.size > 0 && <button type="button" onClick={() => setSel(new Set())} className="text-[12.5px] text-steel hover:underline">{ar ? "إلغاء التحديد" : "Désélectionner"} ({sel.size})</button>}
          <BoutonExcel titre="Tableau de suivi AFI" colonnes={titresExport} lignes={exportees} selection={sel.size || undefined}
            filtre={`${FILTRES.find((x) => x.cle === filtre)?.fr}${nature ? `, Nature d'AO : ${nature}` : ""}${q ? `, recherche « ${q} »` : ""}${tri ? `, tri par colonne ${tri.cle} ${tri.sens === 1 ? "croissant" : "décroissant"}` : ""}${cachees.size ? `, groupes masqués : ${[...cachees].join(", ")}` : ""}`} />
          <BoutonImprimer titre="Tableau de suivi AFI" />
        </span>
        <span className="ms-auto text-[12.5px] text-ink-3 tnum">
          {visibles.length} {ar ? "استشارة" : "consultation(s)"} · {nLignes} {ar ? "سطر" : "ligne(s)"}
          {(filtre !== "tous" || q || nature || tri) && (
            <button type="button" onClick={() => { setFiltre("tous"); setQ(""); setNature(""); setTri(null); }}
              className="ms-2 text-steel hover:underline">{ar ? "إعادة الضبط" : "Réinitialiser"}</button>
          )}
        </span>
      </div>

      <div className="carte max-h-[calc(100dvh-260px)] overflow-auto">
        <table className="tableau-afi w-full border-separate border-spacing-0 text-[13.5px]">
          <thead>
            <tr className="groupes">
              <th colSpan={colsFigees.length + 1} style={{ insetInlineStart: 0 }} className="fige h-[30px] border-b border-e border-line bg-[#e6e8f0] px-2 text-start text-[12px] font-bold text-afi">
                {colsFigees[0]?.groupe ?? ""}
              </th>
              {bandes.map((b, i) => (
                <th key={i} colSpan={b.n} className="h-[30px] border-b border-e border-line bg-[#e6e8f0] px-2 text-center text-[12px] font-bold text-afi">{b.groupe ?? ""}</th>
              ))}
            </tr>
            <tr className="titres">
              {colsFigees.map((c) => enTete(c, "fige"))}
              <th scope="col" className="fige border-b border-e border-white/15 bg-afi-2 px-2 py-1.5 align-bottom text-[12px] font-semibold text-white"
                style={{ insetInlineStart: posRafik, minWidth: 160, width: 160 }}>
                <button type="button" onClick={() => trier("_rafik")} className="group flex w-full items-end justify-between gap-1 text-start"
                  title="Colonne ajoutée par Rafik : statut recalculé à partir des dates, alertes et points à vérifier">
                  <span>Suivi Rafik <span className="block font-normal opacity-80">{ar ? "محتسب" : "recalculé"}</span></span><IconeTri cle="_rafik" />
                </button>
              </th>
              {colsLibres.map((c) => enTete(c))}
            </tr>
          </thead>
          <tbody>
            {visibles.map((g, gi) => g.lignes.map((l, li) => {
              const ouvrable = !!l.reference;
              const fond = gi % 2 ? "bg-[#f7f9fb]" : "bg-panel";
              return (
                <tr key={l.ligne} onClick={() => ouvrable && nav(`/marches/${refUrl(l.reference!)}`)}
                  className={`${fond} ${ouvrable ? "cursor-pointer" : ""} group/l hover:[&>td]:bg-steel-soft/60`}>
                  {colsFigees.map((c, i) => (
                    <td key={c.cle} style={styleFige(c)} className={`fige ${fond} border-b border-e border-line px-2 py-1.5 align-top ${li > 0 && i === 0 ? "text-transparent" : ""}`}>
                      {c.titre === "Référence AO/CS" && l.reference && li === 0
                        ? <Link to={`/marches/${refUrl(l.reference)}`} onClick={(e) => e.stopPropagation()} className="font-semibold text-afi hover:underline tnum">
                            {String(l.valeurs[c.cle] ?? l.reference)}</Link>
                        : <span className={`tnum ${l.continuation ? "ps-3 text-[12.5px] text-ink-2" : ""}`} dir="auto">{l.valeurs[c.cle] ?? (i === 0 ? "" : "—")}</span>}
                    </td>
                  ))}
                  <td style={{ insetInlineStart: posRafik, minWidth: 160, width: 160 }} className={`fige ${fond} border-b border-e border-line px-2 py-1.5 align-top shadow-[inset_-1px_0_0_var(--color-line-2)]`}>
                    {li === 0 && (
                      <div className="space-y-1">
                        <span className="float-end"><CaseSelection coche={sel.has(g.cle)} libelle={`Sélectionner ${l.reference ?? l.ligne}`}
                          onChange={(b) => setSel((x) => { const n = new Set(x); if (b) n.add(g.cle); else n.delete(g.cle); return n; })} /></span>
                        <span className={`inline-block rounded px-1.5 py-px text-[12px] font-medium ${STATUT_RAFIK[l.rafik.statut] ?? "bg-steel-soft text-steel"}`}>
                          {l.rafik.statut_libelle}{l.rafik.signe ? (ar ? " · ممضى" : " · signé") : ""}
                        </span>
                        <div className="flex flex-wrap gap-1 text-[11.5px]">
                          {!!l.rafik.depasses && <span className="rounded-full bg-stamp-soft px-1.5 text-stamp tnum">{l.rafik.depasses} {ar ? "منقضية" : "dépassée(s)"}</span>}
                          {!!l.rafik.a_verifier && <span className="rounded-full bg-saffron-soft px-1.5 text-saffron tnum">{l.rafik.a_verifier} {ar ? "للتثبت" : "à vérifier"}</span>}
                        </div>
                        {l.rafik.prochaine_echeance && (
                          <p className="text-[11.5px] leading-tight text-ink-3" title={l.rafik.prochaine_echeance.regle}>
                            {ar ? "الأجل القادم" : "Prochaine"} : <span className="tnum">{dateCourte(l.rafik.prochaine_echeance.date)}</span>
                          </p>
                        )}
                        {ouvrable && <ChevronRight size={14} className="text-ink-3 opacity-0 group-hover/l:opacity-100 rtl:-scale-x-100" />}
                      </div>
                    )}
                  </td>
                  {colsLibres.map((c) => (
                    <td key={c.cle} className={`border-b border-e border-line px-2 py-1.5 align-top ${/Objet/.test(c.titre) ? "max-w-[340px]" : ""}`}>
                      <div className={/Objet/.test(c.titre) ? "line-clamp-3" : ""} title={/Objet/.test(c.titre) ? String(l.valeurs[c.cle] ?? "") : undefined}>
                        <Cellule c={c} v={l.valeurs[c.cle]} auj={t.aujourd_hui} langue={langue} />
                      </div>
                    </td>
                  ))}
                </tr>
              );
            }))}
          </tbody>
        </table>
        {visibles.length === 0 && <p className="p-6 text-ink-3">{ar ? "لا توجد أسطر مطابقة." : "Aucune ligne ne correspond. Réinitialisez les filtres."}</p>}
      </div>
      <p className="mt-2 text-[12.5px] text-ink-3">
        {ar ? "الجدول للعرض : تعديل المعطيات يتم في فضاء إدارة المعطيات." :
          "Vue en lecture : les données se modifient dans l'espace Admin des données (import, remplacement, correction d'une ligne) ; toute la plateforme se met alors à jour."}
        {" "}Montants en DT. « J120 » : date du classeur, délai restant recalculé au {dateCourte(t.aujourd_hui)}.
      </p>
    </div>
  );
}
