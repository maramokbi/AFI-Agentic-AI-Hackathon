import { BookOpen, CalendarClock, ChevronDown, CircleHelp, FolderOpen, KeyRound, LayoutDashboard, LogOut,
  RefreshCw, Scale, ScrollText, Search, ShieldCheck, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api, type Echeance, type Role } from "../api";
import { useApp } from "../contexte";
import { dateCourte } from "../format";
import type { Cle } from "../i18n";
import { useDonnees } from "../ui";
import { LecteurArticle } from "./LecteurArticle";
import { Cloche } from "./Cloche";
import { DialogueImpression, EnTeteImpression } from "./Impression";
import { MesRoles } from "./MesRoles";
import { Notification } from "./Notification";
import { BarreChargement } from "./Outils";
import { Palette } from "./Palette";
import { Rafik } from "./Rafik";
import { LanceurRafik, RafikAvatar } from "./RafikAvatar";
import { Visite } from "./Visite";

// Chaque entrée n'est affichée que si le rôle de travail en a le droit (droits inchangés, vérifiés par le serveur).
type Entree = { to: string; cle: Cle; icone: typeof LayoutDashboard; droit?: string; visite: string; badge?: "retard" };
const NAV: { groupe: [string, string]; items: Entree[] }[] = [
  { groupe: ["Pilotage", "القيادة"], items: [{ to: "/", cle: "nav_tableau", icone: LayoutDashboard, visite: "nav-accueil" }] },
  { groupe: ["Dossiers", "الملفات"], items: [
    { to: "/marches", cle: "nav_marches", icone: FolderOpen, visite: "nav-marches" },
    { to: "/echeances", cle: "nav_echeances", icone: CalendarClock, visite: "nav-echeances", badge: "retard" }] },
  { groupe: ["Référentiel", "المرجع"], items: [
    { to: "/textes", cle: "nav_textes", icone: BookOpen, visite: "nav-textes" },
    { to: "/regles", cle: "nav_regles", icone: Scale, visite: "nav-regles" }] },
  { groupe: ["Contrôle", "المراقبة"], items: [{ to: "/journal", cle: "nav_journal", icone: ScrollText, droit: "voir_journal", visite: "nav-journal" }] },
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
  const { t, langue, setLangue, role, chatOuvert, chatLarge, poserQuestion, miseAJour, fermerMiseAJour, jeux } = useApp();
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
  const { donnees: alertes } = useDonnees<Echeance[]>("/api/alertes?horizon=7");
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
  const retard = (alertes ?? []).filter((e) => !e.simule && e.statut === "depasse").length;

  return (
    <div className="cadre-racine flex h-dvh flex-col overflow-hidden lg:flex-row">
      <nav aria-label="Navigation principale" data-visite="navigation"
        className="fond-nuit relative flex shrink-0 items-center gap-1 overflow-x-auto px-3 py-2 text-white lg:w-64 lg:flex-col lg:items-stretch lg:overflow-y-auto lg:px-3.5 lg:py-5">
        <div className="bandeau-afi absolute inset-x-0 top-0 h-1" aria-hidden />
        <div className="me-3 flex items-center gap-3 lg:mb-7 lg:me-0 lg:px-1.5">
          <RafikAvatar taille={40} anneau etat={ia ? (ia.llm ? "pret" : "hors") : undefined} />
          <div className="hidden lg:block">
            <p className="flex items-center gap-2 text-[19px] font-bold leading-tight">Rafik <span className="rounded bg-white/12 px-1.5 py-px text-[10.5px] font-semibold tracking-wider text-white/80">AFI</span></p>
            <p className="text-[12px] leading-tight text-white/60">{t("app_sous_titre")}</p>
          </div>
        </div>
        {NAV.map(({ groupe, items }) => {
          const visibles = items.filter((n) => !n.droit || droits[n.droit]);
          if (!visibles.length) return null;
          return (
            <div key={groupe[0]} className="flex shrink-0 items-center gap-1 lg:mb-3 lg:flex-col lg:items-stretch">
              <p className="hidden px-3 pb-1 text-[10.5px] font-semibold uppercase tracking-[.12em] text-white/40 lg:block">{groupe[ar ? 1 : 0]}</p>
              {visibles.map(({ to, cle, icone: I, visite, badge }) => (
                <NavLink key={to} to={to} end={to === "/"} data-visite={visite}
                  className={({ isActive }) => `group relative flex shrink-0 items-center gap-3 rounded-xl px-3 py-2.5 text-[14.5px] transition-all ${
                    isActive || (to === "/" && pilotage) ? "bg-white/14 font-semibold text-white shadow-[inset_3px_0_0_var(--color-ciel)] rtl:shadow-[inset_-3px_0_0_var(--color-ciel)]" : "text-white/70 hover:bg-white/8 hover:text-white"}`}>
                  <I size={18} strokeWidth={1.8} className="transition-transform group-hover:scale-110" /> <span className="flex-1">{t(cle)}</span>
                  {badge === "retard" && retard > 0 && (
                    <span className="rounded-full bg-stamp px-1.5 py-px text-[11px] font-bold text-white tnum" title={ar ? "آجال منقضية" : "Échéances en retard"}>{retard}</span>
                  )}
                </NavLink>
              ))}
            </div>
          );
        })}
        <NavLink to="/aide" data-visite="nav-aide"
          className={({ isActive }) => `flex shrink-0 items-center gap-3 rounded-xl px-3 py-2.5 text-[14.5px] transition-colors ${
            isActive ? "bg-white/14 font-semibold text-white" : "text-white/70 hover:bg-white/8 hover:text-white"}`}>
          <CircleHelp size={18} strokeWidth={1.8} /> <span>{ar ? "المساعدة" : "Aide"}</span>
        </NavLink>
        <div className="mt-auto hidden pt-6 lg:block">
          <button type="button" onClick={() => poserQuestion(ar ? "لخص لي وضعية اليوم : الآجال المنقضية والقريبة والنقاط للتثبت." : "Résume-moi la situation du jour : échéances en retard, proches et points à vérifier.")}
            className="group w-full rounded-2xl border border-white/12 bg-white/6 p-3 text-start transition-colors hover:bg-white/10">
            <span className="flex items-center gap-2.5">
              <RafikAvatar taille={34} />
              <span className="min-w-0 flex-1">
                <span className="block text-[13px] font-semibold text-white">{ar ? "ملخص اليوم" : "Mon résumé du jour"}</span>
                <span className="block truncate text-[11.5px] text-white/60">{ar ? "اطلب من رفيق" : "Demander à Rafik"}</span>
              </span>
              <Sparkles size={16} className="text-ciel transition-transform group-hover:rotate-12" />
            </span>
          </button>
          <div className="mt-4 space-y-1 px-1.5 text-[11.5px] leading-snug text-white/55">
            <p className="flex items-center gap-1.5">
              <span className={`h-2 w-2 rounded-full ${ia ? (ia.llm ? "bg-[#2fbf71]" : "bg-[#f3b2ab]") : "bg-white/30"}`} aria-hidden />
              {ia ? (ia.llm ? (ar ? "الذكاء الاصطناعي المحلي جاهز" : "IA locale prête") : (ar ? "دون ذكاء اصطناعي" : "IA indisponible : réponses sans IA")) : "…"}
            </p>
            <p className="flex items-center gap-1.5"><ShieldCheck size={12} /> {ar ? "لا تغادر المعطيات هذا الحاسوب." : "Aucune donnée ne quitte ce poste."}</p>
          </div>
        </div>
      </nav>

      <div className="flex min-w-0 flex-1">
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="verre relative z-20 flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line px-5 py-2.5">
            <button type="button" onClick={() => window.dispatchEvent(new Event("rafik:palette"))}
              className="flex min-w-0 flex-1 items-center gap-2.5 rounded-xl border border-line-2 bg-panel px-3 py-2 text-start text-[13.5px] text-ink-3 shadow-[var(--shadow-doux)] transition-colors hover:border-afi-2 sm:max-w-md">
              <Search size={16} /> <span className="flex-1 truncate">{ar ? "ابحث عن صفقة أو صفحة أو اسأل رفيق…" : "Rechercher un marché, une page, ou demander à Rafik…"}</span>
              <kbd className="hidden rounded-md border border-line-2 bg-paper px-1.5 py-px text-[11px] font-medium text-ink-3 sm:inline">Ctrl K</kbd>
            </button>
            <p className="hidden text-[12.5px] text-ink-3 xl:block">
              {sante?.aujourd_hui && <span className="font-semibold text-ink tnum">{dateCourte(sante.aujourd_hui)} · </span>}
              {jeux?.suivi && <>{t("donnees_source")} v{jeux.suivi.version} ({dateCourte(jeux.suivi.mis_a_jour_le)})</>}
            </p>
            <div className="ms-auto flex flex-wrap items-center gap-2.5">
              <div className="flex overflow-hidden rounded-xl border border-line-2 bg-panel text-[13px]" role="group" aria-label="Langue">
                {(["fr", "ar"] as const).map((l) => (
                  <button key={l} onClick={() => setLangue(l)} aria-pressed={langue === l}
                    className={`px-2.5 py-1.5 transition-colors ${langue === l ? "bg-ink text-white" : "text-ink-2 hover:bg-paper"}`}>
                    {l === "fr" ? "FR" : "عربي"}
                  </button>
                ))}
              </div>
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
          <main className="defilement-fin flex-1 overflow-y-auto px-5 py-6 lg:px-9 lg:py-8">
            <div className={`mx-auto ${large ? "max-w-[1600px]" : "max-w-6xl"}`}><EnTeteImpression /></div>
            <div key={role} className={`apparaitre mx-auto ${large ? "max-w-[1600px]" : "max-w-6xl"}`}><Outlet /></div>
          </main>
        </div>

        {/* Rafik reste monté quand le panneau est fermé : la conversation est conservée. */}
        <div data-visite={chatOuvert ? "panneau-rafik" : undefined} aria-hidden={!chatOuvert}
          className={chatOuvert
            ? `glisser fixed inset-0 z-50 bg-panel lg:static lg:z-auto lg:shrink-0 lg:border-s lg:border-line lg:shadow-[-12px_0_32px_-24px_rgb(11_34_56/.45)] ${chatLarge ? "lg:w-[min(680px,52vw)]" : "lg:w-[400px] xl:w-[420px]"}`
            : "hidden"}>
          <Rafik />
        </div>
      </div>
      {!chatOuvert && <LanceurRafik alertes={retard} />}
      <LecteurArticle />
      <Notification />
      <Visite />
      <MesRoles />
      <Palette />
      <DialogueImpression />
      <BarreChargement />
    </div>
  );
}
