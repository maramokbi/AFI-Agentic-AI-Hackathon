import { ArrowDown, ArrowUp, ArrowUpDown, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { refUrl, type LigneMarche } from "../api";
import { useApp } from "../contexte";
import { dateCourte, montant } from "../format";
import { Etat, Simule, useDonnees } from "../ui";
import { BoutonExcel, BoutonImprimer, CaseSelection } from "../composants/Outils";

const FILTRES = [
  ["tous", "Tous"], ["a_verifier", "Avec points à vérifier"], ["alertes", "Avec alertes"], ["simplifiee", "Procédure simplifiée"],
  ["infructueux", "Infructueux"], ["simules", "Simulés"],
] as const;

type CleTri = "reference" | "montant" | "echeance" | "alertes";

export function Marches() {
  const { langue } = useApp();
  const { donnees, erreur } = useDonnees<LigneMarche[]>("/api/marches");
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState("");
  const f = params.get("filtre") ?? "tous";
  const phase = params.get("phase");
  const setF = (x: string) => setParams((p) => { p.set("filtre", x); p.delete("phase"); return p; });
  const [tri, setTri] = useState<{ cle: CleTri; sens: 1 | -1 }>({ cle: "reference", sens: 1 });
  const [sel, setSel] = useState<Set<string>>(new Set());
  const liste = useMemo(() => {
    const l = (donnees ?? []).filter((m) => {
      const ok = f === "tous" || (f === "a_verifier" && m.a_verifier > 0) || (f === "alertes" && m.alertes > 0)
        || (f === "simplifiee" && m.procedure === "simplifiee") || (f === "infructueux" && (m.statut.infructueux || m.statut.partiellement_infructueux))
        || (f === "simules" && m.simule);
      const t = q.trim().toLowerCase();
      return ok && (!phase || m.statut.code === phase)
        && (!t || [m.reference, m.objet_ar, m.objet_fr].some((x) => (x ?? "").toLowerCase().includes(t)));
    });
    const v = (m: LigneMarche): number | string => tri.cle === "montant" ? m.montant_total ?? -1
      : tri.cle === "echeance" ? m.prochaine_echeance?.date ?? "9999" : tri.cle === "alertes" ? m.alertes * 100 + m.a_verifier
      : m.reference.split("/").reverse().join("/");
    return [...l].sort((a, b) => { const x = v(a), y = v(b); return (x < y ? -1 : x > y ? 1 : 0) * tri.sens; });
  }, [donnees, q, f, phase, tri]);
  const trier = (cle: CleTri) => setTri((t) => ({ cle, sens: t.cle === cle ? (-t.sens as 1 | -1) : cle === "reference" || cle === "echeance" ? 1 : -1 }));
  const Th = ({ cle, children, fin }: { cle: CleTri; children: React.ReactNode; fin?: boolean }) => (
    <th className={`px-3 py-2 font-medium ${fin ? "text-end" : "text-start"}`} aria-sort={tri.cle === cle ? (tri.sens === 1 ? "ascending" : "descending") : "none"}>
      <button type="button" onClick={() => trier(cle)} className="inline-flex items-center gap-1 hover:text-ink">
        {children}{tri.cle === cle ? (tri.sens === 1 ? <ArrowUp size={12} /> : <ArrowDown size={12} />) : <ArrowUpDown size={12} className="opacity-40" />}
      </button>
    </th>
  );

  if (!donnees) return <Etat erreur={erreur} />;
  const exportees = () => (sel.size ? liste.filter((m) => sel.has(m.reference)) : liste).map((m) => [
    m.reference, m.objet_ar ?? m.objet_fr ?? "", m.nature_libelle, m.procedure_libelle, m.statut.libelle,
    m.statut.derniere_etape ? `${m.statut.derniere_etape.libelle} (${dateCourte(m.statut.derniere_etape.date)})` : "",
    m.montant_total, m.alertes, m.a_verifier, m.prochaine_echeance ? dateCourte(m.prochaine_echeance.date) : "",
    m.prochaine_echeance?.regle ?? "", m.simule ? "SIMULÉ" : ""]);
  const tous = liste.length > 0 && liste.every((m) => sel.has(m.reference));
  return (
    <div>
      <h1 className="text-[24px] font-semibold">{langue === "ar" ? "الصفقات" : "Marchés"}</h1>
      <p className="mt-1 text-[14px] text-ink-2">
        {donnees.filter((m) => !m.simule).length} consultations du tableau de suivi de l'AFI et {donnees.filter((m) => m.simule).length} marchés simulés pour la démonstration de l'exécution.
      </p>
      {phase && (
        <p className="mt-3 inline-flex items-center gap-2 rounded-md bg-steel-soft px-3 py-1.5 text-[13.5px] text-steel">
          Phase : {phase}
          <button type="button" onClick={() => setParams((p) => { p.delete("phase"); return p; })} className="font-medium underline">retirer</button>
        </p>
      )}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <label className="flex min-w-64 flex-1 items-center gap-2 rounded-md border border-line-2 bg-panel px-3 py-1.5 focus-within:border-steel">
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

      <div className="mt-4 flex flex-wrap items-center justify-end gap-2">
        {sel.size > 0 && <button type="button" onClick={() => setSel(new Set())} className="text-[13px] text-steel hover:underline">Désélectionner ({sel.size})</button>}
        <BoutonExcel titre="Marchés" selection={sel.size || undefined} lignes={exportees}
          filtre={`filtre : ${f}${phase ? `, phase ${phase}` : ""}${q ? `, recherche « ${q} »` : ""} ; tri : ${tri.cle} ${tri.sens === 1 ? "croissant" : "décroissant"}${sel.size ? ` ; ${sel.size} ligne(s) sélectionnée(s)` : ""}`}
          colonnes={["Référence", "Objet", "Nature", "Procédure", "Où en est le dossier", "Dernière étape", "Montant attribué (DT)", "Alertes", "Points à vérifier", "Prochaine échéance", "Règle", "Donnée"]} />
        <BoutonImprimer titre="Marchés" />
      </div>
      <div className="mt-3 overflow-x-auto rounded-md border border-line bg-panel">
        <table className="w-full text-[14px]">
          <thead className="border-b border-line bg-paper text-start text-[12.5px] text-ink-2">
            <tr>
              <th className="no-print w-8 px-3 py-2"><CaseSelection coche={tous} libelle="Tout sélectionner"
                onChange={(b) => setSel(b ? new Set(liste.map((m) => m.reference)) : new Set())} /></th>
              <Th cle="reference">Référence</Th>
              <th className="px-3 py-2 text-start font-medium">Objet</th>
              <th className="px-3 py-2 text-start font-medium">Procédure</th>
              <Th cle="alertes">Où en est le dossier</Th>
              <Th cle="montant" fin>Montant attribué</Th>
              <Th cle="echeance">Prochaine échéance</Th>
            </tr>
          </thead>
          <tbody>
            {liste.map((m) => (
              <tr key={m.reference} className={`border-b border-line last:border-0 hover:bg-paper/70 ${m.simule ? "simule-hachures" : ""} ${sel.has(m.reference) ? "bg-steel-soft/50" : ""}`}>
                <td className="no-print px-3 py-2.5 align-top"><CaseSelection coche={sel.has(m.reference)} libelle={`Sélectionner ${m.reference}`}
                  onChange={(b) => setSel((s) => { const n = new Set(s); if (b) n.add(m.reference); else n.delete(m.reference); return n; })} /></td>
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
                    {m.alertes > 0 && <span className="whitespace-nowrap rounded-full bg-stamp-soft px-2 text-stamp tnum">{m.alertes} alerte{m.alertes > 1 ? "s" : ""}</span>}
                    {m.a_verifier > 0 && <span className="whitespace-nowrap rounded-full bg-saffron-soft px-2 text-saffron tnum">{m.a_verifier} à vérifier</span>}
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
