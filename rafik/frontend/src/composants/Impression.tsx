// Impression : un aperçu avant d'imprimer (titre, orientation, en-tête AFI, graphiques, économie d'encre, note),
// puis l'impression du navigateur (papier ou PDF). L'en-tête imprimé rappelle la provenance : date, auteur, versions
// des données. Le pied de page (numéros de page) est défini dans styles.css.
import { FileDown, Printer, RectangleHorizontal, RectangleVertical, X } from "lucide-react";
import { useEffect, useState, useSyncExternalStore } from "react";
import { useLocation } from "react-router-dom";
import { useApp } from "../contexte";
import { dateCourte } from "../format";
import { RafikAvatar } from "./RafikAvatar";
import { ROLES_LIB } from "./Cadre";

interface Options { titre: string; note: string; paysage: boolean; entete: boolean; graphiques: boolean; eco: boolean }
let etat: { ouvert: boolean; options: Options } = {
  ouvert: false, options: { titre: "", note: "", paysage: false, entete: true, graphiques: true, eco: false },
};
const abonnes = new Set<() => void>();
const publier = (e: typeof etat) => { etat = e; abonnes.forEach((f) => f()); };
const useImpression = () => useSyncExternalStore((f) => { abonnes.add(f); return () => { abonnes.delete(f); }; }, () => etat);

/** Ouvre l'aperçu d'impression (appelé par le bouton « Imprimer » de chaque page). */
export function ouvrirImpression(titre?: string) {
  const large = ["/tableau-afi", "/plan"].includes(window.location.pathname);
  publier({ ouvert: true, options: { ...etat.options, titre: titre || document.title, note: "", paysage: large } });
}

function appliquer(o: Options) {
  const html = document.documentElement;
  html.classList.toggle("imp-sans-entete", !o.entete);
  html.classList.toggle("imp-sans-graphiques", !o.graphiques);
  html.classList.toggle("imp-eco", o.eco);
  let st = document.getElementById("rafik-page") as HTMLStyleElement | null;
  if (!st) { st = document.createElement("style"); st.id = "rafik-page"; document.head.appendChild(st); }
  st.textContent = `@page { size: A4 ${o.paysage ? "landscape" : "portrait"}; }`;
}
function nettoyer() {
  document.documentElement.classList.remove("imp-sans-entete", "imp-sans-graphiques", "imp-eco");
  document.getElementById("rafik-page")?.remove();
}

/** En-tête imprimé (invisible à l'écran) : identité AFI, titre, auteur, date, versions des données, note. */
export function EnTeteImpression() {
  const { session, role, jeux, langue } = useApp();
  const { options } = useImpression();
  const ar = langue === "ar";
  const maintenant = new Date();
  return (
    <div className="entete-impression mb-6 break-inside-avoid">
      <div className="bandeau-afi mb-3 h-1.5 rounded-full" />
      <div className="flex items-start justify-between gap-6 border-b-2 border-ink pb-3">
        <div>
          <p className="text-[10pt] font-semibold uppercase tracking-wider text-afi">Agence Foncière Industrielle · {ar ? "الصفقات العمومية" : "Marchés publics"}</p>
          <h1 className="mt-1 text-[20pt] font-bold leading-tight text-ink">{options.titre || document.title}</h1>
          <p className="mt-1 text-[9pt] text-ink-2">
            {ar ? "طُبع في" : "Édité le"} {maintenant.toLocaleDateString(ar ? "ar-TN" : "fr-FR", { day: "2-digit", month: "long", year: "numeric" })} {ar ? "على الساعة" : "à"} {maintenant.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}
            {session && <> · {session.utilisateur.nom} ({ROLES_LIB[role][ar ? "ar" : "fr"]})</>}
          </p>
          <p className="text-[8.5pt] text-ink-3">
            {ar ? "المعطيات" : "Données"} : {jeux?.suivi ? `${ar ? "جدول المتابعة" : "tableau de suivi"} v${jeux.suivi.version} (${dateCourte(jeux.suivi.mis_a_jour_le)})` : "—"}
            {jeux?.plan ? ` · ${ar ? "المخطط التقديري" : "plan prévisionnel"} v${jeux.plan.version} (${dateCourte(jeux.plan.mis_a_jour_le)})` : ""}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-2 text-end">
          <div><p className="text-[12pt] font-bold text-ink">Rafik</p><p className="text-[8pt] text-ink-3">{ar ? "مساعد الصفقات" : "Assistant des marchés"}</p></div>
          <RafikAvatar taille={44} />
        </div>
      </div>
      {options.note && (
        <div className="mt-3 rounded-md border border-line-2 bg-paper px-3 py-2 text-[9.5pt] text-ink">
          <b>{ar ? "ملاحظة :" : "Note :"}</b> {options.note}
        </div>
      )}
    </div>
  );
}

