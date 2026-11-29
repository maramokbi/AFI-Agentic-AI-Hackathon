import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import type { Echeance } from "../api";
import { EcheanceLigne } from "../composants/EcheanceLigne";
import { useApp } from "../contexte";
import { BoutonExcel, BoutonImprimer } from "../composants/Outils";
import { CATEGORIES, dateCourte } from "../format";
import { Etat, Titre, useDonnees } from "../ui";

// Groupes par urgence : ce qui est dépassé d'abord, puis le jour même, la semaine, le mois, plus tard.
const GROUPES: { cle: string; fr: string; ar: string; vide: string; test: (e: Echeance) => boolean; barre: string }[] = [
  { cle: "depasse", fr: "Dépassées", ar: "منقضية", vide: "Aucune échéance active dépassée.", test: (e) => e.statut === "depasse", barre: "bg-stamp" },
  { cle: "jour", fr: "Aujourd'hui", ar: "اليوم", vide: "Rien pour aujourd'hui.", test: (e) => e.statut === "echeance", barre: "bg-stamp" },
  { cle: "semaine", fr: "7 prochains jours", ar: "الأيام السبعة القادمة", vide: "Rien dans les 7 jours.",
    test: (e) => !["depasse", "echeance"].includes(e.statut) && (e.jours_restants ?? 999) <= 7, barre: "bg-orange" },
  { cle: "mois", fr: "Dans les 30 jours", ar: "خلال 30 يوما", vide: "Rien entre 8 et 30 jours.",
    test: (e) => !["depasse", "echeance"].includes(e.statut) && (e.jours_restants ?? 999) > 7 && (e.jours_restants ?? 999) <= 30, barre: "bg-afi-2" },
  { cle: "tard", fr: "Plus tard", ar: "لاحقا", vide: "Rien au-delà de 30 jours dans l'horizon choisi.",
    test: (e) => !["depasse", "echeance"].includes(e.statut) && (e.jours_restants ?? 0) > 30, barre: "bg-line-2" },
];

export function Echeances() {
  const { langue } = useApp();
  const ar = langue === "ar";
  const [horizon, setHorizon] = useState(60);
  const [categorie, setCategorie] = useState("");
  const [q, setQ] = useState("");
  const [groupe, setGroupe] = useState<string | null>(null);
  const { donnees, erreur } = useDonnees<Echeance[]>(`/api/alertes?horizon=${horizon}`);
  const filtrees = useMemo(() => (donnees ?? []).filter((e) => (!categorie || e.regle.categorie === categorie)
    && (!q || e.marche.toLowerCase().includes(q.toLowerCase()) || (e.objet ?? "").includes(q) || e.regle.intitule.toLowerCase().includes(q.toLowerCase()))), [donnees, categorie, q]);
  if (!donnees) return <Etat erreur={erreur} />;
  const cats = [...new Set(donnees.map((e) => e.regle.categorie))];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-[24px] font-bold text-ink">{ar ? "الآجال" : "Échéances et tâches"}</h1>
        <p className="mt-1 max-w-3xl text-[14px] text-ink-2">
          Calculées par le moteur de délais à partir des étapes datées. Chaque échéance indique sa catégorie
          (réglementaire, interne AFI, contractuelle), sa source et le détail du calcul. Les règles non activées ne
          produisent aucune alerte. Enregistrer l'étape qui clôt une échéance la retire de la liste.
        </p>
      </div>

      {/* résumé cliquable + filtres */}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
        {GROUPES.map((g) => {
          const n = filtrees.filter(g.test).length;
          return (
            <button key={g.cle} type="button" onClick={() => setGroupe(groupe === g.cle ? null : g.cle)} aria-pressed={groupe === g.cle}
              className={`carte carte-lien flex items-center gap-3 px-3 py-2.5 text-start ${groupe === g.cle ? "ring-2 ring-afi-2" : ""}`}>
              <span className={`h-8 w-1.5 rounded-full ${g.barre}`} aria-hidden />
              <span><span className="block text-[22px] font-bold leading-none tnum">{n}</span>
                <span className="text-[12.5px] text-ink-2">{ar ? g.ar : g.fr}</span></span>
            </button>
          );
        })}
      </div>
      <div className="carte flex flex-wrap items-center gap-2 p-2.5">
        <label className="flex min-w-52 flex-1 items-center gap-2 rounded-md border border-line-2 px-2.5 py-1.5">
          <Search size={15} className="text-ink-3" />
          <input value={q} onChange={(e) => setQ(e.target.value)} dir="auto" aria-label="Rechercher"
            placeholder={ar ? "مرجع الصفقة أو الأجل" : "Référence du marché ou intitulé de l'échéance"} className="w-full bg-transparent text-[14px] outline-none" />
        </label>
        <select value={categorie} onChange={(e) => setCategorie(e.target.value)} aria-label="Catégorie" className="rounded-md border border-line-2 px-2 py-1.5 text-[13.5px]">
          <option value="">{ar ? "كل الأصناف" : "Toutes les catégories"}</option>
          {cats.map((c) => <option key={c} value={c}>{CATEGORIES[c]?.[ar ? "ar" : "fr"] ?? c}</option>)}
        </select>
        <BoutonExcel titre="Échéances" colonnes={["Urgence", "Marché", "Échéance", "Date", "Jours restants", "Catégorie", "Source", "Calcul"]}
          filtre={`horizon ${horizon} j${categorie ? `, catégorie ${categorie}` : ""}${q ? `, recherche « ${q} »` : ""}${groupe ? `, groupe ${groupe}` : ""}`}
          lignes={() => GROUPES.filter((g) => !groupe || g.cle === groupe).flatMap((g) => filtrees.filter(g.test).map((e) => [
            g.fr, e.marche, e.regle.intitule, dateCourte(e.date), e.jours_restants, CATEGORIES[e.regle.categorie]?.fr ?? e.regle.categorie,
            e.regle.source, e.calcul.join(" | ")]))} />
        <BoutonImprimer titre="Échéances" />
        <label className="text-[13.5px] text-ink-2">{ar ? "الأفق" : "Horizon"}{" "}
          <select value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} className="ms-1 rounded border border-line-2 px-2 py-1.5">
            {[15, 30, 60, 120].map((h) => <option key={h} value={h}>{h} {ar ? "يوما" : "jours"}</option>)}
          </select>
        </label>
      </div>

      {GROUPES.filter((g) => !groupe || g.cle === groupe).map((g) => {
        const es = filtrees.filter(g.test);
        if (!es.length && !groupe && g.cle === "tard") return null;
        return (
          <section key={g.cle}>
            <Titre>{ar ? g.ar : g.fr} <span className="font-normal text-ink-3 tnum">({es.length})</span></Titre>
            {es.length === 0 ? <p className="text-ink-3">{g.vide}</p>
              : <ul className="carte px-3">{es.map((e, i) => <EcheanceLigne key={i} e={e} avecMarche actions />)}</ul>}
          </section>
        );
      })}
    </div>
  );
}
