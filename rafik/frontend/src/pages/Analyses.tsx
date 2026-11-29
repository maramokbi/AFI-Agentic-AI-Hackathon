// Analyses : indicateurs et graphiques du portefeuille (données réelles), visuels personnels, points à vérifier.
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { refUrl, type Anomalie, type Echeance, type LigneMarche } from "../api";
import { Anneau, BandeDurees, BarreSegmentee, BarresHorizontales, ColonnesEmpilees, ColonnesGroupees, Legende } from "../composants/Graphiques";
import { CalendrierEcheances, Courbe, Entonnoir, Jauge } from "../composants/GraphiquesPlus";
import { regrouper } from "../composants/Visuels";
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

// Étapes du tableau de suivi AFI (colonnes datées) : une consultation « atteint » l'étape si la cellule est remplie.
const ETAPES_SUIVI: [string, string, string][] = [
  ["L", "Inscription au plan", "الإدراج بالمخطط"], ["N", "Publication (TUNEPS)", "الإشهار"], ["O", "Ouverture des offres", "فتح العروض"],
  ["Q", "Envoi pour évaluation", "الإحالة على التقييم"], ["S", "Rapport d'évaluation", "تقرير التقييم"],
  ["AB", "Avis de la commission", "رأي اللجنة"], ["AF", "Décision du CA", "قرار مجلس الإدارة"],
  ["AH", "Signature du contrat", "إمضاء العقد"], ["AI", "Enregistrement", "التسجيل"],
];
const FINANCEMENT_FR: Record<string, string> = { "الوكالة": "AFI", "ميزانية الوكالة": "Budget de l'AFI", "الدولة": "État",
  "ميزانية الدولة": "Budget de l'État", "الوكالة + تمويل أجنبي": "AFI + financement extérieur" };
