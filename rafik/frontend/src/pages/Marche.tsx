import { ArrowLeft, FilePlus2, FileText, FileType2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api, lienApi, telecharger, type Marche as M } from "../api";
import { BoutonImprimer } from "../composants/Outils";
import { EcheanceLigne } from "../composants/EcheanceLigne";
import { useApp } from "../contexte";
import { dateCourte, montant } from "../format";
import { Bouton, Categorie, Etat, Simule, Titre, useDonnees } from "../ui";

export function Marche() {
  const { ref = "" } = useParams();
  const { langue, setMarcheCourant, poserQuestion, role, t, notifier } = useApp();
  const { donnees: m, erreur, recharger } = useDonnees<M>(`/api/marches/${ref}`);
  const [params, setParams] = useSearchParams();
  // « ?etape=rapport_evaluation » (depuis une action du tableau de bord) : formulaire ouvert sur cette étape
  const etapeDemandee = params.get("etape");
  const [formulaire, setFormulaire] = useState(() => !!etapeDemandee && role === "agent_marches");
  useEffect(() => {
    setMarcheCourant(ref.replace("_", "/"));
    return () => setMarcheCourant(null);
  }, [ref, setMarcheCourant]);
  if (!m) return <Etat erreur={erreur} />;

  const points = m.anomalies.filter((a) => a.gravite === "a_verifier");
  const infos = m.anomalies.filter((a) => a.gravite !== "a_verifier");

  return (
    <div className="space-y-8">
      <div>
        <Link to="/marches" className="inline-flex items-center gap-1 text-[13px] text-steel hover:underline">
          <ArrowLeft size={14} className="rtl:-scale-x-100" /> {t("nav_marches")}
        </Link>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <h1 className="text-[26px] font-semibold tnum">{m.reference}</h1>
          {m.simule && <Simule />}
          <span className="rounded-sm bg-panel px-2 py-0.5 text-[13px] text-ink-2 ring-1 ring-line">{m.procedure_libelle}</span>
          <span className="rounded-sm bg-panel px-2 py-0.5 text-[13px] text-ink-2 ring-1 ring-line"
            title={m.nature_deduite ? t("nature_deduite") : undefined}>
            {m.nature_libelle}{m.nature_deduite ? " *" : ""}
          </span>
          <span className={`rounded-sm px-2 py-0.5 text-[13px] font-medium ${m.statut.infructueux ? "bg-stamp-soft text-stamp" : "bg-steel-soft text-steel"}`}>
            {m.statut.libelle}
          </span>
        </div>
        {m.objet_ar && <p dir="rtl" lang="ar" className="ar mt-3 max-w-4xl text-[18px] leading-relaxed text-ink">{m.objet_ar}</p>}
        {m.objet_fr && <p className="mt-1 max-w-4xl text-[15px] text-ink-2">{m.objet_fr}</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          <Bouton onClick={() => setFormulaire(true)} disabled={role !== "agent_marches"}
            title={role !== "agent_marches" ? "Réservé à l'agent des marchés" : undefined}>
            <FilePlus2 size={15} /> {t("enregistrer_evenement")}
          </Bouton>
          <a href={lienApi(`/api/documents/pv_ouverture/${ref}`)} target="_blank" rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-md border border-line-2 px-3 py-1.5 text-[14px] font-medium hover:border-ink">
            <FileText size={15} /> {t("projet_pv")}
          </a>
          <button type="button" onClick={() => telecharger(`/api/documents/pv_ouverture/${ref}/word`).then(() => notifier("Projet de PV téléchargé (Word, modifiable)")).catch((e) => notifier(e.message, "erreur"))}
            className="no-print inline-flex items-center gap-1.5 rounded-md border border-[#2b579a]/50 px-3 py-1.5 text-[14px] font-medium text-[#2b579a] hover:bg-[#2b579a]/10">
            <FileType2 size={15} /> PV Word
          </button>
          <BoutonImprimer titre={`Marché ${m.reference}`} />
          <Bouton ton="contour" onClick={() => poserQuestion(`Fais le point sur le marché ${m.reference} : où en est-il, quelles échéances et quels points vérifier ?`)}>
            {t("demander")}
          </Bouton>
        </div>
        {m.nature_deduite && <p className="mt-2 text-[12.5px] text-ink-3">* {t("nature_deduite")} : à confirmer par le service des marchés.</p>}
      </div>

      <div className="grid gap-10 lg:grid-cols-[1fr_1.1fr]">
        <section>
          <Titre>{t("evenements")}</Titre>
          <Chronologie m={m} />
        </section>

        <div className="space-y-8">
          {points.length > 0 && (
            <section>
              <Titre>{t("points_a_verifier")}</Titre>
              <ul className="space-y-3">
                {points.map((a, i) => (
                  <li key={i} className="border-s-4 border-saffron bg-saffron-soft/50 px-3 py-2">
                    <div className="flex flex-wrap items-center gap-2"><p className="font-medium">{a.titre}</p><Categorie code={a.categorie} /></div>
                    <p className="mt-0.5 text-[13.5px] text-ink-2">{a.message}</p>
                    <p className="mt-1 text-[12.5px] text-ink-3">{a.base}</p>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section>
            <Titre>{t("echeances")}</Titre>
            {m.echeances.length === 0 ? <p className="text-ink-3">Aucune échéance calculable avec les étapes enregistrées.</p>
              : <ul>{m.echeances.map((e, i) => <EcheanceLigne key={i} e={e} />)}</ul>}
          </section>
          <section>
            <Titre>{t("lots")}</Titre>
            <table className="w-full text-[14px]">
              <tbody>
                {m.lots.map((l) => (
                  <tr key={l.numero} className="border-b border-line last:border-0">
                    <td className="py-2 pe-3 text-ink-3 tnum">Lot {l.numero}</td>
                    <td className="py-2 pe-3" dir="auto">{l.infructueux ? <span className="text-stamp">Infructueux (غير مثمر)</span> : l.titulaire ?? <span className="text-ink-3">Non attribué</span>}</td>
                    <td className="py-2 text-end tnum">{montant(l.montant)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {m.montant_estime_ttc != null && <p className="mt-2 text-[13px] text-ink-2">Valeur estimée TTC : <span className="tnum">{montant(m.montant_estime_ttc)}</span></p>}
          </section>
          {infos.length > 0 && (
            <section>
              <Titre>{langue === "ar" ? "ملاحظات" : "Remarques"}</Titre>
              <ul className="space-y-2 text-[13.5px] text-ink-2">
                {infos.map((a, i) => <li key={i}><span className="font-medium text-ink">{a.titre}.</span> {a.message}</li>)}
              </ul>
            </section>
          )}
        </div>
      </div>
      {formulaire && <FormulaireEvenement m={m} typeInitial={etapeDemandee || undefined}
        fermer={() => { setFormulaire(false); if (etapeDemandee) setParams((p) => { p.delete("etape"); return p; }); }} apres={recharger} />}
    </div>
  );
}

const RANG_GENRE = { etape: 0, echeance: 1, auj: 2 } as const;

/** Chronologie : étapes datées (tampons) et échéances à venir, avec le repère « aujourd'hui ». */
function Chronologie({ m }: { m: M }) {
  const { langue } = useApp();
  type Item = { date: string; genre: "etape" | "echeance" | "auj"; titre: string; detail?: string | null; source?: string };
  const items: Item[] = [
    ...m.evenements.map((e) => ({ date: e.date, genre: "etape" as const, titre: langue === "ar" ? e.libelle_ar : e.libelle,
      detail: e.detail, source: e.source })),
    ...m.echeances.filter((e) => e.date && e.regle.actif && !["respecte", "conforme", "regularise_en_retard", "non_renseigne"].includes(e.statut))
      .map((e) => ({ date: e.date!, genre: "echeance" as const, titre: e.regle.intitule, detail: e.regle.source })),
    { date: m.aujourd_hui, genre: "auj" as const, titre: langue === "ar" ? "اليوم" : "Aujourd'hui" },
  ]
    // même date : étapes d'abord (dans l'ordre de la procédure, déjà donné par l'API), puis échéances, puis « aujourd'hui »
    .map((it, i) => ({ it, i }))
    .sort((a, b) => a.it.date.localeCompare(b.it.date) || RANG_GENRE[a.it.genre] - RANG_GENRE[b.it.genre] || a.i - b.i)
    .map(({ it }) => it);

  const jours = (a: string, b: string) => Math.round((new Date(b).getTime() - new Date(a).getTime()) / 86400000);
  const precedente = (i: number) => { for (let k = i - 1; k >= 0; k--) if (items[k].genre === "etape") return items[k]; return null; };
  return (
    <ol className="relative ms-2 border-s border-line-2">
      {items.map((it, i) => it.genre === "auj" ? (
        <li key={i} className="relative -ms-px my-3 border-t-2 border-dashed border-steel ps-4 pt-1 text-[12.5px] font-medium text-steel tnum">
          {it.titre} — {dateCourte(it.date)}
        </li>
      ) : (
        <li key={i} className="relative pb-4 ps-5">
          <span className={`absolute -start-[5px] top-1.5 h-2.5 w-2.5 rounded-full ${it.genre === "etape" ? "bg-olive" : "border-2 border-saffron bg-panel"}`} aria-hidden />
          <div className="flex flex-wrap items-baseline gap-x-3">
            <span className={`tampon tnum ${it.genre === "etape" ? "text-olive" : "text-saffron"}`}>{dateCourte(it.date)}</span>
            <span className={`font-medium ${it.genre === "etape" ? "text-ink" : "text-saffron"}`}>{it.genre === "echeance" ? "Échéance : " : ""}{it.titre}</span>
            {it.genre === "etape" && (() => { const p = precedente(i); const d = p ? jours(p.date, it.date) : null;
              return d != null && d > 0 ? <span title={langue === "ar" ? "المدة منذ المرحلة السابقة" : "Durée depuis l'étape précédente"}
                className={`rounded-full px-2 py-px text-[11.5px] font-medium tnum ${d > 60 ? "bg-stamp-soft text-stamp" : d > 30 ? "bg-saffron-soft text-saffron" : "bg-paper text-ink-2"}`}>+{d} j</span> : null; })()}
          </div>
          {it.detail && <p className="mt-0.5 text-[13px] text-ink-3" dir="auto">{it.detail}</p>}
          {it.source === "saisie" && <p className="text-[12px] text-olive">Saisi dans Rafik et confirmé</p>}
        </li>
      ))}
    </ol>
  );
}

function FormulaireEvenement({ m, fermer, apres, typeInitial }: { m: M; fermer: () => void; apres: () => void; typeInitial?: string }) {
  const { t, rafraichir, notifier } = useApp();
  const { donnees: ref } = useDonnees<any>("/api/referentiels");
  const [type, setType] = useState(typeInitial || "ouverture_plis");
  const [date, setDate] = useState(m.aujourd_hui);
  const [detail, setDetail] = useState("");
  const [piece, setPiece] = useState("");
  const [confirme, setConfirme] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const types = ref ? Object.entries(ref.types_evenements as Record<string, any>).sort((a, b) => a[1].ordre - b[1].ordre) : [];

  async function envoyer() {
    try {
      await api.post(`/api/marches/${m.reference.replace("/", "_")}/evenements`, { type, date, detail, piece, confirme });
      apres(); rafraichir(); fermer();
      notifier(`Étape enregistrée pour ${m.reference} : échéances recalculées`);
    } catch (e: any) { setErreur(e.message); }
  }
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/30 p-4" onClick={fermer}>
      <form onClick={(e) => e.stopPropagation()} onSubmit={(e) => { e.preventDefault(); envoyer(); }} role="dialog" aria-modal="true"
        className="w-full max-w-lg space-y-4 rounded-lg bg-panel p-6 shadow-[0_0_0_1px_var(--color-line)]">
        <h2 className="text-[18px] font-semibold">{t("enregistrer_evenement")} — {m.reference}</h2>
        <label className="block text-[13.5px]">Étape
          <select value={type} onChange={(e) => setType(e.target.value)} className="mt-1 w-full rounded border border-line-2 px-2 py-1.5">
            {types.map(([k, v]) => <option key={k} value={k}>{v.libelle}</option>)}
          </select>
        </label>
        <label className="block text-[13.5px]">Date
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required className="mt-1 w-full rounded border border-line-2 px-2 py-1.5 tnum" />
        </label>
        <label className="block text-[13.5px]">Précision (facultatif)
          <input value={detail} onChange={(e) => setDetail(e.target.value)} dir="auto" className="mt-1 w-full rounded border border-line-2 px-2 py-1.5" />
        </label>
        <label className="block text-[13.5px]">Pièce justificative (référence)
          <input value={piece} onChange={(e) => setPiece(e.target.value)} placeholder="ex. PV n° 12 du 28/11/2026" className="mt-1 w-full rounded border border-line-2 px-2 py-1.5" />
        </label>
        <label className="flex items-start gap-2 text-[13.5px]">
          <input type="checkbox" checked={confirme} onChange={(e) => setConfirme(e.target.checked)} className="mt-1" />
          <span>Je confirme cette étape et sa date au vu de la pièce justificative. Les échéances du marché seront recalculées et l'enregistrement sera journalisé.</span>
        </label>
        {erreur && <p className="text-[13.5px] text-stamp">{erreur}</p>}
        <div className="flex justify-end gap-2">
          <Bouton ton="contour" onClick={fermer}>{t("annuler")}</Bouton>
          <Bouton type="submit" disabled={!confirme}>Enregistrer l'étape</Bouton>
        </div>
      </form>
    </div>
  );
}
