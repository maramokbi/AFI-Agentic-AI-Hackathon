import { BookOpen, CalendarClock, ChevronDown, CircleHelp, FolderOpen, KeyRound, LayoutDashboard, LogOut, MessageSquareText,
  RefreshCw, Scale, ScrollText, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api, type Role } from "../api";
import { useApp } from "../contexte";
import { dateCourte } from "../format";
import type { Cle } from "../i18n";
import { useDonnees } from "../ui";
import { LecteurArticle } from "./LecteurArticle";
import { Cloche } from "./Cloche";
import { MesRoles } from "./MesRoles";
import { Notification } from "./Notification";
import { BarreChargement } from "./Outils";
import { Rafik } from "./Rafik";
import { Visite } from "./Visite";

// Chaque entrée n'est affichée que si le rôle de travail en a le droit (droits inchangés, vérifiés par le serveur).
const NAV: { to: string; cle: Cle; icone: typeof LayoutDashboard; droit?: string; visite: string }[] = [
  { to: "/", cle: "nav_tableau", icone: LayoutDashboard, visite: "nav-accueil" },
  { to: "/marches", cle: "nav_marches", icone: FolderOpen, visite: "nav-marches" },
  { to: "/echeances", cle: "nav_echeances", icone: CalendarClock, visite: "nav-echeances" },
  { to: "/textes", cle: "nav_textes", icone: BookOpen, visite: "nav-textes" },
  { to: "/regles", cle: "nav_regles", icone: Scale, visite: "nav-regles" },
  { to: "/journal", cle: "nav_journal", icone: ScrollText, droit: "voir_journal", visite: "nav-journal" },
];

export const ROLES_LIB: Record<Role, { fr: string; ar: string }> = {
  agent_marches: { fr: "Agent des marchés", ar: "عون الصفقات" },
  dg: { fr: "Direction générale", ar: "الإدارة العامة" },
  admin_juridique: { fr: "Administrateur juridique", ar: "المشرف القانوني" },
};

