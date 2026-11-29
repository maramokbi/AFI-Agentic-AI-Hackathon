// Recherche rapide (Ctrl+K) : aller à une page ou à un marché, ou poser directement la question à Rafik.
import { ArrowRight, BarChart3, CornerDownLeft, FolderOpen, Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { refUrl, type LigneMarche } from "../api";
import { useApp } from "../contexte";
import { useDonnees } from "../ui";
import { RafikAvatar } from "./RafikAvatar";

interface Entree { id: string; groupe: string; libelle: string; detail?: string; icone: ReactNode; action: () => void }

const PAGES: { to: string; fr: string; ar: string; mots: string }[] = [
  { to: "/", fr: "Accueil — l'essentiel du jour", ar: "الاستقبال", mots: "accueil tableau bord jour" },
  { to: "/analyses", fr: "Analyses et graphiques", ar: "التحاليل والرسوم", mots: "analyses graphiques indicateurs statistiques" },
  { to: "/tableau-afi", fr: "Tableau de suivi AFI", ar: "جدول متابعة الصفقات", mots: "tableau suivi excel classeur" },
  { to: "/plan", fr: "Plan prévisionnel", ar: "المخطط التقديري", mots: "plan previsionnel programme" },
  { to: "/marches", fr: "Marchés", ar: "الصفقات", mots: "marches dossiers consultations appels offres" },
  { to: "/echeances", fr: "Échéances", ar: "الآجال", mots: "echeances delais retard alertes" },
  { to: "/textes", fr: "Textes, calculs et pénalités", ar: "النصوص والحسابات وغرامات التأخير", mots: "textes decret articles calcul seuil commission penalites retard" },
  { to: "/regles", fr: "Règles et délais", ar: "القواعد والآجال", mots: "regles delais notes" },
  { to: "/aide", fr: "Aide", ar: "المساعدة", mots: "aide guide visite" },
];
const sansAccents = (s: string) => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").normalize("NFC");

export function Palette() {
  const { langue, poserQuestion } = useApp();
  const ar = langue === "ar";
  const nav = useNavigate();
  const [ouvert, setOuvert] = useState(false);
  const [q, setQ] = useState("");
  const [i, setI] = useState(0);
  const champ = useRef<HTMLInputElement>(null);
  const { donnees: marches } = useDonnees<LigneMarche[]>(ouvert ? "/api/marches" : null);

  useEffect(() => {
    const touche = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setOuvert((x) => !x); }
      else if (e.key === "Escape") setOuvert(false);
    };
    const ouvrir = () => setOuvert(true);
    window.addEventListener("keydown", touche);
    window.addEventListener("rafik:palette", ouvrir);
    return () => { window.removeEventListener("keydown", touche); window.removeEventListener("rafik:palette", ouvrir); };
  }, []);
  useEffect(() => { if (ouvert) { setQ(""); setI(0); setTimeout(() => champ.current?.focus(), 30); } }, [ouvert]);

  const entrees = useMemo<Entree[]>(() => {
    const n = sansAccents(q.trim());
    const fermer = (f: () => void) => () => { setOuvert(false); f(); };
    const pages = PAGES.filter((p) => !n || sansAccents(`${p.fr} ${p.ar} ${p.mots}`).includes(n)).map<Entree>((p) => ({
      id: p.to, groupe: ar ? "الصفحات" : "Pages", libelle: ar ? p.ar : p.fr, icone: <ArrowRight size={16} className="rtl:-scale-x-100" />,
      action: fermer(() => nav(p.to)),
    }));
    const ms = (marches ?? []).filter((m) => !n || sansAccents(`${m.reference} ${m.objet_fr ?? ""} ${m.objet_ar ?? ""}`).includes(n))
      .slice(0, n ? 8 : 5).map<Entree>((m) => ({
        id: m.reference, groupe: ar ? "الصفقات" : "Marchés", libelle: `${m.reference} — ${(ar ? m.objet_ar ?? m.objet_fr : m.objet_fr ?? m.objet_ar) ?? ""}`,
        detail: m.statut.libelle, icone: <FolderOpen size={16} />, action: fermer(() => nav(`/marches/${refUrl(m.reference)}`)),
      }));
    const actions: Entree[] = q.trim() ? [
      { id: "rafik", groupe: "Rafik", libelle: `${ar ? "اسأل رفيق :" : "Demander à Rafik :"} « ${q.trim()} »`, icone: <RafikAvatar taille={20} />,
        action: fermer(() => poserQuestion(q.trim())) },
      { id: "graphique", groupe: "Rafik", libelle: `${ar ? "رسم بياني :" : "Graphique :"} « ${q.trim()} »`, icone: <BarChart3 size={16} />,
        action: fermer(() => poserQuestion(/graph|رسم/i.test(q) ? q.trim() : `${ar ? "رسم بياني" : "Graphique"} ${q.trim()}`)) },
    ] : [];
    return [...actions, ...ms, ...pages];
  }, [q, marches, ar, nav, poserQuestion]);

  if (!ouvert) return null;
  const groupes = [...new Set(entrees.map((e) => e.groupe))];
  return (
    <div className="no-print fixed inset-0 z-[80] flex items-start justify-center bg-ink/40 p-4 pt-[12vh] backdrop-blur-[2px]" onClick={() => setOuvert(false)}>
      <div onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-label={ar ? "بحث سريع" : "Recherche rapide"}
        className="apparaitre w-full max-w-xl overflow-hidden rounded-2xl border border-line bg-panel shadow-[var(--shadow-flotte)]">
        <div className="flex items-center gap-3 border-b border-line px-4">
          <Search size={18} className="text-ink-3" />
          <input ref={champ} value={q} onChange={(e) => { setQ(e.target.value); setI(0); }} dir="auto"
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") { e.preventDefault(); setI((x) => Math.min(entrees.length - 1, x + 1)); }
              else if (e.key === "ArrowUp") { e.preventDefault(); setI((x) => Math.max(0, x - 1)); }
              else if (e.key === "Enter") { e.preventDefault(); entrees[i]?.action(); }
            }}
            placeholder={ar ? "صفقة، صفحة، أو سؤال لرفيق…" : "Un marché, une page, ou une question pour Rafik…"}
            className="h-14 flex-1 bg-transparent text-[16px] outline-none placeholder:text-ink-3" />
          <kbd className="rounded-md border border-line-2 px-1.5 py-0.5 text-[11px] text-ink-3">Échap</kbd>
        </div>
        <div className="defilement-fin max-h-[55vh] overflow-y-auto p-2">
          {entrees.length === 0 && <p className="px-3 py-6 text-center text-[14px] text-ink-3">{ar ? "لا نتائج" : "Aucun résultat"}</p>}
          {groupes.map((g) => (
            <div key={g} className="mb-1">
              <p className="px-3 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wide text-ink-3">{g}</p>
              {entrees.filter((e) => e.groupe === g).map((e) => {
                const k = entrees.indexOf(e);
                return (
                  <button key={e.id} type="button" onClick={e.action} onMouseMove={() => setI(k)}
                    className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-start text-[14px] ${k === i ? "bg-steel-soft text-ink" : "text-ink-2"}`}>
                    <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${k === i ? "bg-panel text-afi" : "bg-paper text-ink-3"}`}>{e.icone}</span>
                    <span className="min-w-0 flex-1"><span className="block truncate" dir="auto">{e.libelle}</span>
                      {e.detail && <span className="block truncate text-[12px] text-ink-3">{e.detail}</span>}</span>
                    {k === i && <CornerDownLeft size={15} className="text-ink-3" />}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
        <div className="flex items-center gap-4 border-t border-line bg-paper/60 px-4 py-2 text-[11.5px] text-ink-3">
          <span>↑ ↓ {ar ? "للتنقل" : "naviguer"}</span><span>↵ {ar ? "للفتح" : "ouvrir"}</span><span className="ms-auto">Ctrl + K</span>
        </div>
      </div>
    </div>
  );
}