const rempli = (v: unknown) => v != null && String(v).trim() !== "" && !String(v).startsWith("1900");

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
  const { donnees: tafi } = useDonnees<any>("/api/tableau-afi");
  if (!tb || !an) return <><OngletsPilotage /><Etat erreur={erreur} reessayer={recharger} /></>;

  const ind = tb.indicateurs;
  const visibles = (marches ?? []).filter((m) => simules || !m.simule);
  const parPhase = (code: string) => visibles.filter((m) => m.statut.code === code);
  const colonnes = [...PHASES_ORDRE.filter((p) => parPhase(p).length), "infructueux"];
  const lignesSuivi: any[] = (tafi?.lignes ?? []).filter((r: any) => r.reference);
  const refs = [...new Set(lignesSuivi.map((r) => r.reference as string))];
  const entonnoir = ETAPES_SUIVI.map(([col, fr, arl]) => ({ cle: col, libelle: ar ? arl : fr,
    valeur: refs.filter((ref) => lignesSuivi.some((r) => r.reference === ref && rempli(r.valeurs?.[col]))).length,
    detail: `${ar ? "العمود" : "Colonne"} ${col} ${ar ? "من جدول المتابعة" : "du tableau de suivi"}` }));
  const signesManquants = entonnoir.find((e) => e.cle === "AF")!.valeur - entonnoir.find((e) => e.cle === "AH")!.valeur;
  const titulaires = tafi ? regrouper({ source: "lots", mesure: "montant", dimension: "titulaire" },
    { marches: [], echeances: [], plan: [], lots: lignesSuivi }).slice(0, 8) : [];
  const mois: any[] = an.prevu_realise?.mois ?? [];
  let cp = 0, cr = 0;
  const cumul = mois.map((m) => { cp += m.prevu || 0; cr += m.realise || 0;
    return { cle: String(m.mois), libelle: ar ? m.libelle_ar : m.libelle, valeurs: { prevu: cp, realise: cr } }; });
  const sy = plan?.synthese;
  const lignesPlan: any[] = plan?.lignes ?? [];
  const coutTotal = lignesPlan.reduce((a, l) => a + (l.cout_dt ?? 0), 0);
  const coutLance = lignesPlan.filter((l) => l.realisation?.lance).reduce((a, l) => a + (l.cout_dt ?? 0), 0);
  const financement = Object.entries((sy?.cout_par_financement_kdt ?? {}) as Record<string, number>)
    .map(([k, v]) => ({ cle: k, libelle: ar ? k : FINANCEMENT_FR[k.trim()] ?? k, valeur: v * 1000 })).sort((a, b) => b.valeur - a.valeur);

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

      <section className="carte zone-graphique grid gap-6 p-6 sm:grid-cols-3">
        {sy?.appels_offres ? <Jauge valeur={sy.lances} total={sy.appels_offres} couleur="var(--color-vert)" libelle={ar ? "المخطط المنطلق" : "Plan lancé"}
          detail={ar ? "طلبات عروض المخطط المطابقة لصفقة" : "Appels d'offres du plan rapprochés d'un marché"} /> : <p className="text-[13px] text-ink-3">{ar ? "المخطط غير محمل" : "Plan non chargé"}</p>}
        <Jauge valeur={an.lots.attribues} total={an.lots.total} couleur="var(--color-afi-2)" libelle={ar ? "الأقساط المسندة" : "Lots attribués"}
          detail={`${an.lots.infructueux} ${ar ? "غير مثمرة" : "infructueux"} · ${an.lots.en_cours} ${ar ? "في الطور" : "en cours"}`} />
        {coutTotal > 0 ? <Jauge valeur={Math.round(coutLance / 1e5) / 10} total={Math.round(coutTotal / 1e5) / 10} couleur="var(--color-orange)"
          unite={(v) => `${v.toLocaleString("fr-FR")} M`} libelle={ar ? "كلفة المخطط المنطلقة" : "Budget du plan engagé"}
          detail={ar ? "بالمليون دينار، حسب كلفة المخطط" : "En millions de DT, coût estimé au plan"} /> : null}
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Panneau className="zone-graphique" titre={ar ? "مسار الإجراءات : المراحل المنجزة" : "Entonnoir de la procédure"}
          aside={<span className="text-[12.5px] text-ink-3 tnum">{refs.length} {ar ? "استشارة" : "consultations"}</span>}>
          {tafi ? <Entonnoir etapes={entonnoir} surClic={() => nav("/tableau-afi")} /> : <div className="squelette h-64 rounded-xl" />}
          {signesManquants > 0 && (
            <p className="mt-4 rounded-xl border border-stamp/20 bg-stamp-soft/50 px-3 py-2 text-[13px] text-stamp">
              {ar ? <><b>{signesManquants}</b> صفقة بقرار من مجلس الإدارة دون تاريخ إمضاء مسجل.</>
                : <><b>{signesManquants}</b> consultation(s) approuvée(s) par le CA sans date de signature saisie (colonne AH vide).</>}
              <button type="button" onClick={() => poserQuestion(ar ? "ما هي الصفقات المصادق عليها من مجلس الإدارة والتي لم تمض بعد ؟" : "Quels marchés approuvés par le conseil d'administration ne sont pas encore signés ?")}
                className="ms-2 font-semibold underline">{ar ? "اسأل رفيق" : "Demander à Rafik"}</button>
            </p>
          )}
        </Panneau>
        <Panneau className="zone-graphique" titre={ar ? "رزنامة الآجال" : "Calendrier des échéances"}
          aside={<span className="text-[12.5px] text-ink-3">{ar ? "3 أسابيع قبل · 15 بعد" : "3 semaines passées · 15 à venir"}</span>}>
          {echeances ? <CalendrierEcheances langue={ar ? "ar" : "fr"} aujourdHui={an.aujourd_hui} surClic={() => nav("/echeances")}
            echeances={echeances.filter((e) => simules || !e.simule).map((e) => ({ date: e.date, marche: e.marche, statut: e.statut,
              libelle: ar && e.regle.intitule_ar ? e.regle.intitule_ar : e.regle.intitule }))} /> : <div className="squelette h-48 rounded-xl" />}
        </Panneau>
        <Panneau className="zone-graphique" titre={ar ? "فتح العروض : التراكمي المتوقع والمنجز" : `Ouvertures cumulées : prévu / réalisé (${an.prevu_realise.annee})`}
          aside={<span className="text-[13px] text-ink-3 tnum">{an.prevu_realise.realise_total} / {an.prevu_realise.prevu_total}</span>}>
          <Courbe points={cumul} repere={String(new Date(an.aujourd_hui).getMonth() + 1)} libelleRepere={ar ? "اليوم" : "aujourd'hui"}
            series={[{ cle: "prevu", libelle: ar ? "متوقع في المخطط" : "Prévu au plan", couleur: "var(--color-afi-2)" },
              { cle: "realise", libelle: ar ? "فتح فعلي" : "Ouvertures réelles", couleur: "var(--color-orange)" }]} />
        </Panneau>
        <Panneau className="zone-graphique" titre={ar ? "أهم أصحاب الصفقات حسب المبلغ" : "Principaux titulaires (montant des contrats)"}
          aside={<button type="button" onClick={() => poserQuestion(ar ? "رسم بياني للمبالغ حسب صاحب الصفقة" : "Graphique des montants par titulaire")}
            className="text-[13px] font-medium text-steel hover:underline">{ar ? "في المحادثة" : "Ouvrir avec Rafik"}</button>}>
          {tafi ? <BarresHorizontales format={(v) => millions(v)} couleur="var(--color-afi)" items={titulaires} /> : <div className="squelette h-56 rounded-xl" />}
        </Panneau>
        {financement.length > 1 && (
          <Panneau className="zone-graphique lg:col-span-2" titre={ar ? "كلفة المخطط التقديري حسب مصدر التمويل" : "Coût du plan prévisionnel par source de financement"}
            aside={<span className="text-[13px] text-ink-3 tnum">{millions(coutTotal)} · {lignesPlan.length} {ar ? "سطرا" : "lignes"}</span>}>
            <Anneau items={financement.slice(0, 6)} format={(v) => millions(v)} />
          </Panneau>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Panneau className="zone-graphique" titre={ar ? "الآجال خلال 8 أسابيع" : "Échéances des 8 prochaines semaines"}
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
        <Panneau className="zone-graphique" titre={ar ? "فتح العروض : المتوقع والمنجز" : `Ouvertures prévues / réalisées (${an.prevu_realise.annee})`}
          aside={<span className="text-[13px] text-ink-3 tnum">{an.prevu_realise.realise_total} / {an.prevu_realise.prevu_total}</span>}>
          <ColonnesGroupees hauteur={210} repere={String(new Date(an.aujourd_hui).getMonth() + 1)}
            groupes={an.prevu_realise.mois.map((m: any) => ({ cle: String(m.mois), libelle: ar ? m.libelle_ar : m.libelle, valeurs: { prevu: m.prevu, realise: m.realise } }))}
            series={[{ cle: "prevu", libelle: ar ? "متوقع" : "Prévu au plan", couleur: "var(--color-afi-2)" },
              { cle: "realise", libelle: ar ? "منجز" : "Réalisé", couleur: "var(--color-orange)" }]} />
          <div className="mt-3"><Legende series={[{ cle: "p", libelle: ar ? "متوقع في المخطط" : "Prévu au plan", couleur: "var(--color-afi-2)" },
            { cle: "r", libelle: ar ? "فتح فعلي" : "Ouverture réelle", couleur: "var(--color-orange)" }]} /></div>
        </Panneau>
        <Panneau className="zone-graphique" titre={ar ? "المحفظة حسب المرحلة" : "Portefeuille par phase"}>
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
        <Panneau className="zone-graphique" titre={ar ? "المبالغ المسندة حسب الطبيعة" : "Montant attribué par nature"}>
          <BarresHorizontales format={(v) => millions(v)} couleur="var(--color-afi-2)"
            items={an.par_nature.filter((n: any) => n.montant > 0).map((n: any) => ({ cle: n.nature, libelle: n.nature, valeur: n.montant, detail: `${n.nombre} consultation(s)` }))} />
        </Panneau>
        <Panneau titre={ar ? "مدة المراحل (أيام)" : "Durée des étapes (jours)"} className="zone-graphique lg:col-span-2"
          aside={<span className="text-[12.5px] text-ink-3">{ar ? "نقطة لكل صفقة · خط = الوسيط" : "un point par marché · trait = médiane"}</span>}>
          <BandeDurees etapes={an.durees_etapes.map((e: any) => ({ ...e, libelle: ar ? e.libelle_ar : e.libelle }))} surClic={(r) => nav(`/marches/${refUrl(r)}`)} />
        </Panneau>
      </div>

      <div id="mes-visuels" className="scroll-mt-4"><MesVisuels d={{ marches: visibles, echeances: (echeances ?? []).filter((e) => simules || !e.simule), plan: plan?.lignes ?? [], lots: lignesSuivi }} /></div>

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