function MenuUtilisateur() {
  const { session, role, setRole, langue, fermerSession, setVisite, notifier } = useApp();
  const [ouvert, setOuvert] = useState(false);
  const [mdp, setMdp] = useState(false);
  const nav = useNavigate();
  const boite = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const fermer = (e: MouseEvent) => { if (!boite.current?.contains(e.target as Node)) setOuvert(false); };
    document.addEventListener("mousedown", fermer);
    return () => document.removeEventListener("mousedown", fermer);
  }, []);
  if (!session) return null;
  const u = session.utilisateur;
  const ar = langue === "ar";
  const initiales = u.nom.split(" ").map((x) => x[0]).slice(0, 2).join("").toUpperCase();
  return (
    <div ref={boite} className="relative" data-visite="menu-utilisateur">
      <button type="button" onClick={() => setOuvert(!ouvert)} aria-expanded={ouvert}
        className="flex items-center gap-2 rounded-full border border-line-2 bg-panel py-1 ps-1 pe-2.5 text-[13.5px] hover:border-ink">
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-afi text-[12px] font-bold text-white">{initiales}</span>
        <span className="hidden text-start leading-tight sm:block">
          <span className="block max-w-36 truncate font-medium text-ink">{u.nom}</span>
          <span className="block text-[11.5px] text-ink-3">{ROLES_LIB[role][ar ? "ar" : "fr"]}</span>
        </span>
        <ChevronDown size={15} className="text-ink-3" />
      </button>
      {ouvert && (
        <div className="apparaitre absolute end-0 z-50 mt-2 w-72 overflow-hidden rounded-xl border border-line bg-panel shadow-xl">
          <div className="border-b border-line px-4 py-3">
            <p className="font-semibold text-ink">{u.nom}</p>
            {u.service && <p className="text-[12.5px] text-ink-3">{u.service}</p>}
          </div>
          <div className="border-b border-line p-2">
            <p className="px-2 pb-1 text-[11.5px] font-semibold uppercase tracking-wide text-ink-3">{ar ? "الصفة" : "Rôle de travail"}</p>
            {u.roles.map((r) => (
              <button key={r} type="button" onClick={() => { setRole(r); setOuvert(false); notifier(ar ? "تم تغيير الصفة" : `Rôle : ${ROLES_LIB[r].fr}`, "info"); }}
                aria-pressed={role === r}
                className={`flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-[14px] ${role === r ? "bg-steel-soft font-medium text-afi" : "text-ink-2 hover:bg-paper"}`}>
                {ROLES_LIB[r][ar ? "ar" : "fr"]} {role === r && <span aria-hidden>✓</span>}
              </button>
            ))}
            {u.roles.length === 1 && <p className="px-2 pt-1 text-[12px] text-ink-3">{ar ? "صفة واحدة حددها المشرف" : "Rôle attribué par l'administrateur"}</p>}
          </div>
          <div className="p-2 text-[14px]">
            <button type="button" onClick={() => { setOuvert(false); nav("/aide"); }} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-ink-2 hover:bg-paper"><CircleHelp size={16} /> {ar ? "المساعدة" : "Aide"}</button>
            <button type="button" onClick={() => { setOuvert(false); nav("/"); setVisite(true); }} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-ink-2 hover:bg-paper"><Sparkles size={16} /> {ar ? "جولة تعريفية" : "Visite guidée"}</button>
            <button type="button" onClick={() => { setOuvert(false); setMdp(true); }} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-ink-2 hover:bg-paper"><KeyRound size={16} /> {ar ? "تغيير كلمة العبور" : "Changer mon mot de passe"}</button>
            <button type="button" onClick={fermerSession} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-stamp hover:bg-stamp-soft"><LogOut size={16} /> {ar ? "خروج" : "Se déconnecter"}</button>
          </div>
        </div>
      )}
      {mdp && <ChangerMdp fermer={() => setMdp(false)} />}
    </div>
  );
}

function ChangerMdp({ fermer }: { fermer: () => void }) {
  const { notifier, langue } = useApp();
  const [ancien, setAncien] = useState("");
  const [nouveau, setNouveau] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const ar = langue === "ar";
  async function envoyer() {
    try { await api.post("/api/moi/mot-de-passe", { ancien, nouveau }); notifier(ar ? "تم تغيير كلمة العبور" : "Mot de passe modifié"); fermer(); }
    catch (e: any) { setErr(e.message); }
  }
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-ink/40 p-4" onClick={fermer}>
      <form onClick={(e) => e.stopPropagation()} onSubmit={(e) => { e.preventDefault(); envoyer(); }} role="dialog" aria-modal="true"
        className="apparaitre w-full max-w-sm space-y-3 rounded-xl bg-panel p-6 shadow-2xl">
        <h2 className="text-[17px] font-semibold">{ar ? "تغيير كلمة العبور" : "Changer mon mot de passe"}</h2>
        <label className="block text-[13.5px] text-ink-2">{ar ? "كلمة العبور الحالية" : "Mot de passe actuel"}
          <input id="mdp-ancien" type="password" value={ancien} onChange={(e) => setAncien(e.target.value)} required autoComplete="current-password" className="mt-1 w-full rounded-lg border border-line-2 px-3 py-2" /></label>
        <label className="block text-[13.5px] text-ink-2">{ar ? "كلمة العبور الجديدة (8 أحرف على الأقل)" : "Nouveau mot de passe (8 caractères au moins)"}
          <input id="mdp-nouveau" type="password" value={nouveau} onChange={(e) => setNouveau(e.target.value)} required minLength={8} autoComplete="new-password" className="mt-1 w-full rounded-lg border border-line-2 px-3 py-2" /></label>
        {err && <p role="alert" className="text-[13px] text-stamp">{err}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={fermer} className="rounded-lg border border-line-2 px-3 py-1.5 text-[14px]">{ar ? "إلغاء" : "Annuler"}</button>
          <button type="submit" className="rounded-lg bg-afi px-3 py-1.5 text-[14px] font-medium text-white hover:bg-ink">{ar ? "حفظ" : "Enregistrer"}</button>
        </div>
      </form>
    </div>
  );
}

