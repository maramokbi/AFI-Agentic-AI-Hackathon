import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { refUrl, type LigneMarche } from "../api";
import { useApp } from "../contexte";
import { dateCourte, montant } from "../format";
import { Etat, Simule, useDonnees } from "../ui";

const FILTRES = [
  ["tous", "Tous"], ["a_verifier", "Avec points à vérifier"], ["alertes", "Avec alertes"], ["simplifiee", "Procédure simplifiée"],
  ["infructueux", "Infructueux"], ["simules", "Simulés"],
] as const;

export function Marches() {
  const { langue } = useApp();
  const { donnees, erreur } = useDonnees<LigneMarche[]>("/api/marches");
  const [q, setQ] = useState("");
  const [f, setF] = useState<string>("tous");
  const liste = useMemo(() => (donnees ?? []).filter((m) => {
    const ok = f === "tous" || (f === "a_verifier" && m.a_verifier > 0) || (f === "alertes" && m.alertes > 0)
      || (f === "simplifiee" && m.procedure === "simplifiee") || (f === "infructueux" && m.statut.infructueux)
      || (f === "simules" && m.simule);
    const t = q.trim().toLowerCase();
    return ok && (!t || [m.reference, m.objet_ar, m.objet_fr].some((x) => (x ?? "").toLowerCase().includes(t)));
  }), [donnees, q, f]);

  if (!donnees) return <Etat erreur={erreur} />;
  return (
    <div>
      <h1 className="text-[24px] font-semibold">{langue === "ar" ? "الصفقات" : "Marchés"}</h1>
      <p className="mt-1 text-[14px] text-ink-2">
        {donnees.filter((m) => !m.simule).length} consultations du tableau de suivi de l'AFI et {donnees.filter((m) => m.simule).length} marchés simulés pour la démonstration de l'exécution.
      </p>
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <label className="flex flex-1 items-center gap-2 rounded-md border border-line-2 bg-panel px-3 py-1.5 focus-within:border-steel">
          <Search size={16} className="text-ink-3" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Référence ou mot de l'objet (arabe ou français)"
            dir="auto" className="w-full bg-transparent text-[14px] outline-none" />
        </label>
        <div className="flex flex-wrap gap-1.5">
          {FILTRES.map(([k, lib]) => (
            <button key={k} onClick={() => setF(k)} aria-pressed={f === k}
              className={`rounded-full border px-3 py-1 text-[13px] ${f === k ? "border-ink bg-ink text-white" : "border-line-2 text-ink-2 hover:border-ink"}`}>
              {lib}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-5 overflow-x-auto rounded-md border border-line bg-panel">
        <table className="w-full text-[14px]">
          <thead className="border-b border-line bg-paper text-start text-[12.5px] text-ink-2">
            <tr>
              <th className="px-3 py-2 text-start font-medium">Référence</th>
              <th className="px-3 py-2 text-start font-medium">Objet</th>
              <th className="px-3 py-2 text-start font-medium">Procédure</th>
              <th className="px-3 py-2 text-start font-medium">Où en est le dossier</th>
              <th className="px-3 py-2 text-end font-medium">Montant attribué</th>
              <th className="px-3 py-2 text-start font-medium">Prochaine échéance</th>
            </tr>
          </thead>
          <tbody>
            {liste.map((m) => (
              <tr key={m.reference} className={`border-b border-line last:border-0 hover:bg-paper/70 ${m.simule ? "simule-hachures" : ""}`}>
                <td className="px-3 py-2.5 align-top">
                  <Link to={`/marches/${refUrl(m.reference)}`} className="font-semibold text-ink tnum hover:underline">{m.reference}</Link>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {m.simule && <Simule />}
                    {m.relance > 1 && <span className="rounded-sm bg-paper px-1.5 text-[11.5px] text-ink-2">{m.relance}e tentative</span>}
                  </div>
                </td>
                <td className="max-w-md px-3 py-2.5 align-top">
                  {m.objet_ar && <p dir="rtl" lang="ar" className="ar line-clamp-2 text-ink">{m.objet_ar}</p>}
                  {m.objet_fr && <p className="line-clamp-2 text-[13px] text-ink-2">{m.objet_fr}</p>}
                  <p className="text-[12px] text-ink-3">{m.nature_libelle}</p>
                </td>
                <td className="px-3 py-2.5 align-top text-[13px] text-ink-2">{m.procedure_libelle}</td>
                <td className="px-3 py-2.5 align-top">
                  <p className={m.statut.infructueux ? "font-medium text-stamp" : "text-ink"}>{m.statut.libelle}</p>
                  {m.statut.derniere_etape && <p className="text-[12.5px] text-ink-3 tnum">{m.statut.derniere_etape.libelle}, {dateCourte(m.statut.derniere_etape.date)}</p>}
                  <div className="mt-1 flex gap-1.5 text-[12px]">
                    {m.alertes > 0 && <span className="rounded-full bg-stamp-soft px-2 text-stamp tnum">{m.alertes} alerte{m.alertes > 1 ? "s" : ""}</span>}
                    {m.a_verifier > 0 && <span className="rounded-full bg-saffron-soft px-2 text-saffron tnum">{m.a_verifier} à vérifier</span>}
                  </div>
                </td>
                <td className="px-3 py-2.5 text-end align-top tnum">{montant(m.montant_total)}</td>
                <td className="px-3 py-2.5 align-top text-[13px]">
                  {m.prochaine_echeance ? <><p className="tnum">{dateCourte(m.prochaine_echeance.date)}</p>
                    <p className="text-ink-3">{m.prochaine_echeance.regle}</p></> : <span className="text-ink-3">—</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {liste.length === 0 && <p className="p-6 text-ink-3">Aucun marché ne correspond. Effacez la recherche ou choisissez « Tous ».</p>}
      </div>
    </div>
  );
}
