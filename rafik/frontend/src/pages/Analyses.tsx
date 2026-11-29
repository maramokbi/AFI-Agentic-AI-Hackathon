// Analyses : indicateurs et graphiques du portefeuille (données réelles), visuels personnels, points à vérifier.
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { refUrl, type Anomalie, type Echeance, type LigneMarche } from "../api";
import { BandeDurees, BarreSegmentee, BarresHorizontales, ColonnesEmpilees, ColonnesGroupees, Legende } from "../composants/Graphiques";
import { Indicateur, OngletsPilotage, Panneau } from "../composants/Pilotage";
import { BoutonImprimer } from "../composants/Outils";
import { MesVisuels } from "../composants/Visuels";
import { useApp } from "../contexte";
import { millions, PHASES_ORDRE } from "../format";
import { Categorie, Etat, useDonnees } from "../ui";

export const PHASE_LIB: Record<string, [string, string]> = {
  programmation: ["Programmation", "البرمجة"], publicite: ["Publicité", "الإشهار"], ouverture: ["Ouverture", "فتح العروض"],
  evaluation: ["Évaluation", "التقييم"], controle: ["Contrôle", "المراقبة"], attribution: ["Attribution", "الإسناد"],
  execution: ["Exécution", "التنفيذ"], paiement: ["Paiements", "الخلاص"], cloture: ["Clôture", "الختم"],
  infructueux: ["Infructueux", "غير مثمر"], programme: ["Programmé", "مبرمج"],
};
const RANG_CAT: Record<string, number> = { reglementaire: 0, contractuel: 1, interne: 2, indicatif: 3, qualite: 4 };

function grouper<T>(xs: T[], cle: (x: T) => string): T[][] {
  const m = new Map<string, T[]>();
  for (const x of xs) m.set(cle(x), [...(m.get(cle(x)) ?? []), x]);
  return [...m.values()];
}

