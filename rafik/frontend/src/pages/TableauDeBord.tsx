import { useState } from "react";
import { Link } from "react-router-dom";
import { refUrl, type Anomalie, type Echeance, type LigneMarche } from "../api";
import { EcheanceLigne } from "../composants/EcheanceLigne";
import { useApp } from "../contexte";
import { dateCourte, jours, millions, PHASES_ORDRE } from "../format";
import { Categorie, Etat, Titre, useDonnees } from "../ui";

const PHASE_LIB: Record<string, [string, string]> = {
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

/** Plusieurs marchés touchés par la même règle : une ligne, un tampon par marché (date et retard au survol). */
function GroupeEcheances({ groupe }: { groupe: Echeance[] }) {
  const { langue } = useApp();
  const [ouvert, setOuvert] = useState(false);
  const r = groupe[0].regle;
  const pire = groupe.some((e) => e.statut === "depasse") ? "bg-stamp" : groupe.some((e) => e.statut === "rappel") ? "bg-saffron" : "bg-steel";
  return (
    <li className="relative border-b border-line py-3 ps-4">
      <span className={`absolute inset-y-3 start-0 w-1 rounded-full ${pire}`} aria-hidden />
      <div className="flex flex-wrap items-center gap-2">
        <p className="font-medium">{langue === "ar" && r.intitule_ar ? r.intitule_ar : r.intitule}</p>
        <Categorie code={r.categorie} />
        <span className="text-[13px] text-ink-3 tnum">{groupe.length} marchés</span>
      </div>
      <p className="mt-0.5 text-[12.5px] text-ink-3">{r.source}</p>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {groupe.map((e) => (
          <Link key={e.marche} to={`/marches/${refUrl(e.marche)}`} title={`${e.date} : ${jours(e.jours_restants, langue)}`}
            className={`tampon tnum ${e.statut === "depasse" ? "text-stamp hover:bg-stamp-soft" : "text-saffron hover:bg-saffron-soft"}`}>
            {e.marche} <span className="font-normal opacity-75">{dateCourte(e.date)}</span>
          </Link>
        ))}
      </div>
      <button onClick={() => setOuvert(!ouvert)} aria-expanded={ouvert} className="mt-1.5 text-[12.5px] text-steel hover:underline">
        {ouvert ? "Masquer le détail" : "Voir le détail et les calculs"}
      </button>
      {ouvert && <ul className="mt-1">{groupe.map((e) => <EcheanceLigne key={e.marche} e={e} avecMarche />)}</ul>}
    </li>
  );
}

export function TableauDeBord() {
  const { t, langue, poserQuestion } = useApp();
  const [simules, setSimules] = useState(false);
  const { donnees: tb, erreur } = useDonnees<any>(`/api/tableau-de-bord?simules=${simules}`);
  const { donnees: marches } = useDonnees<LigneMarche[]>("/api/marches");
  if (!tb) return <Etat erreur={erreur} />;

  const ind = tb.indicateurs;
  const visibles = (marches ?? []).filter((m) => simules || !m.simule);
  const parPhase = (code: string) => visibles.filter((m) => m.statut.code === code);
  const colonnes = [...PHASES_ORDRE.filter((p) => parPhase(p).length || ["publicite", "evaluation", "attribution", "execution"].includes(p)), "infructueux"];

  return (
    <div className="space-y-10">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[26px] font-semibold leading-tight tracking-tight">
            {langue === "ar" ? "ما يتطلب تدخلا اليوم" : "Ce qui demande une action aujourd'hui"}
          </h1>
          <p className="mt-1 text-[14px] text-ink-2">
            {tb.perimetre}. Échéances calculées par le moteur de délais ; chaque point renvoie à sa source.
          </p>
        </div>
        <label className="flex items-center gap-2 text-[13.5px] text-ink-2">
          <input type="checkbox" checked={simules} onChange={(e) => setSimules(e.target.checked)} className="accent-violet" />
          {t("inclure_simules")}
        </label>
      </div>

      <div className="grid gap-8 lg:grid-cols-[1.15fr_1fr]">
        <section>
          <Titre aside={<Link to="/echeances" className="text-[13px] text-steel hover:underline">Toutes les échéances</Link>}>
            {t("a_traiter")} <span className="font-normal text-ink-3 tnum">({tb.alertes.length})</span>
          </Titre>
          {tb.alertes.length === 0 ? <p className="text-ink-3">{t("a_traiter_vide")}</p> : (
            <ul>{grouper(tb.alertes as Echeance[], (e) => e.regle.code).map((g) => g.length === 1
              ? <EcheanceLigne key={g[0].regle.code + g[0].marche} e={g[0]} avecMarche />
              : <GroupeEcheances key={g[0].regle.code} groupe={g} />)}</ul>
          )}
        </section>

        <section>
          <Titre>{t("points_a_verifier")} <span className="font-normal text-ink-3 tnum">({tb.points.length})</span></Titre>
          <p className="mb-3 text-[13px] text-ink-3">Rafik signale ; il ne conclut pas. Chaque point est à vérifier dans le dossier.</p>
          <ul className="space-y-3">
            {grouper(tb.points as Anomalie[], (a) => a.code)
              .sort((a, b) => (RANG_CAT[a[0].categorie] ?? 9) - (RANG_CAT[b[0].categorie] ?? 9))
              .map((g) => (
              <li key={g[0].code} className="rounded-md border border-line bg-panel p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-medium text-ink">{g[0].titre}</p>
                  <Categorie code={g[0].categorie} />
                  <span className="text-[13px] text-ink-3 tnum">{g.length} marché{g.length > 1 ? "s" : ""}</span>
                </div>
                <ul className="mt-2 space-y-1.5">
                  {g.map((a) => (
                    <li key={a.marche} className={`flex gap-2 text-[13.5px] ${a.simule ? "simule-hachures" : ""}`}>
                      <Link to={`/marches/${refUrl(a.marche)}`} className="tampon h-fit shrink-0 text-saffron tnum hover:bg-saffron-soft">{a.marche}</Link>
                      <span className="line-clamp-2 text-ink-2" title={a.message}>{a.message}</span>
                    </li>
                  ))}
                </ul>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[12.5px] text-ink-3">{g[0].base}</span>
                  <button onClick={() => poserQuestion(`Explique le point à vérifier « ${g[0].titre} » sur le marché ${g[0].marche} et ce qu'il faut contrôler dans le dossier.`)}
                    className="text-[12.5px] text-steel hover:underline">Demander à Rafik</button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section>
        <Titre>{t("portefeuille")}</Titre>
        <div className="overflow-x-auto pb-2">
          <ol className="flex min-w-max gap-0">
            {colonnes.map((code, i) => {
              const ms = parPhase(code);
              const infr = code === "infructueux";
              return (
                <li key={code} className={`w-40 shrink-0 border-line px-3 ${i ? "border-s" : ""} ${infr ? "ms-4 border-s-2 border-s-stamp/50" : ""}`}>
                  <p className={`text-[13px] font-medium ${infr ? "text-stamp" : "text-ink-2"}`}>
                    {!infr && <span className="me-1 text-ink-3 tnum">{PHASES_ORDRE.indexOf(code) + 1}.</span>}
                    {PHASE_LIB[code]?.[langue === "ar" ? 1 : 0] ?? code}
                  </p>
                  <p className="mb-2 text-[22px] font-semibold tnum">{ms.length}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {ms.map((m) => (
                      <Link key={m.reference} to={`/marches/${refUrl(m.reference)}`} title={m.objet_fr ?? m.objet_ar ?? ""}
                        className={`tampon tnum ${m.simule ? "text-violet" : m.a_verifier ? "text-saffron" : infr ? "text-stamp" : "text-steel"} hover:bg-paper`}>
                        {m.reference}
                      </Link>
                    ))}
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
        <p className="mt-2 text-[12.5px] text-ink-3">Tampon orange : au moins un point à vérifier. Phase = dernière étape datée du dossier.</p>
      </section>

      <section>
        <Titre>{langue === "ar" ? "أرقام المحفظة" : "Le portefeuille en chiffres"}</Titre>
        <dl className="grid grid-cols-2 gap-x-8 gap-y-4 sm:grid-cols-3 lg:grid-cols-6">
          {([
            ["montant_attribue", millions(ind.montant_attribue.valeur), "Montant attribué"],
            ["marches", ind.marches.valeur, "Consultations"],
            ["lots", ind.lots.valeur, "Lots"],
            ["lots_infructueux", ind.lots_infructueux.valeur, "Lots infructueux"],
            ["duree_mediane_evaluation", ind.duree_mediane_evaluation.valeur != null ? `${ind.duree_mediane_evaluation.valeur} j` : "—", "Évaluation (médiane)"],
            ["duree_mediane_ouverture_ca", ind.duree_mediane_ouverture_ca.valeur != null ? `${ind.duree_mediane_ouverture_ca.valeur} j` : "—", "Ouverture → décision CA"],
          ] as const).map(([cle, val, lib]) => (
            <div key={cle} title={ind[cle].definition} className="border-s-2 border-line ps-3">
              <dt className="text-[12.5px] text-ink-3">{lib}</dt>
              <dd className="text-[20px] font-semibold tnum">{val}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-3 text-[12.5px] text-ink-3">Survolez un chiffre pour sa définition. Calculés à partir des dates et montants du tableau de suivi.</p>
      </section>
    </div>
  );
}
