// « Ajouter un visuel » : l'employé compose un graphique à partir des données réelles déjà chargées (marchés,
// échéances, plan prévisionnel). Aucune valeur n'est saisie à la main : chaque barre est un regroupement calculé ici.
// Un visuel sans au moins deux valeurs non nulles n'est pas proposé (il n'apporterait rien).
import { BarChart3, Plus, Trash2, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { Echeance, LigneMarche } from "../api";
import { useApp } from "../contexte";
import { CATEGORIES, millions, STATUTS } from "../format";
import { BarresHorizontales, ColonnesEmpilees, Anneau } from "./Graphiques";

export type Source = "marches" | "echeances" | "plan" | "lots";
export interface Def { id: string; source: Source; mesure: string; dimension: string; type: "barres" | "colonnes" | "anneau"; titre: string }
/** `lots` : lignes du tableau de suivi AFI (/api/tableau-afi), une par lot, avec titulaire et montant. */
export interface Donnees { marches: LigneMarche[]; echeances: Echeance[]; plan: any[]; lots?: any[] }

/** Montant de contrat d'un lot (colonne AJ : texte « 15061735,738 », nombre, ou « غير مثمر »). */
export const montantLot = (v: unknown) => {
  if (typeof v === "number") return v;
  const x = parseFloat(String(v ?? "").replace(/\s/g, "").replace(",", "."));
  return Number.isFinite(x) ? x : 0;
};
const PROC_AR: Record<string, string> = { "عادية": "Procédure ordinaire", "وفق الإجراءات المبسطة": "Procédure simplifiée", "إطارية": "Accord-cadre" };

const MOIS = ["", "janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];

export const SOURCES: Record<Source, { lib: string; mesures: Record<string, { lib: string; f: (x: any) => number; montant?: boolean }>;
  dimensions: Record<string, { lib: string; f: (x: any) => string }> }> = {
  marches: {
    lib: "Marchés (tableau de suivi)",
    mesures: {
      nombre: { lib: "Nombre de consultations", f: () => 1 },
      montant: { lib: "Montant attribué (DT)", f: (m: LigneMarche) => m.montant_total ?? 0, montant: true },
      lots: { lib: "Nombre de lots", f: (m: LigneMarche) => m.lots },
      alertes: { lib: "Échéances en alerte", f: (m: LigneMarche) => m.alertes },
      a_verifier: { lib: "Points à vérifier", f: (m: LigneMarche) => m.a_verifier },
    },
    dimensions: {
      phase: { lib: "Phase du dossier", f: (m: LigneMarche) => m.statut.libelle },
      procedure: { lib: "Procédure", f: (m: LigneMarche) => m.procedure_libelle },
      nature: { lib: "Nature de commande", f: (m: LigneMarche) => m.nature_libelle },
      tentative: { lib: "Tentative", f: (m: LigneMarche) => (m.relance > 1 ? `${m.relance}e tentative` : "1re tentative") },
      verifier: { lib: "Avec / sans point à vérifier", f: (m: LigneMarche) => (m.a_verifier ? "Avec point à vérifier" : "Sans point à vérifier") },
    },
  },
  echeances: {
    lib: "Échéances (120 jours)",
    mesures: { nombre: { lib: "Nombre d'échéances", f: () => 1 } },
    dimensions: {
      statut: { lib: "Urgence", f: (e: Echeance) => STATUTS[e.statut]?.fr ?? e.statut },
      categorie: { lib: "Catégorie de règle", f: (e: Echeance) => CATEGORIES[e.regle.categorie]?.fr ?? e.regle.categorie },
      regle: { lib: "Règle", f: (e: Echeance) => e.regle.intitule },
      marche: { lib: "Marché", f: (e: Echeance) => e.marche },
    },
  },
  plan: {
    lib: "Plan prévisionnel",
    mesures: {
      nombre: { lib: "Nombre de lignes", f: () => 1 },
      cout: { lib: "Coût estimé (DT)", f: (l: any) => l.cout_dt ?? 0, montant: true },
    },
    dimensions: {
      feuille: { lib: "Appels d'offres / consultations", f: (l: any) => (l.feuille === "ao" ? "Appels d'offres" : "Consultations") },
      financement: { lib: "Financement", f: (l: any) => (l.financement ?? "—").trim() },
      procedure: { lib: "Procédure", f: (l: any) => (l.procedure ?? "—").trim() },
      mois: { lib: "Mois prévu d'ouverture", f: (l: any) => (l.ouverture_prevue ? `${String(l.ouverture_prevue.mois).padStart(2, "0")} ${MOIS[l.ouverture_prevue.mois]}` : "—") },
      lance: { lib: "Lancé (rapproché du suivi)", f: (l: any) => (l.realisation?.lance ? "Lancé" : "Sans correspondance") },
    },
  },
  lots: {
    lib: "Lots et titulaires (tableau de suivi AFI)",
    mesures: {
      nombre: { lib: "Nombre de lots", f: () => 1 },
      montant: { lib: "Montant du contrat (DT)", f: (r: any) => montantLot(r.valeurs?.AJ), montant: true },
    },
    dimensions: {
      titulaire: { lib: "Titulaire", f: (r: any) => (String(r.valeurs?.AJ ?? "").includes("غير مثمر") ? "Infructueux" : (r.valeurs?.AD ?? "").toString().trim() || "Sans titulaire") },
      procedure: { lib: "Procédure", f: (r: any) => PROC_AR[(r.valeurs?.F ?? "").trim()] ?? ((r.valeurs?.F ?? "—").trim() || "—") },
      statut: { lib: "Phase du dossier", f: (r: any) => r.rafik?.statut_libelle ?? "—" },
      decision: { lib: "Décision du conseil d'administration", f: (r: any) => (r.valeurs?.AG ? `CA : ${r.valeurs.AG}` : "Sans décision du CA") },
      marche: { lib: "Marché", f: (r: any) => r.reference ?? "—" },
    },
  },
};

export function regrouper(def: Pick<Def, "source" | "mesure" | "dimension">, d: Donnees) {
  const src = SOURCES[def.source];
  const rows: any[] = def.source === "marches" ? d.marches : def.source === "echeances" ? d.echeances
    : def.source === "lots" ? (d.lots ?? []).filter((r: any) => r.reference) : d.plan;
  const m = src.mesures[def.mesure], dim = src.dimensions[def.dimension];
  if (!m || !dim) return [];
  const acc = new Map<string, number>();
  for (const r of rows) acc.set(dim.f(r), (acc.get(dim.f(r)) ?? 0) + m.f(r));
  const items = [...acc.entries()].filter(([, v]) => v > 0).map(([cle, valeur]) => ({ cle, libelle: cle.replace(/^\d\d /, ""), valeur }));
  return def.dimension === "mois" ? items.sort((a, b) => a.cle.localeCompare(b.cle)) : items.sort((a, b) => b.valeur - a.valeur);
}

export function RenduVisuel({ def, d }: { def: Def; d: Donnees }) {
  const items = regrouper(def, d);
  const m = SOURCES[def.source].mesures[def.mesure];
  const fmt = (v: number) => (m?.montant ? millions(v) : String(Math.round(v * 10) / 10));
  if (items.length < 2) return <p className="py-6 text-center text-[13.5px] text-ink-3">Pas assez de données pour ce visuel (moins de deux valeurs).</p>;
  if (def.type === "anneau" && items.length <= 6) return <Anneau items={items} format={fmt} />;
  if (def.type === "colonnes" && items.length <= 14)
    return <ColonnesEmpilees hauteur={200} colonnes={items.map((i) => ({ cle: i.cle, libelle: i.libelle.length > 9 ? i.libelle.slice(0, 8) + "…" : i.libelle, detail: i.libelle, valeurs: { v: i.valeur } }))}
      series={[{ cle: "v", libelle: m?.lib ?? "", couleur: "var(--color-afi-2)" }]} />;
  return <BarresHorizontales items={items.slice(0, 15)} format={fmt} />;
}

/** Clé de stockage des visuels personnels d'un employé (ce poste). */
export const cleVisuels = (uid?: number) => `rafik.visuels.${uid ?? "local"}`;
const lireVisuels = (cle: string): Def[] => { try { return JSON.parse(localStorage.getItem(cle) || "[]"); } catch { return []; } };
/** Ajoute un visuel au tableau de bord personnel (utilisé par la conversation avec Rafik). */
export function ajouterVisuel(uid: number | undefined, def: Def) {
  const cle = cleVisuels(uid);
  try { localStorage.setItem(cle, JSON.stringify([...lireVisuels(cle), { ...def, id: String(Date.now()) }])); } catch { /* stockage indisponible */ }
  window.dispatchEvent(new Event("rafik:visuels"));
}

export function MesVisuels({ d }: { d: Donnees }) {
  const { session, notifier } = useApp();
  const cle = cleVisuels(session?.utilisateur.id);
  const [defs, setDefs] = useState<Def[]>(() => lireVisuels(cle));
  useEffect(() => {
    const recharger = () => setDefs(lireVisuels(cle));
    window.addEventListener("rafik:visuels", recharger);
    return () => window.removeEventListener("rafik:visuels", recharger);
  }, [cle]);
  const [ouvert, setOuvert] = useState(false);
  const enregistrer = (x: Def[]) => { setDefs(x); try { localStorage.setItem(cle, JSON.stringify(x)); } catch { /* stockage indisponible */ } };
  return (
    <section>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-[19px] font-semibold text-ink">Mes visuels</h2>
        <button type="button" onClick={() => setOuvert(true)} data-visite="ajouter-visuel"
          className="inline-flex items-center gap-2 rounded-lg bg-afi px-4 py-2 text-[14px] font-medium text-white hover:bg-ink">
          <Plus size={17} /> Ajouter un visuel
        </button>
      </div>
      {defs.length === 0 ? (
        <button type="button" onClick={() => setOuvert(true)}
          className="flex w-full flex-col items-center gap-2 rounded-xl border-2 border-dashed border-line-2 px-6 py-10 text-center hover:border-afi-2 hover:bg-steel-soft/40">
          <BarChart3 size={28} className="text-afi-2" />
          <span className="font-medium text-ink">Composez vos propres graphiques</span>
          <span className="max-w-md text-[13.5px] text-ink-3">Choisissez une donnée (marchés, échéances, plan), une mesure et un regroupement : le graphique est calculé sur les données réelles.</span>
        </button>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          {defs.map((v) => (
            <div key={v.id} className="carte zone-graphique p-6">
              <div className="mb-4 flex items-start justify-between gap-3">
                <div><h3 className="text-[16px] font-semibold text-ink">{v.titre}</h3>
                  <p className="text-[12.5px] text-ink-3">{SOURCES[v.source].lib}</p></div>
                <button type="button" onClick={() => { enregistrer(defs.filter((x) => x.id !== v.id)); notifier("Visuel retiré", "info"); }}
                  aria-label={`Retirer ${v.titre}`} className="rounded-lg p-1.5 text-ink-3 hover:bg-stamp-soft hover:text-stamp"><Trash2 size={16} /></button>
              </div>
              <RenduVisuel def={v} d={d} />
            </div>
          ))}
        </div>
      )}
      {ouvert && <Compositeur d={d} fermer={() => setOuvert(false)} ajouter={(v) => { enregistrer([...defs, v]); setOuvert(false); notifier("Visuel ajouté"); }} />}
    </section>
  );
}

function Compositeur({ d, fermer, ajouter }: { d: Donnees; fermer: () => void; ajouter: (v: Def) => void }) {
  const [source, setSource] = useState<Source>("marches");
  const [mesure, setMesure] = useState("nombre");
  const [dimension, setDimension] = useState("phase");
  const [type, setType] = useState<Def["type"]>("barres");
  const src = SOURCES[source];
  const items = useMemo(() => regrouper({ source, mesure, dimension }, d), [source, mesure, dimension, d]);
  const titre = `${src.mesures[mesure]?.lib ?? ""} par ${(src.dimensions[dimension]?.lib ?? "").toLowerCase()}`;
  const possible = items.length >= 2;
  const choisirSource = (s: Source) => { setSource(s); setMesure("nombre"); setDimension(Object.keys(SOURCES[s].dimensions)[0]); };
  const sel = "mt-1 w-full rounded-lg border border-line-2 bg-panel px-3 py-2 text-[14px]";
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-ink/40 p-4" onClick={fermer}>
      <div onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-label="Ajouter un visuel"
        className="apparaitre grid max-h-[92vh] w-full max-w-4xl overflow-hidden rounded-2xl bg-panel shadow-2xl md:grid-cols-[300px_1fr]">
        <div className="space-y-4 overflow-y-auto border-b border-line bg-paper/60 p-6 md:border-b-0 md:border-e">
          <h2 className="text-[18px] font-semibold text-ink">Ajouter un visuel</h2>
          <label className="block text-[13px] font-medium text-ink-2">Données
            <select id="visuel-source" value={source} onChange={(e) => choisirSource(e.target.value as Source)} className={sel}>
              {Object.entries(SOURCES).map(([k, v]) => <option key={k} value={k}>{v.lib}</option>)}
            </select></label>
          <label className="block text-[13px] font-medium text-ink-2">Mesure
            <select id="visuel-mesure" value={mesure} onChange={(e) => setMesure(e.target.value)} className={sel}>
              {Object.entries(src.mesures).map(([k, v]) => <option key={k} value={k}>{v.lib}</option>)}
            </select></label>
          <label className="block text-[13px] font-medium text-ink-2">Regrouper par
            <select id="visuel-dimension" value={dimension} onChange={(e) => setDimension(e.target.value)} className={sel}>
              {Object.entries(src.dimensions).map(([k, v]) => <option key={k} value={k}>{v.lib}</option>)}
            </select></label>
          <fieldset>
            <legend className="text-[13px] font-medium text-ink-2">Type de graphique</legend>
            <div className="mt-1 grid grid-cols-3 gap-1.5">
              {([["barres", "Barres"], ["colonnes", "Colonnes"], ["anneau", "Anneau"]] as const).map(([k, lib]) => (
                <button key={k} type="button" onClick={() => setType(k)} aria-pressed={type === k}
                  className={`rounded-lg border px-2 py-1.5 text-[13px] ${type === k ? "border-afi-2 bg-steel-soft font-medium text-afi" : "border-line-2 text-ink-2"}`}>{lib}</button>
              ))}
            </div>
            {type === "anneau" && items.length > 6 && <p className="mt-1.5 text-[12px] text-ink-3">Plus de 6 valeurs : affiché en barres, plus lisible.</p>}
          </fieldset>
        </div>
        <div className="flex min-h-[380px] flex-col p-6">
          <div className="mb-4 flex items-start justify-between gap-3">
            <div><p className="text-[12px] font-semibold uppercase tracking-wide text-ink-3">Aperçu</p>
              <h3 className="text-[17px] font-semibold text-ink">{titre}</h3></div>
            <button type="button" onClick={fermer} aria-label="Fermer" className="rounded-lg p-1.5 text-ink-3 hover:bg-paper"><X size={18} /></button>
          </div>
          <div className="flex-1 overflow-y-auto">
            <RenduVisuel def={{ id: "apercu", source, mesure, dimension, type, titre }} d={d} />
          </div>
          <div className="mt-5 flex items-center justify-end gap-2 border-t border-line pt-4">
            {!possible && <span className="me-auto text-[13px] text-saffron">Ces données ne permettent pas un graphique utile.</span>}
            <button type="button" onClick={fermer} className="rounded-lg border border-line-2 px-4 py-2 text-[14px]">Annuler</button>
            <button type="button" disabled={!possible} onClick={() => ajouter({ id: String(Date.now()), source, mesure, dimension, type, titre })}
              className="rounded-lg bg-afi px-4 py-2 text-[14px] font-medium text-white hover:bg-ink disabled:opacity-40">Ajouter au tableau de bord</button>
          </div>
        </div>
      </div>
    </div>
  );
}
