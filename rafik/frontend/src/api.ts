// Client de l'API Rafik. Session de l'employé (jeton X-Rafik-Jeton) + rôle de travail parmi ses rôles (X-Rafik-Role).

export type Role = "agent_marches" | "dg" | "admin_juridique";

let roleCourant: Role = (localStorage.getItem("rafik.role") as Role) || "agent_marches";
export const definirRole = (r: Role) => { roleCourant = r; localStorage.setItem("rafik.role", r); };

// ---------------------------------------------------------------- session de l'employé
export interface Utilisateur { id: number; nom: string; service: string | null; roles: Role[]; statut: string }
export interface Session { jeton: string; expire: number; utilisateur: Utilisateur }
const CLE_SESSION = "rafik.session";
export const sessionEmploye = {
  lire: (): Session | null => {
    try {
      const s = JSON.parse(localStorage.getItem(CLE_SESSION) || "null");
      return s && s.expire * 1000 > Date.now() ? s : null;
    } catch { return null; }
  },
  ecrire: (s: Session) => localStorage.setItem(CLE_SESSION, JSON.stringify(s)),
  effacer: () => localStorage.removeItem(CLE_SESSION),
};
/** En-têtes d'authentification à joindre à tout appel direct (fetch) de l'API. */
export const entetesSession = (): Record<string, string> => {
  const s = sessionEmploye.lire();
  return { "X-Rafik-Role": roleCourant, ...(s ? { "X-Rafik-Jeton": s.jeton } : {}) };
};
/** Lien vers une ressource de l'API ouverte dans un nouvel onglet (le jeton passe en paramètre). */
export const lienApi = (chemin: string) => {
  const s = sessionEmploye.lire();
  return s ? `${chemin}${chemin.includes("?") ? "&" : "?"}jeton=${encodeURIComponent(s.jeton)}` : chemin;
};

export class ErreurApi extends Error {
  constructor(public statut: number, message: string, public details?: any) { super(message); }
}

// ---------------------------------------------------------------- suivi des chargements (barre de progression)
export interface EtatChargement { en_cours: number; terminees: number; total: number }
let etatCh: EtatChargement = { en_cours: 0, terminees: 0, total: 0 };
const abonnes = new Set<(e: EtatChargement) => void>();
const publier = (e: EtatChargement) => { etatCh = e; abonnes.forEach((f) => f(e)); };
export const suivreChargement = (f: (e: EtatChargement) => void) => { abonnes.add(f); f(etatCh); return () => { abonnes.delete(f); }; };
const debutCh = () => publier({ en_cours: etatCh.en_cours + 1, terminees: etatCh.en_cours ? etatCh.terminees : 0, total: (etatCh.en_cours ? etatCh.total : 0) + 1 });
const finCh = () => publier({ ...etatCh, en_cours: Math.max(0, etatCh.en_cours - 1), terminees: etatCh.terminees + 1 });

/** Télécharge un fichier produit par l'API (POST JSON → fichier), avec la session de l'employé. */
export async function telecharger(chemin: string, corps?: unknown) {
  debutCh();
  try {
    const rep = await fetch(chemin, { method: corps === undefined ? "GET" : "POST",
      headers: { "Content-Type": "application/json", ...entetesSession() }, body: corps === undefined ? undefined : JSON.stringify(corps) });
    if (!rep.ok) throw new ErreurApi(rep.status, `Téléchargement impossible (erreur ${rep.status})`);
    const cd = rep.headers.get("Content-Disposition") || "";
    const nom = decodeURIComponent(/filename\*=UTF-8''([^;]+)/.exec(cd)?.[1] || /filename="([^"]+)"/.exec(cd)?.[1] || "export");
    const url = URL.createObjectURL(await rep.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: nom });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  } finally { finCh(); }
}

async function requete<T>(chemin: string, init?: RequestInit): Promise<T> {
  debutCh();
  try { return await requeteBrute<T>(chemin, init); } finally { finCh(); }
}

async function requeteBrute<T>(chemin: string, init?: RequestInit): Promise<T> {
  const rep = await fetch(chemin, {
    ...init,
    headers: { "Content-Type": "application/json", ...entetesSession(), ...(init?.headers || {}) },
  });
  if (rep.status === 401 && !chemin.startsWith("/api/auth/")) {
    sessionEmploye.effacer();
    window.dispatchEvent(new Event("rafik:deconnexion"));
  }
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
  declencheur?: string; cloture?: string | null;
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

// ---------------------------------------------------------------- espace Admin des données (indépendant des rôles)
const CLE_ADMIN = "rafik.admin";
export const sessionAdmin = {
  lire: (): { jeton: string; nom: string; expire: number } | null => {
    try {
      const s = JSON.parse(sessionStorage.getItem(CLE_ADMIN) || "null");
      return s && s.expire * 1000 > Date.now() ? s : null;
    } catch { return null; }
  },
  ecrire: (s: { jeton: string; nom: string; expire: number }) => sessionStorage.setItem(CLE_ADMIN, JSON.stringify(s)),
  effacer: () => sessionStorage.removeItem(CLE_ADMIN),
};

async function requeteAdmin<T>(chemin: string, init?: RequestInit): Promise<T> {
  const s = sessionAdmin.lire();
  const rep = await fetch(chemin, { ...init, headers: { "Content-Type": "application/json",
    ...(s ? { "X-Rafik-Admin": s.jeton } : {}), ...(init?.headers || {}) } });
  if (!rep.ok) {
    let corps: any = null;
    try { corps = await rep.json(); } catch { /* corps non JSON */ }
    if (rep.status === 401) sessionAdmin.effacer();
    throw new ErreurApi(rep.status, typeof corps?.detail === "string" ? corps.detail : `Erreur ${rep.status}`, corps);
  }
  return rep.json();
}

export const apiAdmin = {
  get: <T = any>(c: string) => requeteAdmin<T>(c),
  post: <T = any>(c: string, corps?: unknown) => requeteAdmin<T>(c, { method: "POST", body: JSON.stringify(corps ?? {}) }),
  patch: <T = any>(c: string, corps: unknown) => requeteAdmin<T>(c, { method: "PATCH", body: JSON.stringify(corps) }),
  supprimer: <T = any>(c: string) => requeteAdmin<T>(c, { method: "DELETE" }),
  /** Envoie un fichier brut (corps = octets) avec son nom dans l'en-tête X-Nom-Fichier. */
  envoyer: <T = any>(c: string, f: File) => requeteAdmin<T>(c, { method: "POST", body: f,
    headers: { "Content-Type": "application/octet-stream", "X-Nom-Fichier": encodeURIComponent(f.name) } }),
  /** Télécharge un export (le jeton passe par l'en-tête, pas par l'URL). */
  telecharger: async (c: string) => {
    const s = sessionAdmin.lire();
    const rep = await fetch(c, { headers: s ? { "X-Rafik-Admin": s.jeton } : {} });
    if (!rep.ok) throw new ErreurApi(rep.status, `Export impossible (erreur ${rep.status})`);
    const nom = /filename="([^"]+)"/.exec(rep.headers.get("Content-Disposition") || "")?.[1] || "export";
    const url = URL.createObjectURL(await rep.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: nom });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  },
};

/** Canal entre onglets : l'Admin signale une nouvelle version, les onglets employés se rechargent tout de suite. */
export const canalDonnees = typeof BroadcastChannel !== "undefined" ? new BroadcastChannel("rafik-donnees") : null;

export interface JeuPublic { version: number; mis_a_jour_le: string; origine: string; nom_fichier: string | null; lignes: number }
