// Petits outils communs : Imprimer, Exporter vers Excel (vue affichée : filtres, tri, sélection), barre de chargement.
import { FileSpreadsheet, Loader2, Printer } from "lucide-react";
import { useEffect, useState } from "react";
import { telecharger, type EtatChargement, suivreChargement } from "../api";
import { useApp } from "../contexte";
import { ouvrirImpression } from "./Impression";

/** Ouvre l'aperçu d'impression (orientation, en-tête AFI, graphiques, encre, note) ; voir Impression.tsx. */
export function BoutonImprimer({ titre }: { titre?: string }) {
  const { langue } = useApp();
  return (
    <button type="button" onClick={() => ouvrirImpression(titre)}
      className="no-print inline-flex items-center gap-1.5 rounded-lg border border-line-2 bg-panel px-2.5 py-1.5 text-[13px] font-medium text-ink-2 shadow-[var(--shadow-doux)] transition-colors hover:border-afi-2 hover:text-afi"
      title={langue === "ar" ? "طباعة أو PDF" : "Imprimer ou enregistrer en PDF"}>
      <Printer size={15} /> {langue === "ar" ? "طباعة" : "Imprimer"}
    </button>
  );
}

/** Exporte vers Excel les lignes passées (déjà filtrées, triées, sélectionnées par la page). */
export function BoutonExcel({ titre, colonnes, lignes, filtre, selection }:
  { titre: string; colonnes: string[]; lignes: () => (string | number | null | undefined)[][]; filtre?: string; selection?: number }) {
  const { langue, notifier } = useApp();
  const [encours, setEncours] = useState(false);
  async function exporter() {
    setEncours(true);
    try {
      const l = lignes();
      await telecharger("/api/export/xlsx", { titre, colonnes, lignes: l.map((x) => x.map((v) => v ?? null)), filtre });
      notifier(langue === "ar" ? `تم تصدير ${l.length} سطر` : `${l.length} ligne(s) exportée(s) vers Excel`);
    } catch (e: any) { notifier(e.message ?? "Export impossible", "erreur"); }
    finally { setEncours(false); }
  }
  return (
    <button type="button" onClick={exporter} disabled={encours}
      className="no-print inline-flex items-center gap-1.5 rounded-lg bg-[#1d7a45] px-2.5 py-1.5 text-[13px] font-medium text-white hover:bg-[#155e35] disabled:opacity-60"
      title={selection ? `Exporter les ${selection} ligne(s) sélectionnée(s)` : "Exporter la vue affichée (filtres et tri conservés)"}>
      {encours ? <Loader2 size={15} className="animate-spin" /> : <FileSpreadsheet size={15} />}
      Excel{selection ? <span className="rounded bg-white/25 px-1 tnum">{selection}</span> : null}
    </button>
  );
}

/** Fine barre en haut de l'écran pendant les chargements (avec pourcentage des requêtes terminées). */
export function BarreChargement() {
  const [e, setE] = useState<EtatChargement>({ en_cours: 0, terminees: 0, total: 0 });
  useEffect(() => suivreChargement(setE), []);
  if (!e.en_cours) return null;
  const p = e.total ? Math.max(12, Math.round((e.terminees / e.total) * 100)) : 30;
  return (
    <div className="no-print fixed inset-x-0 top-0 z-[90] h-[3px] bg-transparent" role="progressbar" aria-label="Chargement" aria-valuenow={p}>
      <div className="h-full bg-ciel transition-[width] duration-300" style={{ width: `${p}%` }} />
    </div>
  );
}

/** Case à cocher de sélection d'une ligne (exports ciblés). */
export function CaseSelection({ coche, onChange, libelle }: { coche: boolean; onChange: (b: boolean) => void; libelle: string }) {
  return <input type="checkbox" checked={coche} onClick={(e) => e.stopPropagation()} onChange={(e) => onChange(e.target.checked)}
    aria-label={libelle} className="no-print h-4 w-4 cursor-pointer accent-afi-2" />;
}
