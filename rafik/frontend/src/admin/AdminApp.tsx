// Espace Admin des données : indépendant de l'interface des employés (autre mise en page, autre accès).
// Import en deux temps (aperçu des écarts puis confirmation), remplacement, export Excel / CSV, édition de lignes,
// historique des versions et restauration, journal. Chaque nouvelle version est propagée à toute la plateforme.
import { ArrowLeft, Database, Download, FileSpreadsheet, History, LogOut, Pencil, Plus, RotateCcw, ScrollText, Search,
  Trash2, Upload, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { apiAdmin, canalDonnees, ErreurApi, sessionAdmin } from "../api";
import { Utilisateurs } from "./Utilisateurs";
import { useApp } from "../contexte";

const fmtDate = (d?: string | null) => d ? new Date(d).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";
const ORIGINES: Record<string, [string, string, string]> = {
  initial: ["Chargement initial", "تحميل أولي", "bg-paper text-ink-2"], import: ["Import de fichier", "توريد ملف", "bg-steel-soft text-steel"],
  edition: ["Modification de ligne", "تعديل سطر", "bg-saffron-soft text-saffron"], restauration: ["Restauration", "استرجاع", "bg-violet-soft text-violet"],
};

function useAdmin<T>(chemin: string | null, dep = 0) {
  const [d, setD] = useState<T | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!chemin) return;
    let ok = true;
    setErr(null);
    apiAdmin.get<T>(chemin).then((x) => ok && setD(x)).catch((e: ErreurApi) => ok && setErr(e.message));
    return () => { ok = false; };
  }, [chemin, dep, n]);
  return { d, err, recharger: () => setN((x) => x + 1) };
}

const signalerNouvelleVersion = () => canalDonnees?.postMessage({ type: "nouvelle_version", quand: Date.now() });

