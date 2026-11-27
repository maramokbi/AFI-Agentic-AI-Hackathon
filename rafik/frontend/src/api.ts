// Client de l'API Rafik. Le rôle de démonstration est transmis par l'en-tête X-Rafik-Role.

export type Role = "agent_marches" | "dg" | "admin_juridique";

let roleCourant: Role = (localStorage.getItem("rafik.role") as Role) || "agent_marches";
export const definirRole = (r: Role) => { roleCourant = r; localStorage.setItem("rafik.role", r); };

export class ErreurApi extends Error {
  constructor(public statut: number, message: string, public details?: any) { super(message); }
}

async function requete<T>(chemin: string, init?: RequestInit): Promise<T> {
  const rep = await fetch(chemin, {
    ...init,
    headers: { "Content-Type": "application/json", "X-Rafik-Role": roleCourant, ...(init?.headers || {}) },
  });
  if (!rep.ok) {
    let corps: any = null;
    try { corps = await rep.json(); } catch { /* corps non JSON */ }
    const msg = typeof corps?.detail === "string" ? corps.detail
      : Array.isArray(corps?.detail) ? corps.detail.map((d: any) => d.msg).join(" ; ") : `Erreur ${rep.status}`;
    throw new ErreurApi(rep.status, msg, corps);
  }
  return rep.json();
}

export const api = {
  get: <T = any>(c: string) => requete<T>(c),
  post: <T = any>(c: string, corps: unknown) => requete<T>(c, { method: "POST", body: JSON.stringify(corps) }),
};

export const refUrl = (ref: string) => ref.replace("/", "_");

// ---------------------------------------------------------------- types principaux (partiels)
export interface Regle {
  code: string; intitule: string; intitule_ar?: string; categorie: string; categorie_libelle?: string;
  source: string; article?: number | null; actif: boolean; statut_validation: string; note?: string | null;
  simule: boolean; unite: string; duree: number; sens: string; phase?: string; texte?: string | null;
}
export interface Echeance {
  regle: Regle; marche: string; simule: boolean; statut: string; date: string | null;
  jours_restants: number | null; declencheur: { type: string; date: string } | null;
  cloture: { type: string; date: string } | null; calcul: string[]; objet?: string; ecart?: number;
}
export interface Anomalie {
  code: string; gravite: string; categorie: string; categorie_libelle: string; titre: string; message: string;
  base: string; marche: string; simule: boolean; objet?: string;
}
export interface Evenement {
  id: number; type: string; libelle: string; libelle_ar: string; date: string; heure?: string | null;
  detail?: string | null; source: string; saisi_par?: string | null; phase: string;
}
export interface Lot { numero: number; titulaire: string | null; montant: number | null; infructueux: boolean }
export interface Statut {
  code: string; libelle: string; phase: string; infructueux: boolean; partiellement_infructueux: boolean;
  attribue: boolean; signe: boolean;
  derniere_etape: { type: string; libelle: string; date: string } | null;
  prochaine_etape: { type: string; libelle: string; date: string } | null;
}
export interface Marche {
  id: number; reference: string; objet_ar: string | null; objet_fr: string | null; nature: string;
  nature_libelle: string; nature_deduite: boolean; procedure: string; procedure_libelle: string;
  delai_execution_j: number | null; montant_estime_ttc: number | null; plan_statut: string | null;
  relance: number; source: string; simule: boolean; lots: Lot[]; evenements: Evenement[]; statut: Statut;
  montant_total: number | null; echeances: Echeance[]; anomalies: Anomalie[]; aujourd_hui: string;
  numero_ca?: string | null; numero_cicm?: string | null; observation_cicm?: string | null;
}
export interface LigneMarche {
  reference: string; objet_ar: string | null; objet_fr: string | null; nature: string; nature_libelle: string;
  procedure: string; procedure_libelle: string; statut: Statut; montant_total: number | null; simule: boolean;
  relance: number; lots: number; alertes: number; a_verifier: number;
  prochaine_echeance: { date: string; regle: string; statut: string } | null;
}
export interface Source { reference: string; article?: number; texte?: string; rang?: string; simule?: boolean; url?: string }
