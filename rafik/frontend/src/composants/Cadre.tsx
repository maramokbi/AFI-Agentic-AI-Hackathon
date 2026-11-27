import { BookOpen, CalendarClock, FolderOpen, LayoutDashboard, MessageSquareText, Scale, ScrollText } from "lucide-react";
import { useEffect } from "react";
import { NavLink, Outlet } from "react-router-dom";
import type { Role } from "../api";
import { useApp } from "../contexte";
import { dateCourte } from "../format";
import type { Cle } from "../i18n";
import { useDonnees } from "../ui";
import { LecteurArticle } from "./LecteurArticle";
import { Rafik } from "./Rafik";

const NAV: { to: string; cle: Cle; icone: typeof LayoutDashboard; roles?: Role[] }[] = [
  { to: "/", cle: "nav_tableau", icone: LayoutDashboard },
  { to: "/marches", cle: "nav_marches", icone: FolderOpen },
  { to: "/echeances", cle: "nav_echeances", icone: CalendarClock },
  { to: "/textes", cle: "nav_textes", icone: BookOpen },
  { to: "/regles", cle: "nav_regles", icone: Scale },
  { to: "/journal", cle: "nav_journal", icone: ScrollText, roles: ["dg", "admin_juridique"] },
];

const ROLES: { code: Role; fr: string; ar: string }[] = [
  { code: "agent_marches", fr: "Agent des marchés", ar: "عون الصفقات" },
  { code: "dg", fr: "Direction générale", ar: "الإدارة العامة" },
  { code: "admin_juridique", fr: "Administrateur juridique", ar: "المشرف القانوني" },
];

export function Cadre() {
  const { t, langue, setLangue, role, setRole, chatOuvert, setChatOuvert, poserQuestion } = useApp();
  const { donnees: sante } = useDonnees<any>("/api/sante");
  // lien de démonstration : « ?demander=… » ouvre Rafik avec cette question
  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get("demander");
    if (q) poserQuestion(q);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const ia = sante?.moteurs;

  return (
    <div className="flex h-dvh flex-col lg:flex-row">
      <nav aria-label="Navigation principale"
        className="flex shrink-0 items-center gap-1 overflow-x-auto border-b border-line bg-ink px-3 py-2 text-white lg:w-56 lg:flex-col lg:items-stretch lg:border-b-0 lg:px-3 lg:py-5">
        <div className="me-3 flex items-center gap-2.5 lg:mb-7 lg:me-0 lg:px-2">
          <span className="tampon tampon-penche border-white/80 bg-transparent text-white [box-shadow:inset_0_0_0_2px_var(--color-ink),inset_0_0_0_2.6px_white]">رفيق</span>
          <div className="hidden lg:block">
            <p className="text-[17px] font-semibold leading-tight">Rafik</p>
            <p className="text-[12px] leading-tight text-white/60">{t("app_sous_titre")}</p>
          </div>
        </div>
        {NAV.filter((n) => !n.roles || n.roles.includes(role)).map(({ to, cle, icone: I }) => (
          <NavLink key={to} to={to} end={to === "/"}
            className={({ isActive }) => `flex shrink-0 items-center gap-2.5 rounded-md px-2.5 py-2 text-[14.5px] transition-colors ${
              isActive ? "bg-white/12 font-medium text-white" : "text-white/70 hover:bg-white/6 hover:text-white"}`}>
            <I size={17} strokeWidth={1.8} /> <span>{t(cle)}</span>
          </NavLink>
        ))}
        <div className="mt-auto hidden px-2 text-[12px] leading-snug text-white/55 lg:block">
          <p>IA locale (Ollama) :{" "}
            <span className={ia?.llm ? "text-[#9fd3ae]" : "text-[#f3b2ab]"}>{ia ? (ia.llm ? "prête" : "indisponible : réponses sans IA") : "…"}</span>
          </p>
          <p className="mt-1">Aucune donnée n'est envoyée hors de ce poste.</p>
        </div>
      </nav>

      <div className="flex min-w-0 flex-1">
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-panel px-5 py-2.5">
            <p className="text-[13px] text-ink-2">
              {t("aujourd_hui")} : <span className="font-medium text-ink tnum">{dateCourte(sante?.aujourd_hui)}</span>
            </p>
            <div className="ms-auto flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-[13px] text-ink-2">
                {t("role")}
                <select value={role} onChange={(e) => setRole(e.target.value as Role)}
                  className="rounded-md border border-line-2 bg-panel px-2 py-1 text-[13.5px] text-ink">
                  {ROLES.map((r) => <option key={r.code} value={r.code}>{r[langue]}</option>)}
                </select>
              </label>
              <div className="flex overflow-hidden rounded-md border border-line-2 text-[13px]" role="group" aria-label="Langue">
                {(["fr", "ar"] as const).map((l) => (
                  <button key={l} onClick={() => setLangue(l)} aria-pressed={langue === l}
                    className={`px-2.5 py-1 ${langue === l ? "bg-ink text-white" : "text-ink-2 hover:bg-paper"}`}>
                    {l === "fr" ? "Français" : "العربية"}
                  </button>
                ))}
              </div>
              {!chatOuvert && (
                <button onClick={() => setChatOuvert(true)}
                  className="inline-flex items-center gap-1.5 rounded-md bg-steel px-3 py-1.5 text-[13.5px] font-medium text-white hover:bg-ink">
                  <MessageSquareText size={16} /> {t("demander")}
                </button>
              )}
            </div>
          </header>
          <main className="flex-1 overflow-y-auto px-5 py-6 lg:px-8">
            <div className="mx-auto max-w-6xl"><Outlet /></div>
          </main>
        </div>

        {chatOuvert && (
          <div className="fixed inset-0 z-40 border-line bg-panel xl:static xl:z-auto xl:w-[420px] xl:shrink-0 xl:border-s">
            <Rafik />
          </div>
        )}
      </div>
      <LecteurArticle />
    </div>
  );
}