/** Aperçu avant impression : options à gauche, feuille miniature à droite (orientation et contenu visibles). */
export function DialogueImpression() {
  const { langue } = useApp();
  const ar = langue === "ar";
  const { ouvert, options } = useImpression();
  const [o, setO] = useState(options);
  const lieu = useLocation();
  useEffect(() => { if (ouvert) setO(options); }, [ouvert]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const fin = () => nettoyer();
    window.addEventListener("afterprint", fin);
    return () => window.removeEventListener("afterprint", fin);
  }, []);
  useEffect(() => { publier({ ...etat, ouvert: false }); }, [lieu.pathname]);
  if (!ouvert) return null;
  const fermer = () => publier({ ...etat, ouvert: false });
  const imprimer = () => {
    publier({ ouvert: false, options: o });
    appliquer(o);
    const ancien = document.title;
    document.title = o.titre || ancien;
    // laisse React retirer la fenêtre et rendre l'en-tête avant d'ouvrir l'impression
    window.setTimeout(() => { window.print(); document.title = ancien; }, 120);
  };
  const Case = ({ k, lib, aide }: { k: "entete" | "graphiques" | "eco"; lib: string; aide: string }) => (
    <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-line px-3 py-2.5 hover:border-line-2">
      <input type="checkbox" checked={o[k]} onChange={(e) => setO({ ...o, [k]: e.target.checked })} className="mt-0.5 h-4 w-4 accent-afi-2" />
      <span><span className="block text-[14px] font-medium text-ink">{lib}</span><span className="block text-[12px] text-ink-3">{aide}</span></span>
    </label>
  );
  return (
    <div className="no-print fixed inset-0 z-[70] flex items-center justify-center bg-ink/45 p-4 backdrop-blur-[2px]" onClick={fermer}>
      <div onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-label={ar ? "طباعة" : "Imprimer"}
        className="apparaitre grid max-h-[92vh] w-full max-w-3xl overflow-hidden rounded-2xl bg-panel shadow-[var(--shadow-flotte)] md:grid-cols-[1fr_280px]">
        <div className="space-y-4 overflow-y-auto p-6">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-[18px] font-bold text-ink"><Printer size={20} className="text-afi-2" /> {ar ? "طباعة / PDF" : "Imprimer ou enregistrer en PDF"}</h2>
            <button type="button" onClick={fermer} aria-label={ar ? "إغلاق" : "Fermer"} className="rounded-lg p-1.5 text-ink-3 hover:bg-paper"><X size={18} /></button>
          </div>
          <label className="block text-[13px] font-medium text-ink-2">{ar ? "عنوان الوثيقة" : "Titre du document"}
            <input value={o.titre} onChange={(e) => setO({ ...o, titre: e.target.value })} dir="auto"
              className="mt-1 w-full rounded-xl border border-line-2 px-3 py-2 text-[14.5px] outline-none focus:border-afi-2" /></label>
          <fieldset>
            <legend className="text-[13px] font-medium text-ink-2">{ar ? "الاتجاه" : "Orientation"}</legend>
            <div className="mt-1 grid grid-cols-2 gap-2">
              {([[false, RectangleVertical, ar ? "عمودي" : "Portrait"], [true, RectangleHorizontal, ar ? "أفقي" : "Paysage"]] as const).map(([v, I, lib]) => (
                <button key={lib} type="button" onClick={() => setO({ ...o, paysage: v })} aria-pressed={o.paysage === v}
                  className={`flex items-center justify-center gap-2 rounded-xl border px-3 py-2.5 text-[14px] ${o.paysage === v ? "border-afi-2 bg-steel-soft font-semibold text-afi" : "border-line-2 text-ink-2 hover:border-ink"}`}>
                  <I size={18} /> {lib}
                </button>
              ))}
            </div>
            {["/tableau-afi", "/plan"].includes(lieu.pathname) && <p className="mt-1 text-[12px] text-ink-3">{ar ? "ينصح بالأفقي للجداول العريضة." : "Paysage conseillé pour les tableaux larges."}</p>}
          </fieldset>
          <div className="space-y-2">
            <Case k="entete" lib={ar ? "ترويسة الوكالة" : "En-tête AFI"} aide={ar ? "العنوان، التاريخ، المحرر ونسخ المعطيات" : "Titre, date, auteur et versions des données (traçabilité)"} />
            <Case k="graphiques" lib={ar ? "الرسوم البيانية" : "Graphiques"} aide={ar ? "إلغاؤها لطباعة الجداول فقط" : "Décochez pour n'imprimer que les chiffres et les tableaux"} />
            <Case k="eco" lib={ar ? "اقتصاد الحبر" : "Économie d'encre"} aide={ar ? "أبيض وأسود" : "Impression en niveaux de gris"} />
          </div>
          <label className="block text-[13px] font-medium text-ink-2">{ar ? "ملاحظة (اختياري)" : "Note à faire figurer (facultatif)"}
            <textarea value={o.note} onChange={(e) => setO({ ...o, note: e.target.value })} rows={2} dir="auto"
              placeholder={ar ? "مثال : للعرض على لجنة القيادة" : "ex. Pour la réunion de pilotage du lundi"}
              className="mt-1 w-full resize-none rounded-xl border border-line-2 px-3 py-2 text-[14px] outline-none focus:border-afi-2" /></label>
        </div>
        <div className="flex flex-col border-t border-line bg-paper/70 p-6 md:border-s md:border-t-0">
          <p className="text-[11.5px] font-semibold uppercase tracking-wide text-ink-3">{ar ? "معاينة" : "Aperçu"}</p>
          <div className="flex flex-1 items-center justify-center py-5">
            <div className={`relative overflow-hidden rounded-[3px] bg-white shadow-[0_10px_30px_-12px_rgb(15_42_68/.5)] ring-1 ring-line transition-all duration-300 ${o.paysage ? "h-[150px] w-[212px]" : "h-[226px] w-[160px]"} ${o.eco ? "grayscale" : ""}`}>
              <div className="p-3">
                {o.entete && <>
                  <div className="bandeau-afi h-1 rounded-full" />
                  <div className="mt-1.5 h-1.5 w-1/3 rounded bg-afi/40" />
                  <p className="mt-1 truncate text-[8px] font-bold leading-tight text-ink">{o.titre || "—"}</p>
                  <div className="mt-1 h-1 w-2/3 rounded bg-line-2" />
                  <div className="mt-1.5 border-b border-ink" />
                  {o.note && <div className="mt-1.5 h-2.5 rounded-sm border border-line-2 bg-paper" />}
                </>}
                {o.graphiques && <div className="mt-2 flex h-9 items-end gap-1 rounded-sm bg-paper p-1">
                  {[60, 85, 40, 70, 95, 55].map((h, i) => <span key={i} className="flex-1 rounded-t-[1px] bg-afi-2/70" style={{ height: `${h}%` }} />)}
                </div>}
                <div className="mt-2 space-y-1">{Array.from({ length: o.paysage ? 5 : 9 }, (_, i) => <div key={i} className="h-1 rounded bg-line" style={{ width: `${70 + ((i * 17) % 30)}%` }} />)}</div>
              </div>
              <div className="absolute inset-x-2 bottom-1.5 flex justify-between text-[5.5px] text-ink-3"><span>Rafik · AFI</span><span>Page 1 / n</span></div>
            </div>
          </div>
          <button type="button" onClick={imprimer}
            className="flex items-center justify-center gap-2 rounded-xl bg-[linear-gradient(135deg,var(--color-afi),var(--color-afi-2))] py-3 text-[15px] font-semibold text-white shadow-[0_8px_20px_-10px_rgb(23_89_139/.9)] hover:brightness-110">
            <Printer size={18} /> {ar ? "طباعة" : "Imprimer"}
          </button>
          <p className="mt-2 flex items-start gap-1.5 text-[11.5px] leading-snug text-ink-3"><FileDown size={13} className="mt-px shrink-0" />
            {ar ? "لحفظ PDF، اختر « Enregistrer au format PDF » كطابعة." : "Pour un PDF, choisissez « Enregistrer au format PDF » comme imprimante."}</p>
        </div>
      </div>
    </div>
  );
}