function Bouton({ children, onClick, ton = "plein", disabled, type = "button", title }:
  { children: ReactNode; onClick?: () => void; ton?: "plein" | "contour" | "danger" | "discret"; disabled?: boolean; type?: "button" | "submit"; title?: string }) {
  const c = { plein: "bg-afi text-white hover:bg-ink", contour: "border border-line-2 text-ink hover:border-ink bg-panel",
    danger: "border border-stamp text-stamp hover:bg-stamp-soft bg-panel", discret: "text-steel hover:bg-steel-soft" }[ton];
  return <button type={type} onClick={onClick} disabled={disabled} title={title}
    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[13.5px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${c}`}>{children}</button>;
}

// --------------------------------------------------------------------------- connexion
function Connexion({ apres }: { apres: () => void }) {
  const [mdp, setMdp] = useState("");
  const [nom, setNom] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [actif, setActif] = useState<boolean | null>(null);
  useEffect(() => { fetch("/api/admin/etat").then((r) => r.json()).then((x) => setActif(x.actif)).catch(() => setActif(null)); }, []);
  async function envoyer() {
    setErr(null);
    try {
      const r = await fetch("/api/admin/connexion", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mot_de_passe: mdp, nom }) });
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail || `Erreur ${r.status}`);
      sessionAdmin.ecrire(j);
      apres();
    } catch (e: any) { setErr(e.message); }
  }
  return (
    <div className="flex min-h-dvh items-center justify-center bg-paper p-4">
      <form onSubmit={(e) => { e.preventDefault(); envoyer(); }} className="carte w-full max-w-sm overflow-hidden">
        <div className="bandeau-afi h-1.5" />
        <div className="space-y-4 p-6">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-afi text-white"><Database size={20} /></span>
            <div><p className="text-[17px] font-bold text-ink">Admin des données</p><p className="text-[12.5px] text-ink-3">Rafik · Agence Foncière Industrielle</p></div>
          </div>
          <p className="text-[13.5px] text-ink-2">Espace réservé aux administrateurs habilités : import, export et mise à jour des tableaux de l'AFI. Il ne donne aucun droit sur les décisions des marchés.</p>
          {actif === false && <p className="rounded-md bg-saffron-soft px-3 py-2 text-[13px] text-saffron">Espace désactivé : définir <code>RAFIK_ADMIN_MOT_DE_PASSE</code> dans <code>rafik/.env</code>, puis redémarrer l'API.</p>}
          <label className="block text-[13.5px] font-medium text-ink-2">Votre nom (pour le journal)
            <input id="admin-nom" value={nom} onChange={(e) => setNom(e.target.value)} autoComplete="name" className="mt-1 w-full rounded-md border border-line-2 px-2.5 py-2 text-[14px]" placeholder="ex. Service informatique" />
          </label>
          <label className="block text-[13.5px] font-medium text-ink-2">Mot de passe
            <input id="admin-mdp" type="password" value={mdp} onChange={(e) => setMdp(e.target.value)} autoComplete="current-password" required className="mt-1 w-full rounded-md border border-line-2 px-2.5 py-2 text-[14px]" />
          </label>
          {err && <p role="alert" className="text-[13px] text-stamp">{err}</p>}
          <Bouton type="submit" disabled={!mdp}>Se connecter</Bouton>
          <p className="text-[12.5px] text-ink-3"><Link to="/" className="text-steel hover:underline">Retour à la plateforme Rafik</Link></p>
        </div>
      </form>
    </div>
  );
}

// --------------------------------------------------------------------------- application
export function AdminApp() {
  const [session, setSession] = useState(sessionAdmin.lire());
  const { langue, setLangue } = useApp();
  const nav = useNavigate();
  if (!session) return <Connexion apres={() => setSession(sessionAdmin.lire())} />;
  const quitter = () => { sessionAdmin.effacer(); setSession(null); nav("/admin"); };
  return <AdminConnecte session={session} quitter={quitter} langue={langue} setLangue={setLangue} />;
}

function AdminConnecte({ session, quitter, langue, setLangue }: { session: { nom: string }; quitter: () => void; langue: string; setLangue: (l: any) => void }) {
  const [attente, setAttente] = useState(0);
  const compter = () => apiAdmin.get<any>("/api/admin/utilisateurs").then((d) => setAttente(d.utilisateurs.filter((u: any) => u.statut === "en_attente").length)).catch(() => undefined);
  useEffect(() => { compter(); const t = window.setInterval(compter, 20000); return () => clearInterval(t); }, []);
  return (
    <div className="min-h-dvh bg-paper">
      <header className="bg-ink text-white">
        <div className="bandeau-afi h-1" />
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-5 gap-y-2 px-5 py-3">
          <Link to="/admin" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-md bg-white/12"><Database size={17} /></span>
            <span><span className="block text-[15px] font-bold leading-tight">Admin des données</span>
              <span className="block text-[11.5px] leading-tight text-white/60">Rafik · AFI</span></span>
          </Link>
          <nav className="flex gap-1 text-[13.5px]">
            <NavLink to="/admin" end className={({ isActive }) => `rounded-md px-2.5 py-1.5 ${isActive ? "bg-white/15" : "text-white/75 hover:text-white"}`}>Jeux de données</NavLink>
            <NavLink to="/admin/utilisateurs" className={({ isActive }) => `inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 ${isActive ? "bg-white/15" : "text-white/75 hover:text-white"}`}>
              Utilisateurs {attente > 0 && <span className="rounded-full bg-orange px-1.5 text-[11.5px] font-bold text-white tnum">{attente}</span>}
            </NavLink>
            <NavLink to="/admin/journal" className={({ isActive }) => `rounded-md px-2.5 py-1.5 ${isActive ? "bg-white/15" : "text-white/75 hover:text-white"}`}>Journal</NavLink>
          </nav>
          <div className="ms-auto flex items-center gap-3 text-[13px]">
            <div className="flex overflow-hidden rounded-md border border-white/25" role="group" aria-label="Langue">
              {(["fr", "ar"] as const).map((l) => (
                <button key={l} onClick={() => setLangue(l)} aria-pressed={langue === l} className={`px-2 py-1 ${langue === l ? "bg-white text-ink" : "text-white/80"}`}>{l === "fr" ? "FR" : "عربي"}</button>
              ))}
            </div>
            <a href="/" target="_blank" rel="noreferrer" className="text-white/80 hover:text-white">Ouvrir la plateforme ↗</a>
            <span className="text-white/60">{session.nom}</span>
            <button onClick={quitter} className="inline-flex items-center gap-1 text-white/80 hover:text-white"><LogOut size={15} /> Quitter</button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-5 py-6">
        <Routes>
          <Route index element={<Jeux />} />
          <Route path="jeux/:code" element={<Jeu />} />
          <Route path="journal" element={<JournalAdmin />} />
          <Route path="utilisateurs" element={<Utilisateurs apres={compter} />} />
          <Route path="*" element={<p>Page introuvable.</p>} />
        </Routes>
      </main>
    </div>
  );
}

// --------------------------------------------------------------------------- vue d'ensemble
function Jeux() {
  const { d, err } = useAdmin<any[]>("/api/admin/jeux");
  const [msg, setMsg] = useState<string | null>(null);
  if (err) return <p role="alert" className="text-stamp">{err}</p>;
  if (!d) return <p className="text-ink-3">Chargement…</p>;
  const exporter = async (code: string, f: string) => {
    try { await apiAdmin.telecharger(`/api/admin/jeux/${code}/export?format=${f}`); } catch (e: any) { setMsg(e.message); }
  };
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-[24px] font-bold text-ink">Jeux de données de l'AFI</h1>
        <p className="mt-1 max-w-3xl text-[14px] text-ink-2">
          Une seule version active par jeu alimente toute la plateforme : marchés, échéances, alertes, tableaux de bord,
          tableau de suivi, plan prévisionnel et réponses de Rafik. Chaque import, modification ou restauration crée une
          nouvelle version ; les précédentes restent consultables et restaurables.
        </p>
      </div>
      {msg && <p role="alert" className="text-[13.5px] text-stamp">{msg}</p>}
      <div className="grid gap-4 lg:grid-cols-2">
        {d.map((j) => (
          <article key={j.code} className="carte overflow-hidden">
            <div className="flex items-start gap-3 border-b border-line p-4">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-steel-soft text-afi"><FileSpreadsheet size={20} /></span>
              <div className="min-w-0 flex-1">
                <h2 className="text-[16px] font-bold text-ink">{j.libelle}</h2>
                <p dir="rtl" className="ar text-[13.5px] text-ink-2">{j.libelle_ar}</p>
                <p className="mt-1 text-[13px] text-ink-3">{j.description}</p>
              </div>
            </div>
            {j.actif ? (
              <dl className="grid grid-cols-2 gap-x-6 gap-y-2 p-4 text-[13.5px] sm:grid-cols-3">
                <div><dt className="text-[12px] text-ink-3">Version active</dt><dd className="font-semibold tnum">v{j.actif.version} <span className="font-normal text-ink-3">/ {j.versions}</span></dd></div>
                <div><dt className="text-[12px] text-ink-3">Mise à jour</dt><dd className="tnum">{fmtDate(j.actif.cree_le)}</dd></div>
                <div><dt className="text-[12px] text-ink-3">Par</dt><dd>{j.actif.cree_par}</dd></div>
                <div className="col-span-2 sm:col-span-3"><dt className="text-[12px] text-ink-3">Fichier</dt><dd className="truncate" dir="auto" title={j.actif.nom_fichier}>{j.actif.nom_fichier ?? "—"}</dd></div>
                {j.code === "suivi" ? <>
                  <div><dt className="text-[12px] text-ink-3">Marchés</dt><dd className="font-semibold tnum">{j.actif.resume.marches}</dd></div>
                  <div><dt className="text-[12px] text-ink-3">Lots</dt><dd className="font-semibold tnum">{j.actif.resume.lots}</dd></div>
                  <div><dt className="text-[12px] text-ink-3">Lignes</dt><dd className="font-semibold tnum">{j.actif.lignes}</dd></div>
                </> : <>
                  <div><dt className="text-[12px] text-ink-3">Lignes du plan</dt><dd className="font-semibold tnum">{j.actif.resume.lignes_plan}</dd></div>
                  <div><dt className="text-[12px] text-ink-3">Coût estimé</dt><dd className="font-semibold tnum">{Number(j.actif.resume.cout_total_kdt).toLocaleString("fr-FR")} k DT</dd></div>
                  <div><dt className="text-[12px] text-ink-3">Feuilles</dt><dd className="ar">{j.feuilles.map((f: any) => f.nom).join(" · ")}</dd></div>
                </>}
              </dl>
            ) : <p className="p-4 text-[13.5px] text-saffron">Jamais chargé : importez le fichier.</p>}
            <div className="flex flex-wrap gap-2 border-t border-line bg-paper/60 p-3">
              <Link to={`/admin/jeux/${j.code}?vue=import`} className="inline-flex items-center gap-1.5 rounded-md bg-afi px-3 py-1.5 text-[13.5px] font-medium text-white hover:bg-ink"><Upload size={15} /> Importer / remplacer</Link>
              <Link to={`/admin/jeux/${j.code}?vue=lignes`} className="inline-flex items-center gap-1.5 rounded-md border border-line-2 bg-panel px-3 py-1.5 text-[13.5px] font-medium hover:border-ink"><Pencil size={15} /> Gérer les lignes</Link>
              <Link to={`/admin/jeux/${j.code}?vue=historique`} className="inline-flex items-center gap-1.5 rounded-md border border-line-2 bg-panel px-3 py-1.5 text-[13.5px] font-medium hover:border-ink"><History size={15} /> Historique</Link>
              <span className="ms-auto flex gap-1">
                <Bouton ton="discret" onClick={() => exporter(j.code, "xlsx")} disabled={!j.actif}><Download size={15} /> Excel</Bouton>
                <Bouton ton="discret" onClick={() => exporter(j.code, "csv")} disabled={!j.actif}><Download size={15} /> CSV</Bouton>
              </span>
            </div>
          </article>
        ))}
      </div>
      <section className="carte p-4 text-[13.5px] text-ink-2">
        <h2 className="mb-1 font-semibold text-ink">Comment fonctionne la synchronisation</h2>
        <ol className="list-decimal space-y-1 ps-5">
          <li>Le fichier importé est lu et comparé à la version active : marchés ajoutés, retirés, champs modifiés, dates illisibles. Rien n'est encore modifié.</li>
          <li>Sur confirmation, une nouvelle version devient active ; le fichier d'origine est conservé dans le dossier privé de Rafik.</li>
          <li>Les marchés, lots et étapes sont reconstruits ; les étapes saisies par les agents dans Rafik sont conservées.</li>
          <li>Les écrans ouverts des employés se rechargent d'eux-mêmes ; Rafik répond dès la question suivante avec les nouvelles données et cite la version utilisée.</li>
        </ol>
      </section>
    </div>
  );
}

// --------------------------------------------------------------------------- un jeu : import, lignes, historique
function Jeu() {
  const { code = "" } = useParams();
  const [vue, setVue] = useState(() => new URLSearchParams(window.location.search).get("vue") || "import");
  const [version, setVersion] = useState(0);
  const { d: jeux } = useAdmin<any[]>("/api/admin/jeux", version);
  const j = jeux?.find((x) => x.code === code);
  const choisir = (v: string) => { setVue(v); window.history.replaceState(null, "", `?vue=${v}`); };
  const apres = () => { setVersion((v) => v + 1); signalerNouvelleVersion(); };
  return (
    <div className="space-y-4">
      <Link to="/admin" className="inline-flex items-center gap-1 text-[13px] text-steel hover:underline"><ArrowLeft size={14} className="rtl:-scale-x-100" /> Jeux de données</Link>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[22px] font-bold text-ink">{j?.libelle ?? code}</h1>
          {j?.actif && <p className="text-[13px] text-ink-3">Version active v{j.actif.version} · {fmtDate(j.actif.cree_le)} · {j.actif.cree_par}</p>}
        </div>
        <div className="flex overflow-hidden rounded-md border border-line-2 bg-panel text-[13.5px]" role="tablist">
          {[["import", "Importer / remplacer", Upload], ["lignes", "Lignes", Pencil], ["historique", "Historique", History]].map(([k, lib, I]: any) => (
            <button key={k} role="tab" aria-selected={vue === k} onClick={() => choisir(k)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 ${vue === k ? "bg-afi text-white" : "text-ink-2 hover:bg-paper"}`}><I size={15} /> {lib}</button>
          ))}
        </div>
      </div>
      {vue === "import" && <Import code={code} apres={apres} />}
      {vue === "lignes" && <Lignes code={code} version={version} apres={apres} />}
      {vue === "historique" && <Historique code={code} version={version} apres={apres} />}
    </div>
  );
}

