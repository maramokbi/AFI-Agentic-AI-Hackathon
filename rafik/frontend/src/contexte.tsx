import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, canalDonnees, definirRole, sessionEmploye, type JeuPublic, type Role, type Session } from "./api";
import { DICT, type Cle, type Langue } from "./i18n";

interface Ctx {
  langue: Langue; setLangue: (l: Langue) => void; t: (c: Cle) => string;
  role: Role; setRole: (r: Role) => void;
  article: { numero: number; date?: string; texte?: string } | null;
  ouvrirArticle: (numero: number, date?: string, texte?: string) => void; fermerArticle: () => void;
  chatOuvert: boolean; setChatOuvert: (b: boolean) => void;
  /** Panneau de Rafik élargi (graphiques, longues réponses). */
  chatLarge: boolean; setChatLarge: (b: boolean) => void;
  marcheCourant: string | null; setMarcheCourant: (r: string | null) => void;
  question: { texte: string; n: number } | null; poserQuestion: (texte: string) => void;
  version: number; rafraichir: () => void;
  /** Versions actives des jeux de données ; `miseAJour` = annonce d'un import ou d'une modification Admin. */
  jeux: Record<string, JeuPublic | null> | null;
  miseAJour: { quand: number; jeux: string[] } | null; fermerMiseAJour: () => void;
  /** Employé connecté (null : écran de connexion) ; ses rôles sont attribués par l'administrateur. */
  session: Session | null; ouvrirSession: (s: Session) => void; fermerSession: () => void;
  /** Message bref après une action (succès, erreur), affiché quelques secondes. */
  notifier: (texte: string, ton?: "succes" | "erreur" | "info") => void;
  notification: { texte: string; ton: string; n: number } | null;
  visite: boolean; setVisite: (b: boolean) => void;
}

const C = createContext<Ctx>(null!);
export const useApp = () => useContext(C);

// Liens directs : « ?langue=ar&role=dg » fixe la langue et, s'il fait partie des rôles de l'employé, le rôle.
const PARAMS = new URLSearchParams(window.location.search);
const roleUrl = PARAMS.get("role") as Role | null;
const sessionInitiale = sessionEmploye.lire();
const rolesInitiaux = sessionInitiale?.utilisateur.roles ?? [];
const roleMemorise = localStorage.getItem("rafik.role") as Role | null;
definirRole(roleUrl && rolesInitiaux.includes(roleUrl) ? roleUrl
  : roleMemorise && rolesInitiaux.includes(roleMemorise) ? roleMemorise : rolesInitiaux[0] ?? "agent_marches");
const langueUrl = PARAMS.get("langue");
if (langueUrl === "fr" || langueUrl === "ar") localStorage.setItem("rafik.langue", langueUrl);

export function Fournisseur({ children }: { children: ReactNode }) {
  const [langue, setLangue] = useState<Langue>((localStorage.getItem("rafik.langue") as Langue) || "fr");
  const [role, setRoleEtat] = useState<Role>((localStorage.getItem("rafik.role") as Role) || "agent_marches");
  const [session, setSession] = useState<Session | null>(sessionInitiale);
  const [notification, setNotification] = useState<Ctx["notification"]>(null);
  const [visite, setVisite] = useState(false);
  useEffect(() => {
    const surDeconnexion = () => setSession(null);
    window.addEventListener("rafik:deconnexion", surDeconnexion);
    return () => window.removeEventListener("rafik:deconnexion", surDeconnexion);
  }, []);
  const [article, setArticle] = useState<Ctx["article"]>(null);
  const [chatOuvert, setChatOuvert] = useState(false);
  const [chatLarge, setChatLarge] = useState(false);
  const [marcheCourant, setMarcheCourant] = useState<string | null>(null);
  const [question, setQuestion] = useState<Ctx["question"]>(null);
  const [version, setVersion] = useState(0);
  const [jeux, setJeux] = useState<Ctx["jeux"]>(null);
  const [miseAJour, setMiseAJour] = useState<Ctx["miseAJour"]>(null);

  // Synchronisation : toute nouvelle version d'un jeu de données (import, remplacement, modification, restauration)
  // recharge toutes les vues ouvertes (tableaux de bord, marchés, échéances, réponses de Rafik).
  useEffect(() => {
    if (!session) return;
    let derniere: number | null = null;
    let precedents: Record<string, JeuPublic | null> = {};
    let actif = true;
    const verifier = async () => {
      try {
        const r = await api.get<{ version_donnees: number; jeux: Record<string, JeuPublic | null> }>("/api/version-donnees");
        if (!actif) return;
        setJeux(r.jeux);
        if (derniere !== null && r.version_donnees !== derniere) {
          const changes = Object.keys(r.jeux).filter((k) => r.jeux[k]?.version !== precedents[k]?.version);
          setVersion((v) => v + 1);
          setMiseAJour({ quand: Date.now(), jeux: changes });
        }
        derniere = r.version_donnees;
        precedents = r.jeux;
      } catch { /* serveur indisponible : l'erreur s'affiche déjà dans les pages */ }
    };
    verifier();
    const t = window.setInterval(verifier, 15000);
    const surMessage = () => { verifier(); };
    canalDonnees?.addEventListener("message", surMessage);
    const surFocus = () => { if (document.visibilityState === "visible") verifier(); };
    document.addEventListener("visibilitychange", surFocus);
    return () => {
      actif = false; clearInterval(t); canalDonnees?.removeEventListener("message", surMessage);
      document.removeEventListener("visibilitychange", surFocus);
    };
  }, [session]);

  useEffect(() => {
    document.documentElement.lang = langue;
    document.documentElement.dir = langue === "ar" ? "rtl" : "ltr";
    localStorage.setItem("rafik.langue", langue);
  }, [langue]);

  const valeur = useMemo<Ctx>(() => ({
    langue, setLangue, t: (c) => DICT[langue][c] ?? c,
    role, setRole: (r) => { definirRole(r); setRoleEtat(r); setVersion((v) => v + 1); },
    article, ouvrirArticle: (numero, date, texte) => setArticle({ numero, date, texte }), fermerArticle: () => setArticle(null),
    chatOuvert, setChatOuvert, chatLarge, setChatLarge, marcheCourant, setMarcheCourant,
    question, poserQuestion: (texte) => { setChatOuvert(true); setQuestion({ texte, n: Date.now() }); },
    version, rafraichir: () => setVersion((v) => v + 1),
    jeux, miseAJour, fermerMiseAJour: () => setMiseAJour(null),
    session,
    ouvrirSession: (s) => {
      sessionEmploye.ecrire(s);
      const r = s.utilisateur.roles.includes(role) ? role : s.utilisateur.roles[0];
      definirRole(r); setRoleEtat(r); setSession(s); setVersion((v) => v + 1);
      if (!localStorage.getItem(`rafik.visite.${s.utilisateur.id}`)) {
        localStorage.setItem(`rafik.visite.${s.utilisateur.id}`, "1");
        setTimeout(() => setVisite(true), 600);
      }
    },
    fermerSession: () => { sessionEmploye.effacer(); setSession(null); setChatOuvert(false); },
    notifier: (texte, ton = "succes") => setNotification({ texte, ton, n: Date.now() }),
    notification, visite, setVisite,
  }), [langue, role, article, chatOuvert, chatLarge, marcheCourant, question, version, jeux, miseAJour, session, notification, visite]);

  return <C.Provider value={valeur}>{children}</C.Provider>;
}
