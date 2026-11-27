import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { definirRole, type Role } from "./api";
import { DICT, type Cle, type Langue } from "./i18n";

interface Ctx {
  langue: Langue; setLangue: (l: Langue) => void; t: (c: Cle) => string;
  role: Role; setRole: (r: Role) => void;
  article: { numero: number; date?: string; texte?: string } | null;
  ouvrirArticle: (numero: number, date?: string, texte?: string) => void; fermerArticle: () => void;
  chatOuvert: boolean; setChatOuvert: (b: boolean) => void;
  marcheCourant: string | null; setMarcheCourant: (r: string | null) => void;
  question: { texte: string; n: number } | null; poserQuestion: (texte: string) => void;
  version: number; rafraichir: () => void;
}

const C = createContext<Ctx>(null!);
export const useApp = () => useContext(C);

// Liens de démonstration : « ?langue=ar&role=dg » fixe la langue et le rôle à l'ouverture.
const PARAMS = new URLSearchParams(window.location.search);
const ROLES_OK: Role[] = ["agent_marches", "dg", "admin_juridique"];
const roleUrl = PARAMS.get("role") as Role | null;
if (roleUrl && ROLES_OK.includes(roleUrl)) definirRole(roleUrl);
const langueUrl = PARAMS.get("langue");
if (langueUrl === "fr" || langueUrl === "ar") localStorage.setItem("rafik.langue", langueUrl);

export function Fournisseur({ children }: { children: ReactNode }) {
  const [langue, setLangue] = useState<Langue>((localStorage.getItem("rafik.langue") as Langue) || "fr");
  const [role, setRoleEtat] = useState<Role>((localStorage.getItem("rafik.role") as Role) || "agent_marches");
  const [article, setArticle] = useState<Ctx["article"]>(null);
  const [chatOuvert, setChatOuvert] = useState(() => window.innerWidth >= 1280);
  const [marcheCourant, setMarcheCourant] = useState<string | null>(null);
  const [question, setQuestion] = useState<Ctx["question"]>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    document.documentElement.lang = langue;
    document.documentElement.dir = langue === "ar" ? "rtl" : "ltr";
    localStorage.setItem("rafik.langue", langue);
  }, [langue]);

  const valeur = useMemo<Ctx>(() => ({
    langue, setLangue, t: (c) => DICT[langue][c] ?? c,
    role, setRole: (r) => { definirRole(r); setRoleEtat(r); setVersion((v) => v + 1); },
    article, ouvrirArticle: (numero, date, texte) => setArticle({ numero, date, texte }), fermerArticle: () => setArticle(null),
    chatOuvert, setChatOuvert, marcheCourant, setMarcheCourant,
    question, poserQuestion: (texte) => { setChatOuvert(true); setQuestion({ texte, n: Date.now() }); },
    version, rafraichir: () => setVersion((v) => v + 1),
  }), [langue, role, article, chatOuvert, marcheCourant, question, version]);

  return <C.Provider value={valeur}>{children}</C.Provider>;
}