export function Cadre() {
  const { t, langue, setLangue, role, chatOuvert, setChatOuvert, poserQuestion, miseAJour, fermerMiseAJour, jeux } = useApp();
  const lieu = useLocation();
  const pilotage = ["/", "/analyses", "/tableau-afi", "/plan"].includes(lieu.pathname);
  const { donnees: moi } = useDonnees<{ droits: Record<string, boolean>; utilisateur: any }>("/api/moi");
  const { session, ouvrirSession } = useApp();
  // rôles modifiés par l'administrateur pendant la session : mis à jour sans reconnexion
  useEffect(() => {
    if (moi?.utilisateur && session && [...moi.utilisateur.roles].sort().join() !== [...session.utilisateur.roles].sort().join())
      ouvrirSession({ ...session, utilisateur: moi.utilisateur });
  }, [moi]); // eslint-disable-line react-hooks/exhaustive-deps
  const { donnees: sante } = useDonnees<any>("/api/sante");
  useEffect(() => {
    if (!miseAJour) return;
    const tm = window.setTimeout(fermerMiseAJour, 9000);
    return () => clearTimeout(tm);
  }, [miseAJour, fermerMiseAJour]);
  // lien direct : « ?demander=… » ouvre Rafik avec cette question
  const { setVisite } = useApp();
  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    const q = p.get("demander");
    if (q) poserQuestion(q);
    if (p.get("visite")) setTimeout(() => setVisite(true), 800);  // « ?visite=1 » lance la visite guidée
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const ia = sante?.moteurs;
  const ar = langue === "ar";
  const droits = moi?.droits ?? {};
  const large = ["/tableau-afi", "/plan"].includes(lieu.pathname);

  return (
    <div className="flex h-dvh flex-col lg:flex-row">
      <nav aria-label="Navigation principale" data-visite="navigation"
        className="relative flex shrink-0 items-center gap-1 overflow-x-auto border-b border-line bg-ink px-3 py-2 text-white lg:w-60 lg:flex-col lg:items-stretch lg:border-b-0 lg:px-3 lg:py-5">
        <div className="bandeau-afi absolute inset-x-0 top-0 h-1" aria-hidden />
        <div className="me-3 flex items-center gap-2.5 lg:mb-8 lg:me-0 lg:px-2">
          <span className="tampon tampon-penche border-white/80 bg-transparent text-white [box-shadow:inset_0_0_0_2px_var(--color-ink),inset_0_0_0_2.6px_white]">رفيق</span>
          <div className="hidden lg:block">
            <p className="text-[18px] font-bold leading-tight">Rafik</p>
            <p className="text-[12px] leading-tight text-white/60">{t("app_sous_titre")}</p>
          </div>
        </div>
        {NAV.filter((n) => !n.droit || droits[n.droit]).map(({ to, cle, icone: I, visite }) => (
          <NavLink key={to} to={to} end={to === "/"} data-visite={visite}
            className={({ isActive }) => `flex shrink-0 items-center gap-3 rounded-lg px-3 py-2.5 text-[15px] transition-colors ${
              isActive || (to === "/" && pilotage) ? "bg-white/12 font-medium text-white shadow-[inset_3px_0_0_var(--color-ciel)]" : "text-white/70 hover:bg-white/6 hover:text-white"}`}>
            <I size={18} strokeWidth={1.8} /> <span>{t(cle)}</span>
          </NavLink>
        ))}
        <NavLink to="/aide" data-visite="nav-aide"
          className={({ isActive }) => `flex shrink-0 items-center gap-3 rounded-lg px-3 py-2.5 text-[15px] transition-colors lg:mt-2 ${
            isActive ? "bg-white/12 font-medium text-white" : "text-white/70 hover:bg-white/6 hover:text-white"}`}>
          <CircleHelp size={18} strokeWidth={1.8} /> <span>{ar ? "المساعدة" : "Aide"}</span>
        </NavLink>
        <div className="mt-auto hidden px-2 text-[12px] leading-snug text-white/55 lg:block">
          <p className="flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-full ${ia ? (ia.llm ? "bg-[#9fd3ae]" : "bg-[#f3b2ab]") : "bg-white/30"}`} aria-hidden />
            {ia ? (ia.llm ? (ar ? "الذكاء الاصطناعي المحلي جاهز" : "IA locale prête") : (ar ? "دون ذكاء اصطناعي" : "IA indisponible : réponses sans IA")) : "…"}
          </p>
          <p className="mt-1">{ar ? "لا تغادر المعطيات هذا الحاسوب." : "Aucune donnée ne quitte ce poste."}</p>
        </div>
      </nav>

      <div className="flex min-w-0 flex-1">
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-panel px-5 py-2.5">
            <p className="text-[13px] text-ink-3">
              <span className="font-medium text-ink tnum">{dateCourte(sante?.aujourd_hui)}</span>
              {jeux?.suivi && <span className="hidden md:inline"> · {t("donnees_source")} v{jeux.suivi.version} ({dateCourte(jeux.suivi.mis_a_jour_le)})</span>}
            </p>
            <div className="ms-auto flex flex-wrap items-center gap-2.5">
              <div className="flex overflow-hidden rounded-lg border border-line-2 text-[13px]" role="group" aria-label="Langue">
                {(["fr", "ar"] as const).map((l) => (
                  <button key={l} onClick={() => setLangue(l)} aria-pressed={langue === l}
                    className={`px-2.5 py-1.5 ${langue === l ? "bg-ink text-white" : "text-ink-2 hover:bg-paper"}`}>
                    {l === "fr" ? "FR" : "عربي"}
                  </button>
                ))}
              </div>
              {!chatOuvert && (
                <button onClick={() => setChatOuvert(true)} data-visite="bouton-rafik"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-afi-2 px-3.5 py-1.5 text-[14px] font-medium text-white hover:bg-ink">
                  <MessageSquareText size={16} /> {t("demander")}
                </button>
              )}
              <Cloche />
              <MenuUtilisateur />
            </div>
          </header>
          {miseAJour && (
            <div role="status" className="flex items-center gap-3 border-b border-olive/30 bg-olive-soft px-5 py-2 text-[13.5px] text-olive">
              <RefreshCw size={15} />
              <span><b>{t("donnees_a_jour")}</b> — {miseAJour.jeux.map((j) => j === "suivi" ? (ar ? "جدول المتابعة" : "tableau de suivi") : (ar ? "المخطط التقديري" : "plan prévisionnel")).join(", ") || "données"}</span>
              <button onClick={fermerMiseAJour} className="ms-auto" aria-label={t("fermer")}><X size={15} /></button>
            </div>
          )}
          <main className="flex-1 overflow-y-auto px-5 py-6 lg:px-9 lg:py-8">
            <div key={role} className={`apparaitre mx-auto ${large ? "max-w-[1600px]" : "max-w-6xl"}`}><Outlet /></div>
          </main>
        </div>

        {chatOuvert && (
          <div className="fixed inset-0 z-40 border-line bg-panel xl:static xl:z-auto xl:w-[420px] xl:shrink-0 xl:border-s" data-visite="panneau-rafik">
            <Rafik />
          </div>
        )}
      </div>
      <LecteurArticle />
      <Notification />
      <Visite />
      <MesRoles />
      <BarreChargement />
    </div>
  );
}