export function Analyses() {
  const { t, langue, poserQuestion } = useApp();
  const nav = useNavigate();
  const ar = langue === "ar";
  const [simules, setSimules] = useState(false);
  const { donnees: tb, erreur, recharger } = useDonnees<any>(`/api/tableau-de-bord?simules=${simules}`);
  const { donnees: marches } = useDonnees<LigneMarche[]>("/api/marches");
  const { donnees: an } = useDonnees<any>(`/api/analytique?simules=${simules}`);
  const { donnees: plan } = useDonnees<any>("/api/plan");
  const { donnees: echeances } = useDonnees<Echeance[]>("/api/alertes?horizon=120");
  if (!tb || !an) return <><OngletsPilotage /><Etat erreur={erreur} reessayer={recharger} /></>;

  const ind = tb.indicateurs;
  const visibles = (marches ?? []).filter((m) => simules || !m.simule);
  const parPhase = (code: string) => visibles.filter((m) => m.statut.code === code);
  const colonnes = [...PHASES_ORDRE.filter((p) => parPhase(p).length), "infructueux"];

  return (
    <div className="space-y-8">
      <OngletsPilotage />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-[26px] font-bold tracking-tight text-ink">{ar ? "تحاليل المحفظة" : "Analyses du portefeuille"}</h1>
        <span className="flex flex-wrap items-center gap-2"><BoutonImprimer titre="Analyses du portefeuille" />
        <label className="flex items-center gap-2 rounded-lg border border-line-2 bg-panel px-3 py-1.5 text-[13.5px] text-ink-2">
          <input type="checkbox" checked={simules} onChange={(e) => setSimules(e.target.checked)} className="accent-violet" />
          {t("inclure_simules")}
        </label></span>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <Indicateur libelle={ar ? "الاستشارات" : "Consultations"} valeur={ind.marches.valeur} precision={`${ind.lots.valeur} ${ar ? "قسطا" : "lots"}`}
          titre={ind.marches.definition} lien={() => nav("/marches")} />
        <Indicateur libelle={ar ? "المبلغ المسند" : "Montant attribué"} valeur={millions(ind.montant_attribue.valeur)} titre={ind.montant_attribue.definition} />
        <Indicateur libelle={ar ? "أقساط غير مثمرة" : "Lots infructueux"} valeur={ind.lots_infructueux.valeur} ton={ind.lots_infructueux.valeur ? "attention" : "neutre"}
          precision={`${ind.relances.valeur} ${ar ? "معادة" : "relancée(s)"}`} titre={ind.lots_infructueux.definition} lien={() => nav("/marches?filtre=infructueux")} />
        <Indicateur libelle={ar ? "مدة التقييم (الوسيط)" : "Évaluation (médiane)"} valeur={ind.duree_mediane_evaluation.valeur != null ? `${ind.duree_mediane_evaluation.valeur} j` : "—"}
          titre={ind.duree_mediane_evaluation.definition} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Panneau titre={ar ? "الآجال خلال 8 أسابيع" : "Échéances des 8 prochaines semaines"}
          aside={an.en_retard_total > 0 ? <span className="rounded-full bg-stamp-soft px-2.5 py-0.5 text-[12.5px] font-medium text-stamp tnum">+ {an.en_retard_total} {ar ? "متأخرة" : "en retard"}</span> : null}>
          <ColonnesEmpilees hauteur={210}
            colonnes={an.semaines.map((w: any) => ({ cle: w.debut, libelle: w.libelle, detail: `${ar ? "أسبوع" : "Semaine du"} ${w.libelle}`,
              valeurs: { echeance: w.echeance, rappel: w.rappel, a_venir: w.a_venir } }))}
            series={[{ cle: "echeance", libelle: ar ? "اليوم" : "Aujourd'hui", couleur: "var(--color-stamp)" },
              { cle: "rappel", libelle: ar ? "قريبا" : "Bientôt", couleur: "var(--color-orange)" },
              { cle: "a_venir", libelle: ar ? "قادم" : "À venir", couleur: "var(--color-afi-2)" }]}
            surClic={() => nav("/echeances")} />
          <div className="mt-3"><Legende series={[{ cle: "r", libelle: ar ? "قريبا" : "Bientôt", couleur: "var(--color-orange)" },
            { cle: "a", libelle: ar ? "قادم" : "À venir", couleur: "var(--color-afi-2)" }]} /></div>
        </Panneau>
        <Panneau titre={ar ? "فتح العروض : المتوقع والمنجز" : `Ouvertures prévues / réalisées (${an.prevu_realise.annee})`}
          aside={<span className="text-[13px] text-ink-3 tnum">{an.prevu_realise.realise_total} / {an.prevu_realise.prevu_total}</span>}>
          <ColonnesGroupees hauteur={210} repere={String(new Date(an.aujourd_hui).getMonth() + 1)}
            groupes={an.prevu_realise.mois.map((m: any) => ({ cle: String(m.mois), libelle: ar ? m.libelle_ar : m.libelle, valeurs: { prevu: m.prevu, realise: m.realise } }))}
            series={[{ cle: "prevu", libelle: ar ? "متوقع" : "Prévu au plan", couleur: "var(--color-afi-2)" },
              { cle: "realise", libelle: ar ? "منجز" : "Réalisé", couleur: "var(--color-orange)" }]} />
          <div className="mt-3"><Legende series={[{ cle: "p", libelle: ar ? "متوقع في المخطط" : "Prévu au plan", couleur: "var(--color-afi-2)" },
            { cle: "r", libelle: ar ? "فتح فعلي" : "Ouverture réelle", couleur: "var(--color-orange)" }]} /></div>
        </Panneau>
        <Panneau titre={ar ? "المحفظة حسب المرحلة" : "Portefeuille par phase"}>
          <BarresHorizontales couleur="var(--color-afi)" surClic={(c) => nav(`/marches?phase=${c}`)}
            items={tb.par_phase.map((p: any) => ({ cle: p.code, libelle: PHASE_LIB[p.code]?.[ar ? 1 : 0] ?? p.libelle, valeur: p.nombre }))} />
          <div className="mt-6 border-t border-line pt-5">
            <p className="mb-2 text-[14px] font-medium text-ink">{ar ? "الأقساط" : "Lots"}</p>
            <BarreSegmentee segments={[
              { cle: "a", libelle: ar ? "مسندة" : "Attribués", valeur: an.lots.attribues, couleur: "var(--color-olive)" },
              { cle: "c", libelle: ar ? "في الطور" : "En cours", valeur: an.lots.en_cours, couleur: "var(--color-line-2)" },
              { cle: "i", libelle: ar ? "غير مثمرة" : "Infructueux", valeur: an.lots.infructueux, couleur: "var(--color-stamp)" },
            ]} />
          </div>
        </Panneau>
        <Panneau titre={ar ? "المبالغ المسندة حسب الطبيعة" : "Montant attribué par nature"}>
          <BarresHorizontales format={(v) => millions(v)} couleur="var(--color-afi-2)"
            items={an.par_nature.filter((n: any) => n.montant > 0).map((n: any) => ({ cle: n.nature, libelle: n.nature, valeur: n.montant, detail: `${n.nombre} consultation(s)` }))} />
        </Panneau>
        <Panneau titre={ar ? "مدة المراحل (أيام)" : "Durée des étapes (jours)"} className="lg:col-span-2"
          aside={<span className="text-[12.5px] text-ink-3">{ar ? "نقطة لكل صفقة · خط = الوسيط" : "un point par marché · trait = médiane"}</span>}>
          <BandeDurees etapes={an.durees_etapes.map((e: any) => ({ ...e, libelle: ar ? e.libelle_ar : e.libelle }))} surClic={(r) => nav(`/marches/${refUrl(r)}`)} />
        </Panneau>
      </div>

      <MesVisuels d={{ marches: visibles, echeances: (echeances ?? []).filter((e) => simules || !e.simule), plan: plan?.lignes ?? [] }} />

      <section id="points" className="scroll-mt-4">
        <h2 className="mb-4 text-[19px] font-semibold text-ink">{t("points_a_verifier")} <span className="font-normal text-ink-3 tnum">({tb.points.length})</span></h2>
        <ul className="grid gap-4 lg:grid-cols-2">
          {grouper(tb.points as Anomalie[], (a) => a.code)
            .sort((a, b) => (RANG_CAT[a[0].categorie] ?? 9) - (RANG_CAT[b[0].categorie] ?? 9))
            .map((g) => (
            <li key={g[0].code} className="carte p-5">
              <div className="flex flex-wrap items-center gap-2">
                <p className="font-medium text-ink">{g[0].titre}</p>
                <Categorie code={g[0].categorie} />
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {g.map((a) => (
                  <Link key={a.marche} to={`/marches/${refUrl(a.marche)}`} title={a.message}
                    className={`tampon tnum text-saffron hover:bg-saffron-soft ${a.simule ? "simule-hachures" : ""}`}>{a.marche}</Link>
                ))}
              </div>
              <p className="mt-3 line-clamp-2 text-[13px] text-ink-3" title={g[0].message}>{g[0].message}</p>
              <div className="mt-3 flex items-center justify-between gap-2">
                <span className="text-[12.5px] text-ink-3">{g[0].base}</span>
                <button onClick={() => poserQuestion(`Explique le point à vérifier « ${g[0].titre} » sur le marché ${g[0].marche} et ce qu'il faut contrôler.`)}
                  className="text-[13px] font-medium text-steel hover:underline">{t("demander")}</button>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2 className="mb-4 text-[19px] font-semibold text-ink">{t("portefeuille")}</h2>
        <div className="carte overflow-x-auto p-5">
          <ol className="flex min-w-max gap-0">
            {colonnes.map((code, i) => {
              const ms = parPhase(code);
              const infr = code === "infructueux";
              return (
                <li key={code} className={`w-44 shrink-0 border-line px-4 ${i ? "border-s" : ""}`}>
                  <p className={`text-[13px] font-medium ${infr ? "text-stamp" : "text-ink-2"}`}>{PHASE_LIB[code]?.[ar ? 1 : 0] ?? code}</p>
                  <p className="mb-2 text-[26px] font-bold tnum">{ms.length}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {ms.map((m) => (
                      <Link key={m.reference} to={`/marches/${refUrl(m.reference)}`} title={m.objet_fr ?? m.objet_ar ?? ""}
                        className={`tampon tnum ${m.simule ? "text-violet" : m.a_verifier ? "text-saffron" : infr ? "text-stamp" : "text-steel"} hover:bg-paper`}>{m.reference}</Link>
                    ))}
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      </section>
    </div>
  );
}
