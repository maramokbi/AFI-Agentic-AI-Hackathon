import { useEffect, useState, type ReactNode } from "react";
import { api, ErreurApi } from "./api";
import { useApp } from "./contexte";
import { CATEGORIES, STATUTS } from "./format";

/** Charge une ressource de l'API ; se recharge quand le rôle change ou après une action (version). */
export function useDonnees<T>(chemin: string | null) {
  const { version } = useApp();
  const [donnees, setDonnees] = useState<T | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!chemin) return;
    let actif = true;
    setErreur(null);
    api.get<T>(chemin).then((d) => actif && setDonnees(d)).catch((e: ErreurApi) => actif && setErreur(
      e instanceof ErreurApi ? e.message : "Le serveur Rafik ne répond pas. Vérifiez qu'il est lancé (port 8010)."));
    return () => { actif = false; };
  }, [chemin, version, n]);
  return { donnees, erreur, recharger: () => setN((x) => x + 1) };
}

/** Chargement (squelette animé) ou erreur (message + bouton « Réessayer »). */
export function Etat({ erreur, children, reessayer }: { erreur: string | null; children?: ReactNode; reessayer?: () => void }) {
  const { t, langue } = useApp();
  if (erreur) return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg border border-stamp/30 bg-stamp-soft px-4 py-3 text-stamp">
      <span className="flex-1">{erreur}</span>
      <button type="button" onClick={reessayer ?? (() => window.location.reload())}
        className="rounded-md border border-stamp/40 bg-panel px-3 py-1 text-[13px] font-medium hover:bg-stamp-soft">
        {langue === "ar" ? "إعادة المحاولة" : "Réessayer"}
      </button>
    </div>
  );
  return (
    <div aria-busy="true" aria-label={t("chargement")} className="space-y-3 py-2">
      {children ? <p className="text-ink-3">{children}</p> : null}
      <div className="grid gap-3 sm:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="squelette h-24 rounded-xl" />)}</div>
      <div className="squelette h-48 rounded-xl" />
    </div>
  );
}

/** État vide : une icône, une phrase, éventuellement une action. */
export function Vide({ titre, texte, action }: { titre: string; texte?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-1.5 rounded-xl border border-dashed border-line-2 px-6 py-8 text-center">
      <span className="flex h-10 w-10 items-center justify-center rounded-full bg-olive-soft text-olive" aria-hidden>✓</span>
      <p className="font-medium text-ink">{titre}</p>
      {texte && <p className="max-w-md text-[13.5px] text-ink-3">{texte}</p>}
      {action}
    </div>
  );
}

export function Categorie({ code }: { code: string }) {
  const { langue } = useApp();
  const c = CATEGORIES[code] ?? { fr: code, ar: code, classe: "text-ink-2 bg-paper" };
  return <span className={`inline-block rounded-sm px-1.5 py-px text-[12px] font-medium ${c.classe}`}>{c[langue]}</span>;
}

export function Statut({ code, jours }: { code: string; jours?: string }) {
  const { langue } = useApp();
  const s = STATUTS[code] ?? { fr: code, ar: code, classe: "text-ink-2 bg-paper", barre: "" };
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-px text-[12px] font-medium tnum ${s.classe}`}>
      {s[langue]}{jours ? <span className="font-normal opacity-80">({jours})</span> : null}
    </span>
  );
}

export function Simule() {
  const { t } = useApp();
  return (
    <span title="Donnée simulée pour la démonstration : ne provient pas de l'AFI"
      className="simule-hachures inline-block rounded-sm border border-violet/40 px-1.5 py-px text-[11.5px] font-semibold tracking-wide text-violet">
      {t("simule")}
    </span>
  );
}

/** Citation au format « tampon » : cliquer ouvre l'article dans le lecteur. */
export function Tampon({ libelle, numero, date, texte, ton = "steel" }:
  { libelle: string; numero?: number; date?: string; texte?: string; ton?: "steel" | "olive" | "umber" | "violet" | "ink" }) {
  const { ouvrirArticle } = useApp();
  const couleur = { steel: "text-steel", olive: "text-olive", umber: "text-umber", violet: "text-violet", ink: "text-ink-2" }[ton];
  if (numero) {
    return (
      <button type="button" onClick={() => ouvrirArticle(numero, date, texte)}
        className={`tampon ${couleur} cursor-pointer align-baseline hover:bg-steel-soft`} title="Lire l'article">
        {libelle}
      </button>
    );
  }
  return <span className={`tampon ${couleur} align-baseline`}>{libelle}</span>;
}

export function Titre({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-3 flex flex-wrap items-end justify-between gap-2 border-b border-line pb-2">
      <h2 className="text-[17px] font-semibold text-ink">{children}</h2>
      {aside}
    </div>
  );
}

export function Bouton({ children, onClick, type = "button", ton = "plein", disabled, title }:
  { children: ReactNode; onClick?: () => void; type?: "button" | "submit"; ton?: "plein" | "contour" | "danger";
    disabled?: boolean; title?: string }) {
  const c = ton === "plein" ? "bg-ink text-white hover:bg-steel" : ton === "danger"
    ? "border border-stamp text-stamp hover:bg-stamp-soft" : "border border-line-2 text-ink hover:border-ink";
  return (
    <button type={type} onClick={onClick} disabled={disabled} title={title}
      className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[14px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${c}`}>
      {children}
    </button>
  );
}

/** Extrait le numéro d'article d'une référence « Art. 72 — Décret 2014-1039 ». */
export const numeroArticle = (s?: string | null) => {
  const m = (s || "").match(/Art\.?\s*(\d{1,3})/);
  return m ? Number(m[1]) : undefined;
};
