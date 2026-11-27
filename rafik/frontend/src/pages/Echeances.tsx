import { useState } from "react";
import type { Echeance } from "../api";
import { EcheanceLigne } from "../composants/EcheanceLigne";
import { useApp } from "../contexte";
import { Etat, Titre, useDonnees } from "../ui";

const GROUPES: [string, string[], string][] = [
  ["Dépassées", ["depasse"], "Aucune échéance active dépassée."],
  ["Aujourd'hui et bientôt", ["echeance", "rappel"], "Rien pour aujourd'hui ni dans les jours de rappel."],
  ["À venir", ["a_venir"], "Aucune échéance dans l'horizon choisi."],
];

export function Echeances() {
  const { langue } = useApp();
  const [horizon, setHorizon] = useState(60);
  const { donnees, erreur } = useDonnees<Echeance[]>(`/api/alertes?horizon=${horizon}`);
  if (!donnees) return <Etat erreur={erreur} />;
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[24px] font-semibold">{langue === "ar" ? "الآجال" : "Échéances"}</h1>
          <p className="mt-1 max-w-3xl text-[14px] text-ink-2">
            Calculées par le moteur de délais à partir des étapes datées. Chaque échéance indique sa catégorie
            (réglementaire, interne AFI, contractuelle), sa source et le détail du calcul. Les règles non activées ne
            produisent aucune alerte.
          </p>
        </div>
        <label className="text-[13.5px] text-ink-2">Horizon{" "}
          <select value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} className="ms-1 rounded border border-line-2 px-2 py-1">
            {[15, 30, 60, 120].map((h) => <option key={h} value={h}>{h} jours</option>)}
          </select>
        </label>
      </div>
      {GROUPES.map(([titre, statuts, vide]) => {
        const es = donnees.filter((e) => statuts.includes(e.statut));
        return (
          <section key={titre}>
            <Titre>{titre} <span className="font-normal text-ink-3 tnum">({es.length})</span></Titre>
            {es.length === 0 ? <p className="text-ink-3">{vide}</p> : <ul>{es.map((e, i) => <EcheanceLigne key={i} e={e} avecMarche />)}</ul>}
          </section>
        );
      })}
    </div>
  );
}
