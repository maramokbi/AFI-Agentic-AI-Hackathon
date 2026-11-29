import { BarChart3, CalendarRange, Home, Table2 } from "lucide-react";
import { NavLink } from "react-router-dom";
import { useApp } from "../contexte";
import { dateCourte } from "../format";

/** En-tête commun aux trois vues du tableau de bord global, avec la provenance des données affichées. */
export function OngletsPilotage() {
  const { t, jeux, langue } = useApp();
  const onglets = [
    { to: "/", cle: "onglet_accueil" as const, I: Home },
    { to: "/analyses", cle: "onglet_synthese" as const, I: BarChart3 },
    { to: "/tableau-afi", cle: "onglet_tableau_afi" as const, I: Table2 },
    { to: "/plan", cle: "onglet_plan" as const, I: CalendarRange },
  ];
  const src = (code: string, lib: string) => {
    const j = jeux?.[code];
    return j ? `${lib} v${j.version} (${dateCourte(j.mis_a_jour_le)})` : `${lib} : non chargé`;
  };
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-2 border-b border-line">
      <nav aria-label="Vues du tableau de bord" data-visite="onglets-pilotage" className="-mb-px flex gap-1 overflow-x-auto">
        {onglets.map(({ to, cle, I }) => (
          <NavLink key={to} to={to} end
            className={({ isActive }) => `inline-flex shrink-0 items-center gap-2 border-b-2 px-3 py-2.5 text-[14.5px] transition-colors ${
              isActive ? "border-afi-2 font-semibold text-afi" : "border-transparent text-ink-2 hover:border-line-2 hover:text-ink"}`}>
            <I size={16} strokeWidth={1.9} /> {t(cle)}
          </NavLink>
        ))}
      </nav>
      <p className="hidden pb-2.5 text-[12px] text-ink-3 md:block" title={langue === "ar" ? "النسخ النشطة للمعطيات" : "Versions actives, gérées dans l'espace Admin des données"}>
        {src("suivi", langue === "ar" ? "جدول المتابعة" : "suivi")} · {src("plan", langue === "ar" ? "المخطط" : "plan")}
      </p>
    </div>
  );
}

/** Carte indicateur : chiffre, libellé, précision ; cliquable quand elle mène à la liste concernée. */
export function Indicateur({ libelle, valeur, precision, ton = "neutre", lien, titre }:
  { libelle: string; valeur: string | number; precision?: string; ton?: "neutre" | "alerte" | "attention" | "bon";
    lien?: () => void; titre?: string }) {
  const bord = { neutre: "border-s-afi-2", alerte: "border-s-stamp", attention: "border-s-saffron", bon: "border-s-olive" }[ton];
  const chiffre = { neutre: "text-ink", alerte: "text-stamp", attention: "text-saffron", bon: "text-olive" }[ton];
  const contenu = (
    <>
      <span className="text-[12.5px] font-medium text-ink-2">{libelle}</span>
      <span className={`mt-1.5 block whitespace-nowrap text-[26px] font-bold leading-none tnum ${chiffre}`}>{valeur}</span>
      {precision && <span className="mt-1.5 block text-[12px] leading-snug text-ink-3">{precision}</span>}
    </>
  );
  const classe = `carte block border-s-4 ${bord} px-5 py-4 text-start`;
  return lien
    ? <button type="button" onClick={lien} title={titre} className={`${classe} carte-lien w-full cursor-pointer`}>{contenu}</button>
    : <div title={titre} className={classe}>{contenu}</div>;
}

export function Panneau({ titre, aside, children, className = "" }:
  { titre: string; aside?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <section className={`carte p-6 ${className}`}>
      <div className="mb-5 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-[16.5px] font-semibold text-ink">{titre}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}
