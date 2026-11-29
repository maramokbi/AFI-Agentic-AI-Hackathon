// Vue « Plan prévisionnel » : les feuilles du plan de l'AFI (appels d'offres, consultations) avec leurs colonnes
// d'origine, et pour chaque ligne la réalité constatée dans le tableau de suivi (rapprochement indicatif).
import { Search } from "lucide-react";
import { Fragment, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { refUrl } from "../api";
import { BoutonExcel, BoutonImprimer } from "../composants/Outils";
import { Indicateur, OngletsPilotage } from "../composants/Pilotage";
import { useApp } from "../contexte";
import { dateCourte } from "../format";
import { Etat, useDonnees } from "../ui";

const MOIS = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"];
const MOIS_AR = ["ج", "ف", "م", "أ", "م", "ج", "ج", "أ", "س", "أ", "ن", "د"];

/** Douze mois : période prévue (préparation → démarrage), mois prévu d'ouverture (cercle), ouverture réelle (point). */
function Frise({ l, annee, moisCourant, ar }: { l: any; annee: number; moisCourant: number; ar: boolean }) {
  const ms = l.calendrier.filter((c: any) => c.annee === annee).map((c: any) => c.mois);
  const debut = ms.length ? Math.min(...ms) : null, fin = ms.length ? Math.max(...ms) : null;
  const prevu = l.ouverture_prevue?.annee === annee ? l.ouverture_prevue.mois : null;
  const reel = l.realisation.ouverture_reelle ? new Date(l.realisation.ouverture_reelle) : null;
  const moisReel = reel && reel.getFullYear() === annee ? reel.getMonth() + 1 : null;
  return (
    <div className="flex items-center gap-[2px]" role="img"
      aria-label={`Prévu : ouverture ${prevu ?? "—"} ; réalisé : ${moisReel ?? "non constaté"}`}>
      {MOIS.map((m, i) => {
        const n = i + 1;
        const dans = debut != null && n >= debut && n <= fin!;
        return (
          <span key={i} title={`${ar ? MOIS_AR[i] : m} ${annee}`}
            className={`relative flex h-5 w-[15px] items-center justify-center rounded-[3px] text-[9px] ${dans ? "bg-steel-soft" : "bg-paper"} ${n === moisCourant ? "shadow-[inset_0_-2px_0_var(--color-ink-2)]" : ""}`}>
            {prevu === n && <span className="absolute h-2.5 w-2.5 rounded-full border-2 border-afi-2 bg-panel" />}
            {moisReel === n && <span className="absolute h-2 w-2 rounded-full bg-orange ring-2 ring-panel" />}
          </span>
        );
      })}
    </div>
  );
}

export function Plan() {
  const { langue } = useApp();
  const ar = langue === "ar";
  const { donnees: p, erreur } = useDonnees<any>("/api/plan");
  const [feuille, setFeuille] = useState("ao");
  const [q, setQ] = useState("");
  const [etat, setEtat] = useState("tous");
  const lignes = useMemo(() => (p?.lignes ?? []).filter((l: any) => l.feuille === feuille
    && (!q || l.objet.includes(q) || String(l.rapprochement?.reference ?? "").includes(q))
    && (etat === "tous" || (etat === "lances" && l.realisation.lance) || (etat === "sans" && !l.realisation.lance)
      || (etat === "retard" && l.realisation.ouverture_prevue_depassee))), [p, feuille, q, etat]);
  if (!p) return <><OngletsPilotage /><Etat erreur={erreur} /></>;
  if (!p.version) return <><OngletsPilotage /><p className="text-ink-2">{ar ? "لم يتم تحميل المخطط." : "Le plan prévisionnel n'est pas encore chargé : importez-le dans l'espace Admin des données."}</p></>;

  const sy = p.synthese;
  const f = p.feuilles.find((x: any) => x.code === feuille);
  const auj = new Date(p.aujourd_hui);
  const annee = auj.getFullYear();
  const colonnes = (f?.colonnes ?? []).filter((c: any) => !(c.groupe ?? "").includes("التاريخ"));
  const colsDates = (f?.colonnes ?? []).filter((c: any) => (c.groupe ?? "").includes("التاريخ"));

  return (
    <div>
      <OngletsPilotage />
      <h1 className="text-[22px] font-bold text-ink">{ar ? "المخطط التقديري السنوي لإبرام الصفقات العمومية" : "Plan prévisionnel annuel des marchés"}</h1>
      <p className="mt-1 text-[12.5px] text-ink-3">
        v{p.version.version} {ar ? "بتاريخ" : "du"} {dateCourte(p.version.cree_le)} · {p.version.nom_fichier}
      </p>

      <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Indicateur libelle={ar ? "أسطر المخطط" : "Lignes du plan"} valeur={sy.lignes}
          precision={`${sy.appels_offres} ${ar ? "طلب عروض" : "appels d'offres"} · ${sy.consultations} ${ar ? "استشارة" : "consultations"}`} />
        <Indicateur libelle={ar ? "الكلفة التقديرية" : "Coût estimé total"}
          valeur={`${(sy.cout_total_kdt / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} M DT`}
          precision={ar ? "بالألف دينار في الملف" : "en milliers de dinars dans le plan"} />
        <Indicateur libelle={ar ? "طلبات عروض منطلقة" : "Appels d'offres lancés"} valeur={`${sy.lances}/${sy.appels_offres}`} ton="bon"
          precision={ar ? "مقاربة آلية مع جدول المتابعة" : "rapprochés du tableau de suivi (à vérifier)"} />
        <Indicateur libelle={ar ? "موعد فتح متجاوز" : "Ouverture prévue passée"} valeur={sy.ouverture_prevue_depassee_sans_lancement}
          ton={sy.ouverture_prevue_depassee_sans_lancement ? "attention" : "bon"}
          precision={ar ? "دون مقابل في جدول المتابعة" : "sans correspondance dans le suivi"} lien={() => { setFeuille("ao"); setEtat("retard"); }} />
      </div>

      <div className="carte mt-4 flex flex-wrap items-center gap-2 p-2.5">
        <div className="flex overflow-hidden rounded-md border border-line-2" role="group" aria-label="Feuille">
          {p.feuilles.map((x: any) => (
            <button key={x.code} type="button" onClick={() => setFeuille(x.code)} aria-pressed={feuille === x.code}
              className={`px-3 py-1.5 text-[13.5px] ${feuille === x.code ? "bg-afi text-white" : "text-ink-2 hover:bg-paper"}`}>
              <span className="ar">{x.nom}</span> <span className="opacity-75 tnum">({p.lignes.filter((l: any) => l.feuille === x.code).length})</span>
            </button>
          ))}
        </div>
        <label className="flex min-w-52 flex-1 items-center gap-2 rounded-md border border-line-2 px-2.5 py-1.5">
          <Search size={15} className="text-ink-3" />
          <input value={q} onChange={(e) => setQ(e.target.value)} dir="auto" placeholder={ar ? "كلمة من الموضوع أو مرجع" : "Mot de l'objet (arabe) ou référence"}
            aria-label="Rechercher" className="w-full bg-transparent text-[14px] outline-none" />
        </label>
        {feuille === "ao" && (
          <select value={etat} onChange={(e) => setEtat(e.target.value)} aria-label="Lancement" className="rounded-md border border-line-2 px-2 py-1.5 text-[13.5px]">
            <option value="tous">{ar ? "الكل" : "Toutes les lignes"}</option>
            <option value="lances">{ar ? "منطلقة" : "Lancées (rapprochées)"}</option>
            <option value="sans">{ar ? "دون مقابل" : "Sans correspondance"}</option>
            <option value="retard">{ar ? "موعد فتح متجاوز" : "Ouverture prévue passée, sans correspondance"}</option>
          </select>
        )}
        <BoutonExcel titre={`Plan prévisionnel ${f?.nom ?? ""}`}
          colonnes={[...colonnes.map((c: any) => c.titre), ...colsDates.map((c: any) => `التاريخ التقديري — ${c.titre}`), "Dans le tableau de suivi (Rafik)", "Ouverture réelle", "Écart (mois)"]}
          filtre={`feuille ${f?.nom ?? feuille}${q ? `, recherche « ${q} »` : ""}${etat !== "tous" ? `, ${etat}` : ""}`}
          lignes={() => lignes.map((l: any) => [
            ...colonnes.map((c: any) => c.titre.includes("الموضوع") ? l.objet : c.titre.includes("الكلفة") ? l.cout_kdt : c.titre.includes("رقم") ? l.numero
              : c.titre.includes("آجال") ? l.delai_j : c.titre.includes("طريقة") ? l.mode : c.titre.includes("الإجراءات") ? l.procedure : c.titre.includes("التمويل") ? l.financement : ""),
            ...l.calendrier.map((c: any) => c.brut ?? ""),
            l.rapprochement ? `${l.rapprochement.reference} — ${l.realisation.statut ?? ""}` : "aucune correspondance",
            l.realisation.ouverture_reelle ? dateCourte(l.realisation.ouverture_reelle) : "", l.realisation.ecart_mois ?? ""])} />
        <BoutonImprimer titre="Plan prévisionnel" />
        <span className="ms-auto flex items-center gap-3 text-[12px] text-ink-3">
          <span className="flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rounded-full border-2 border-afi-2" />{ar ? "فتح متوقع" : "ouverture prévue"}</span>
          <span className="flex items-center gap-1"><span className="inline-block h-2 w-2 rounded-full bg-orange" />{ar ? "فتح فعلي" : "ouverture réelle"}</span>
          <span className="flex items-center gap-1"><span className="inline-block h-2.5 w-3 rounded-sm bg-steel-soft" />{ar ? "الفترة المتوقعة" : "période prévue"}</span>
        </span>
      </div>

      <div className="carte mt-3 max-h-[calc(100dvh-300px)] overflow-auto">
        <table dir="rtl" className="tableau-afi w-full border-separate border-spacing-0 text-[13.5px]">
          <thead>
            <tr className="titres">
              {colonnes.map((c: any, ci: number) => [(
                <th key={c.cle} scope="col" className="border-b border-e border-white/15 bg-afi px-2 py-2 text-start align-bottom text-[12px] font-semibold text-white"
                  style={{ minWidth: c.titre.includes("الموضوع") ? 300 : 90, top: 0 }}><span className="ar">{c.titre}</span></th>
              ), ci === 1 && <Fragment key="rafik">
              <th scope="col" className="border-b border-e border-white/15 bg-afi px-2 py-2 text-start align-bottom text-[12px] font-semibold text-white" style={{ top: 0, minWidth: 220 }}>
                <span className="ar">التاريخ التقديري</span> <span className="block font-normal opacity-80">{annee} · {colsDates.length} {ar ? "مراحل" : "étapes"}</span>
              </th>
              <th scope="col" className="border-b border-white/15 bg-afi-2 px-2 py-2 text-start align-bottom text-[12px] font-semibold text-white" style={{ top: 0, minWidth: 170 }}>
                {ar ? "في جدول المتابعة" : "Dans le tableau de suivi"} <span className="block font-normal opacity-80">Rafik · {ar ? "للتثبت" : "à vérifier"}</span>
              </th>
              </Fragment>])}
            </tr>
          </thead>
          <tbody>
            {lignes.map((l: any, i: number) => (
              <tr key={l.ligne} className={i % 2 ? "bg-[#f7f9fb]" : "bg-panel"}>
                {colonnes.map((c: any, ci: number) => {
                  const brut = c.titre.includes("الموضوع") ? l.objet : c.titre.includes("الكلفة") ? l.cout_kdt
                    : c.titre.includes("رقم") ? l.numero : c.titre.includes("آجال") ? l.delai_j
                    : c.titre.includes("طريقة") ? l.mode : c.titre.includes("الإجراءات") ? l.procedure : c.titre.includes("التمويل") ? l.financement : null;
                  return [(
                    <td key={c.cle} className="border-b border-e border-line px-2 py-1.5 align-top">
                      {c.titre.includes("الكلفة") && typeof brut === "number"
                        ? <span className="block text-end font-medium tnum">{brut.toLocaleString("fr-FR")}</span>
                        : <span dir="auto" className={`${/[؀-ۿ]/.test(String(brut ?? "")) ? "ar" : "tnum"} ${c.titre.includes("الموضوع") ? "line-clamp-3" : ""}`}>{brut ?? "—"}</span>}
                    </td>
                  ), ci === 1 && <Fragment key="rafik">
                <td className="border-b border-e border-line px-2 py-1.5 align-top">
                  <Frise l={l} annee={annee} moisCourant={auj.getMonth() + 1} ar={ar} />
                  <p className="mt-1 text-[11.5px] text-ink-3">
                    {ar ? "فتح العروض" : "Ouverture"} : <span className="ar">{l.calendrier.find((c: any) => c.etape === "ouverture")?.brut ?? "—"}</span>
                  </p>
                </td>
                <td className="border-b border-line px-2 py-1.5 align-top">
                  {l.realisation.lance ? (
                    <div>
                      <Link to={`/marches/${refUrl(l.rapprochement.reference)}`} className="tampon text-afi tnum hover:bg-steel-soft">{l.rapprochement.reference}</Link>
                      <p className="mt-1 text-[12px] text-ink-2">{l.realisation.statut}</p>
                      {l.realisation.ouverture_reelle && (
                        <p className={`text-[11.5px] tnum ${l.realisation.ecart_mois > 0 ? "text-saffron" : "text-ink-3"}`}>
                          {ar ? "فتح" : "Ouvert le"} {dateCourte(l.realisation.ouverture_reelle)}
                          {l.realisation.ecart_mois != null && ` (${l.realisation.ecart_mois > 0 ? "+" : ""}${l.realisation.ecart_mois} ${ar ? "شهر" : "mois"})`}
                        </p>
                      )}
                    </div>
                  ) : l.feuille === "ao" ? (
                    <span className={`text-[12.5px] ${l.realisation.ouverture_prevue_depassee ? "text-saffron" : "text-ink-3"}`}>
                      {ar ? "لا مقابل" : "Aucune correspondance"}{l.realisation.ouverture_prevue_depassee ? (ar ? " · موعد الفتح تجاوز" : " · ouverture prévue passée") : ""}
                    </span>
                  ) : <span className="text-[12.5px] text-ink-3">{ar ? "استشارة خارج الصفقات" : "Consultation hors marché"}</span>}
                </td>
                  </Fragment>];
                })}
              </tr>
            ))}
          </tbody>
        </table>
        {lignes.length === 0 && <p className="p-6 text-ink-3">{ar ? "لا توجد أسطر مطابقة." : "Aucune ligne ne correspond."}</p>}
      </div>
      <p className="mt-2 text-[12.5px] text-ink-3">
        {ar ? "المقاربة بين المخطط وجدول المتابعة آلية (كلمات الموضوع) وتبقى للتثبت." :
          "Le lien entre le plan et le tableau de suivi est un rapprochement automatique sur les mots de l'objet (même type de commande, lieu, numéro) : à vérifier. Une ligne sans correspondance peut avoir été lancée sous un autre intitulé."}
      </p>
    </div>
  );
}