function Import({ code, apres }: { code: string; apres: () => void }) {
  const [fichier, setFichier] = useState<File | null>(null);
  const [apercu, setApercu] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [encours, setEncours] = useState(false);
  const [commentaire, setCommentaire] = useState("");
  const [resultat, setResultat] = useState<any>(null);
  const [survol, setSurvol] = useState(false);
  const entree = useRef<HTMLInputElement>(null);

  async function analyser(f: File) {
    setFichier(f); setApercu(null); setErr(null); setResultat(null); setEncours(true);
    try { setApercu(await apiAdmin.envoyer(`/api/admin/jeux/${code}/analyser`, f)); }
    catch (e: any) { setErr(e.message); } finally { setEncours(false); }
  }
  async function appliquer() {
    setEncours(true); setErr(null);
    try {
      const r = await apiAdmin.post(`/api/admin/jeux/${code}/appliquer`, { jeton: apercu.jeton, commentaire: commentaire || null });
      setResultat(r); setApercu(null); setFichier(null); setCommentaire(""); apres();
    } catch (e: any) { setErr(e.message); } finally { setEncours(false); }
  }
  const m = apercu?.marches;
  const l = apercu?.lignes;
  return (
    <div className="space-y-4">
      {resultat && (
        <div role="status" className="carte border-s-4 border-s-olive p-4">
          <p className="font-semibold text-olive">Version v{resultat.version.version} active : la plateforme est à jour.</p>
          <p className="mt-1 text-[13.5px] text-ink-2">
            {resultat.synchronisation.marches != null
              ? `${resultat.synchronisation.marches} marchés et ${resultat.synchronisation.lots} lots reconstruits ; ${resultat.synchronisation.etapes_saisies_conservees} étape(s) saisie(s) dans Rafik conservée(s)${resultat.synchronisation.etapes_saisies_perdues ? `, ${resultat.synchronisation.etapes_saisies_perdues} sans marché correspondant` : ""}.`
              : "Plan prévisionnel relu par les vues et par Rafik."}{" "}Les écrans ouverts des employés se rechargent d'eux-mêmes.
          </p>
        </div>
      )}
      <label onDragOver={(e) => { e.preventDefault(); setSurvol(true); }} onDragLeave={() => setSurvol(false)}
        onDrop={(e) => { e.preventDefault(); setSurvol(false); const f = e.dataTransfer.files[0]; if (f) analyser(f); }}
        className={`carte flex cursor-pointer flex-col items-center justify-center gap-2 border-2 border-dashed p-8 text-center ${survol ? "border-afi-2 bg-steel-soft" : "border-line-2"}`}>
        <Upload size={26} className="text-afi" />
        <span className="text-[15px] font-semibold text-ink">{fichier ? fichier.name : "Déposer le fichier ici ou cliquer pour le choisir"}</span>
        <span className="text-[13px] text-ink-3">Classeur Excel (.xlsx) à la structure du tableau de l'AFI, ou CSV (ligne d'en-têtes reprenant les titres des colonnes). 20 Mo au plus.</span>
        <input ref={entree} id={`fichier-${code}`} type="file" accept=".xlsx,.xlsm,.csv" className="sr-only"
          onChange={(e) => { const f = e.target.files?.[0]; if (f) analyser(f); e.target.value = ""; }} />
      </label>
      {encours && <p className="text-[13.5px] text-ink-3">Lecture et comparaison en cours…</p>}
      {err && <p role="alert" className="rounded-md bg-stamp-soft px-3 py-2 text-[13.5px] text-stamp">{err}</p>}

      {apercu && (
        <div className="carte overflow-hidden">
          <div className="border-b border-line p-4">
            <h2 className="text-[16px] font-bold text-ink">Aperçu avant remplacement</h2>
            <p className="text-[13px] text-ink-3">{apercu.nom_fichier} · {apercu.format.toUpperCase()} · comparé à la version active {apercu.version_active ? `v${apercu.version_active}` : "(aucune)"}</p>
            {apercu.identique && <p className="mt-2 rounded-md bg-saffron-soft px-3 py-1.5 text-[13px] text-saffron">Ce fichier est identique à celui de la version active.</p>}
          </div>
          <div className="grid gap-px bg-line sm:grid-cols-4">
            {(m ? [["Marchés", `${m.marches_avant} → ${m.marches_apres}`], ["Ajoutés", m.ajoutes.length], ["Retirés", m.retires.length], ["Modifiés", m.modifies.length]]
              : [["Lignes", `${l.lignes_avant} → ${l.lignes_apres}`], ["Ajoutées", l.lignes_ajoutees], ["Retirées", l.lignes_retirees], ["Cellules modifiées", l.cellules_modifiees]]
            ).map(([k, v]: any) => (
              <div key={k} className="bg-panel p-3"><p className="text-[12px] text-ink-3">{k}</p><p className="text-[20px] font-bold tnum">{v}</p></div>
            ))}
          </div>
          <div className="space-y-4 p-4 text-[13.5px]">
            <p className="text-ink-2">Au niveau des cellules : {l.lignes_ajoutees} ligne(s) ajoutée(s), {l.lignes_retirees} retirée(s), {l.lignes_modifiees} modifiée(s) ({l.cellules_modifiees} cellule(s)).</p>
            {m && m.ajoutes.length > 0 && <p><span className="font-medium text-olive">Nouveaux marchés :</span> <span className="tnum">{m.ajoutes.join(", ")}</span></p>}
            {m && m.retires.length > 0 && <p className="text-stamp"><span className="font-medium">Marchés retirés :</span> <span className="tnum">{m.retires.join(", ")}</span> — leurs fiches disparaîtront de la plateforme.</p>}
            {m && m.modifies.length > 0 && (
              <details open={m.modifies.length <= 5}>
                <summary className="cursor-pointer font-medium text-ink">Changements par marché ({m.modifies.length})</summary>
                <div className="mt-2 max-h-80 overflow-auto rounded-md border border-line">
                  <table className="w-full text-[13px]">
                    <thead className="sticky top-0 bg-paper text-start text-[12px] text-ink-2"><tr><th className="px-2 py-1.5 text-start">Marché</th><th className="px-2 py-1.5 text-start">Champ</th><th className="px-2 py-1.5 text-start">Avant</th><th className="px-2 py-1.5 text-start">Après</th></tr></thead>
                    <tbody>{m.modifies.flatMap((x: any) => x.changements.map((c: any, i: number) => (
                      <tr key={x.reference + c.champ} className="border-t border-line">
                        <td className="px-2 py-1 font-medium tnum">{i === 0 ? x.reference : ""}</td><td className="px-2 py-1 text-ink-2">{c.champ}</td>
                        <td className="px-2 py-1 text-stamp line-through decoration-stamp/40" dir="auto">{String(c.avant ?? "—")}</td>
                        <td className="px-2 py-1 text-olive" dir="auto">{String(c.apres ?? "—")}</td>
                      </tr>)))}</tbody>
                  </table>
                </div>
              </details>
            )}
            {apercu.etapes_saisies_orphelines?.length > 0 && (
              <p className="rounded-md bg-saffron-soft px-3 py-2 text-saffron">{apercu.etapes_saisies_orphelines.length} étape(s) saisie(s) dans Rafik concernent des marchés absents du nouveau fichier : elles ne seront plus rattachées.</p>
            )}
            {apercu.avertissements.length > 0 && (
              <details><summary className="cursor-pointer font-medium text-saffron">Avertissements ({apercu.avertissements.length})</summary>
                <ul className="mt-1 list-disc space-y-0.5 ps-5 text-ink-2">{apercu.avertissements.map((a: string, i: number) => <li key={i}>{a}</li>)}</ul></details>
            )}
            <label className="block font-medium text-ink-2">Commentaire (journal)
              <input id="import-commentaire" value={commentaire} onChange={(e) => setCommentaire(e.target.value)} maxLength={500}
                placeholder="ex. Mise à jour du tableau au 30/11 transmise par le service des marchés" className="mt-1 w-full rounded-md border border-line-2 px-2.5 py-1.5 font-normal" />
            </label>
            <div className="flex flex-wrap gap-2">
              <Bouton onClick={appliquer} disabled={encours}>Remplacer et synchroniser la plateforme</Bouton>
              <Bouton ton="contour" onClick={() => { setApercu(null); setFichier(null); }}>Annuler</Bouton>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Lignes({ code, version, apres }: { code: string; version: number; apres: () => void }) {
  const { d, err, recharger } = useAdmin<any>(`/api/admin/jeux/${code}/lignes`, version);
  const [feuille, setFeuille] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [edition, setEdition] = useState<{ ligne: number | null; valeurs: Record<string, any> } | null>(null);
  const f = d ? d.feuilles.find((x: any) => x.code === (feuille ?? d.feuilles[0].code)) : null;
  const lignes = useMemo(() => !d || !f ? [] : (d.lignes[f.code] ?? []).filter((l: any) =>
    !q || Object.values(l.valeurs).some((v) => String(v).toLowerCase().includes(q.toLowerCase()))), [d, f, q]);
  if (err) return <p role="alert" className="text-stamp">{err}</p>;
  if (!d || !f) return <p className="text-ink-3">Chargement…</p>;
  const cles = f.colonnes.filter((c: any) => !c.doublon).slice(0, code === "suivi" ? 5 : 4);
  const val = (l: any, c: any) => c.lettres.map((x: string) => l.valeurs[x]).filter((x: any) => x != null && x !== "").join(" · ");
  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_460px]">
      <div className="carte overflow-hidden">
        <div className="flex flex-wrap items-center gap-2 border-b border-line p-3">
          {d.feuilles.length > 1 && (
            <div className="flex overflow-hidden rounded-md border border-line-2">
              {d.feuilles.map((x: any) => <button key={x.code} onClick={() => { setFeuille(x.code); setEdition(null); }} aria-pressed={f.code === x.code}
                className={`px-2.5 py-1 text-[13px] ${f.code === x.code ? "bg-afi text-white" : "text-ink-2"}`}><span className="ar">{x.nom}</span></button>)}
            </div>
          )}
          <label className="flex flex-1 items-center gap-2 rounded-md border border-line-2 px-2.5 py-1.5"><Search size={15} className="text-ink-3" />
            <input value={q} onChange={(e) => setQ(e.target.value)} dir="auto" placeholder="Chercher une valeur" aria-label="Chercher" className="w-full bg-transparent text-[14px] outline-none" /></label>
          <Bouton ton="contour" onClick={() => setEdition({ ligne: null, valeurs: {} })}><Plus size={15} /> Ajouter une ligne</Bouton>
        </div>
        <div className="max-h-[65vh] overflow-auto">
          <table className="w-full text-[13px]">
            <thead className="sticky top-0 bg-afi text-white"><tr>
              <th className="px-2 py-1.5 text-start font-semibold">Ligne</th>
              {cles.map((c: any) => <th key={c.cle} className="px-2 py-1.5 text-start font-semibold"><span className={/[؀-ۿ]/.test(c.titre) ? "ar" : ""}>{c.titre}</span></th>)}
            </tr></thead>
            <tbody>
              {lignes.map((l: any) => (
                <tr key={l.ligne} onClick={() => setEdition({ ligne: l.ligne, valeurs: { ...l.valeurs } })}
                  className={`cursor-pointer border-t border-line hover:bg-steel-soft/60 ${edition?.ligne === l.ligne ? "bg-steel-soft" : ""}`}>
                  <td className="px-2 py-1.5 text-ink-3 tnum">{l.ligne}</td>
                  {cles.map((c: any) => <td key={c.cle} className="max-w-xs px-2 py-1.5"><span dir="auto" className="line-clamp-2">{val(l, c) || <span className="text-line-2">—</span>}</span></td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="border-t border-line p-2 text-[12px] text-ink-3">{lignes.length} ligne(s) · numéros de ligne du classeur d'origine</p>
      </div>
      {edition ? <FormulaireLigne code={code} f={f} edition={edition} fermer={() => setEdition(null)} apres={() => { setEdition(null); recharger(); apres(); }} />
        : <div className="carte p-4 text-[13.5px] text-ink-3">Choisissez une ligne pour la corriger, ou ajoutez-en une. Chaque enregistrement crée une nouvelle version et met à jour la plateforme.</div>}
    </div>
  );
}

function FormulaireLigne({ code, f, edition, fermer, apres }: { code: string; f: any; edition: { ligne: number | null; valeurs: Record<string, any> }; fermer: () => void; apres: () => void }) {
  const [v, setV] = useState<Record<string, any>>(edition.valeurs);
  const [commentaire, setCommentaire] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [confirmerSuppr, setConfirmerSuppr] = useState(false);
  useEffect(() => { setV(edition.valeurs); setConfirmerSuppr(false); setErr(null); }, [edition]);
  const lettres: string[] = f.colonnes.flatMap((c: any) => c.lettres);
  const modifiees = lettres.filter((x) => String(v[x] ?? "") !== String(edition.valeurs[x] ?? ""));
  const estDate = (c: any) => /date|J60|J90|J120|Limite/i.test(c.titre) || (c.groupe ?? "").includes("التاريخ");
  const dateInvalide = (c: any, x: any) => estDate(c) && !(c.groupe ?? "").includes("التاريخ") && x && !/^\d{1,2}\/\d{1,2}\/\d{4}( \d{1,2}:\d{2})?$/.test(String(x).trim()) && !/^[/#]|غير مبرمج|الأيام/.test(String(x));
  async function enregistrer() {
    setErr(null);
    try {
      const valeurs = Object.fromEntries(modifiees.map((x) => [x, v[x] === "" ? null : v[x]]));
      if (edition.ligne == null) await apiAdmin.post(`/api/admin/jeux/${code}/lignes`, { feuille: f.code, valeurs, commentaire: commentaire || null });
      else await apiAdmin.patch(`/api/admin/jeux/${code}/lignes/${edition.ligne}`, { feuille: f.code, valeurs, commentaire: commentaire || null });
      apres();
    } catch (e: any) { setErr(e.message); }
  }
  async function supprimer() {
    try { await apiAdmin.supprimer(`/api/admin/jeux/${code}/lignes/${edition.ligne}?feuille=${f.code}`); apres(); }
    catch (e: any) { setErr(e.message); }
  }
  let groupe: string | null = "#";
  return (
    <form onSubmit={(e) => { e.preventDefault(); enregistrer(); }} className="carte flex max-h-[80vh] flex-col overflow-hidden">
      <div className="flex items-center justify-between border-b border-line p-3">
        <h2 className="font-bold text-ink">{edition.ligne == null ? "Nouvelle ligne" : `Ligne ${edition.ligne}`}</h2>
        <button type="button" onClick={fermer} aria-label="Fermer"><X size={18} className="text-ink-3" /></button>
      </div>
      <div className="flex-1 space-y-2 overflow-y-auto p-3">
        {f.colonnes.map((c: any) => {
          const entete = c.groupe !== groupe ? <p key={`g-${c.cle}`} className="pt-2 text-[12px] font-bold uppercase tracking-wide text-afi">{c.groupe ?? "—"}</p> : null;
          groupe = c.groupe;
          return (
            <div key={c.cle}>
              {entete}
              {c.lettres.map((x: string, i: number) => (
                <label key={x} className="mt-1 block text-[12.5px] text-ink-2">
                  <span className={/[؀-ۿ]/.test(c.titre) ? "ar" : ""}>{c.titre}</span>{c.lettres.length > 1 ? ` (${i + 1})` : ""} <span className="text-ink-3">· col. {x}</span>
                  {/Objet|الموضوع|Progression|Observation/i.test(c.titre)
                    ? <textarea id={`c-${x}`} value={v[x] ?? ""} onChange={(e) => setV({ ...v, [x]: e.target.value })} rows={2} dir="auto"
                        className={`mt-0.5 w-full rounded border px-2 py-1 text-[13.5px] ${modifiees.includes(x) ? "border-saffron bg-saffron-soft/40" : "border-line-2"}`} />
                    : <input id={`c-${x}`} value={v[x] ?? ""} onChange={(e) => setV({ ...v, [x]: e.target.value })} dir="auto"
                        placeholder={estDate(c) && !(c.groupe ?? "").includes("التاريخ") ? "jj/mm/aaaa" : undefined}
                        className={`mt-0.5 w-full rounded border px-2 py-1 text-[13.5px] tnum ${dateInvalide(c, v[x]) ? "border-stamp" : modifiees.includes(x) ? "border-saffron bg-saffron-soft/40" : "border-line-2"}`} />}
                  {dateInvalide(c, v[x]) && <span className="text-[11.5px] text-stamp">Date attendue au format jj/mm/aaaa (ou jj/mm/aaaa hh:mm)</span>}
                </label>
              ))}
            </div>
          );
        })}
      </div>
      <div className="space-y-2 border-t border-line p-3">
        <input id="ligne-commentaire" value={commentaire} onChange={(e) => setCommentaire(e.target.value)} maxLength={500} placeholder="Commentaire (journal), ex. correction de la date de signature"
          className="w-full rounded-md border border-line-2 px-2.5 py-1.5 text-[13.5px]" />
        {err && <p role="alert" className="text-[13px] text-stamp">{err}</p>}
        <div className="flex flex-wrap items-center gap-2">
          <Bouton type="submit" disabled={!modifiees.length}>{edition.ligne == null ? "Ajouter" : `Enregistrer (${modifiees.length})`}</Bouton>
          <Bouton ton="contour" onClick={fermer}>Annuler</Bouton>
          {edition.ligne != null && (confirmerSuppr
            ? <span className="ms-auto flex items-center gap-2 text-[13px]">Supprimer la ligne {edition.ligne} ? <Bouton ton="danger" onClick={supprimer}>Oui, supprimer</Bouton><Bouton ton="discret" onClick={() => setConfirmerSuppr(false)}>Non</Bouton></span>
            : <span className="ms-auto"><Bouton ton="danger" onClick={() => setConfirmerSuppr(true)}><Trash2 size={14} /> Supprimer</Bouton></span>)}
        </div>
      </div>
    </form>
  );
}

function Historique({ code, version, apres }: { code: string; version: number; apres: () => void }) {
  const { d, err, recharger } = useAdmin<any[]>(`/api/admin/jeux/${code}/historique`, version);
  const [confirmer, setConfirmer] = useState<number | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const { langue } = useApp();
  if (err) return <p role="alert" className="text-stamp">{err}</p>;
  if (!d) return <p className="text-ink-3">Chargement…</p>;
  async function restaurer(v: number) {
    try { const r = await apiAdmin.post(`/api/admin/jeux/${code}/restaurer/${v}`); setMsg(`Version v${v} restaurée : nouvelle version active v${r.version.version}.`); setConfirmer(null); recharger(); apres(); }
    catch (e: any) { setMsg(e.message); }
  }
  return (
    <div className="carte overflow-hidden">
      {msg && <p role="status" className="border-b border-line bg-olive-soft px-4 py-2 text-[13.5px] text-olive">{msg}</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-[13.5px]">
          <thead className="bg-paper text-[12px] text-ink-2"><tr>
            {["Version", "Origine", "Date", "Par", "Fichier / commentaire", "Lignes", ""].map((h) => <th key={h} className="px-3 py-2 text-start font-medium">{h}</th>)}
          </tr></thead>
          <tbody>
            {d.map((v) => {
              const o = ORIGINES[v.origine] ?? [v.origine, v.origine, "bg-paper"];
              return (
                <tr key={v.id} className={`border-t border-line ${v.actif ? "bg-olive-soft/40" : ""}`}>
                  <td className="px-3 py-2 font-semibold tnum">v{v.version} {v.actif && <span className="ms-1 rounded bg-olive px-1.5 py-px text-[11px] font-medium text-white">active</span>}</td>
                  <td className="px-3 py-2"><span className={`rounded px-1.5 py-px text-[12px] ${o[2]}`}>{langue === "ar" ? o[1] : o[0]}</span></td>
                  <td className="px-3 py-2 tnum">{fmtDate(v.cree_le)}</td>
                  <td className="px-3 py-2">{v.cree_par}</td>
                  <td className="max-w-md px-3 py-2"><p className="truncate" dir="auto" title={v.nom_fichier}>{v.nom_fichier ?? "—"}</p>{v.commentaire && <p className="text-[12.5px] text-ink-3" dir="auto">{v.commentaire}</p>}</td>
                  <td className="px-3 py-2 tnum">{v.lignes}</td>
                  <td className="px-3 py-2">
                    <div className="flex flex-wrap justify-end gap-1">
                      <Bouton ton="discret" onClick={() => apiAdmin.telecharger(`/api/admin/jeux/${code}/export?format=xlsx&version=${v.version}`).catch((e) => setMsg(e.message))}><Download size={14} /> Excel</Bouton>
                      {!v.actif && (confirmer === v.version
                        ? <><Bouton ton="danger" onClick={() => restaurer(v.version)}>Confirmer</Bouton><Bouton ton="discret" onClick={() => setConfirmer(null)}>Annuler</Bouton></>
                        : <Bouton ton="contour" onClick={() => setConfirmer(v.version)}><RotateCcw size={14} /> Restaurer</Bouton>)}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="border-t border-line p-3 text-[12.5px] text-ink-3">Restaurer crée une nouvelle version, copie de la version choisie : l'historique n'est jamais réécrit.</p>
    </div>
  );
}

function JournalAdmin() {
  const { d, err } = useAdmin<any[]>("/api/admin/journal");
  if (err) return <p role="alert" className="text-stamp">{err}</p>;
  if (!d) return <p className="text-ink-3">Chargement…</p>;
  return (
    <div className="space-y-3">
      <h1 className="flex items-center gap-2 text-[22px] font-bold text-ink"><ScrollText size={20} /> Journal : données et accès</h1>
      <ul className="carte divide-y divide-line">
        {d.length === 0 && <li className="p-4 text-ink-3">Aucune modification enregistrée.</li>}
        {d.map((j) => {
          const s = j.details?.synchronisation ?? {};
          return (
            <li key={j.id} className="p-3 text-[13.5px]">
              <div className="flex flex-wrap items-baseline gap-x-3">
                <span className="font-semibold text-ink">{j.objet}</span>
                <span className="rounded bg-paper px-1.5 text-[12px] text-ink-2">{ORIGINES[j.action.replace("donnees_", "")]?.[0] ?? j.action}</span>
                <span className="text-ink-3 tnum">{fmtDate(j.horodatage)}</span>
                <span className="text-ink-2">{j.details?.par}</span>
              </div>
              {j.details?.commentaire && <p className="mt-0.5 text-ink-2" dir="auto">{j.details.commentaire}</p>}
              {s.marches != null && <p className="mt-0.5 text-[12.5px] text-ink-3">Synchronisation : {s.marches} marchés, {s.lots} lots, {s.etapes_saisies_conservees} étape(s) saisie(s) conservée(s).</p>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
