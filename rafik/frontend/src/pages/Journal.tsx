import { useState } from "react";
import { useApp } from "../contexte";
import { Etat, useDonnees } from "../ui";

const ROLES: Record<string, string> = { agent_marches: "Agent des marchés", dg: "Direction générale", admin_juridique: "Administrateur juridique", systeme: "Système" };
const heure = (h: string) => new Date(h).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" });

export function Journal() {
  const { langue } = useApp();
  const { donnees, erreur } = useDonnees<any>("/api/journal");
  const [onglet, setOnglet] = useState<"echanges" | "actions">("echanges");
  if (!donnees) return <Etat erreur={erreur} />;
  return (
    <div>
      <h1 className="text-[24px] font-semibold">{langue === "ar" ? "السجل" : "Journal"}</h1>
      <p className="mt-1 max-w-3xl text-[14px] text-ink-2">
        Toutes les questions posées à Rafik, les outils utilisés, les sources et le résultat des contrôles ; toutes les
        actions (saisies, validations, contradictions détectées).
      </p>
      <div className="mt-5 flex gap-1 border-b border-line" role="tablist">
        {(["echanges", "actions"] as const).map((o) => (
          <button key={o} role="tab" aria-selected={onglet === o} onClick={() => setOnglet(o)}
            className={`-mb-px border-b-2 px-3 py-2 text-[14px] ${onglet === o ? "border-ink font-medium" : "border-transparent text-ink-2"}`}>
            {o === "echanges" ? `Questions à Rafik (${donnees.echanges.length})` : `Actions (${donnees.actions.length})`}
          </button>
        ))}
      </div>
      {onglet === "echanges" ? (
        <ul className="divide-y divide-line">
          {donnees.echanges.length === 0 && <p className="py-6 text-ink-3">Aucune question pour l'instant.</p>}
          {donnees.echanges.map((e: any) => (
            <li key={e.id} className="py-4">
              <div className="flex flex-wrap items-center gap-2 text-[12.5px] text-ink-3 tnum">
                <span>{heure(e.horodatage)}</span><span>{ROLES[e.role] ?? e.role}</span><span>langue : {e.langue}</span>
                <span>{(e.duree_ms / 1000).toFixed(1)} s</span>
                <span className={e.controles?.mode === "normal" ? "text-olive" : "text-saffron"}>mode : {e.controles?.mode}</span>
                {e.controles?.injection_detectee && <span className="text-stamp">instruction suspecte ignorée</span>}
                {e.signalement && <span className="text-stamp">signalée : {e.signalement}</span>}
              </div>
              <p dir="auto" className="mt-1 font-medium">{e.question}</p>
              <details className="mt-1 text-[13.5px] text-ink-2">
                <summary className="cursor-pointer text-ink-3">Réponse, outils et sources</summary>
                <p dir="auto" className="mt-1 whitespace-pre-wrap">{e.reponse}</p>
                <p className="mt-2 text-ink-3">Outils : {(e.outils ?? []).map((o: any) => o.outil).join(", ") || "aucun"}</p>
                <p className="text-ink-3">Sources : {(e.sources ?? []).map((s: any) => s.reference).join(" ; ") || "aucune"}</p>
                {e.controles?.problemes_initiaux?.length > 0 && <p className="text-saffron">Contrôles avant correction : {e.controles.problemes_initiaux.join(" ; ")}</p>}
              </details>
            </li>
          ))}
        </ul>
      ) : (
        <ul className="divide-y divide-line">
          {donnees.actions.map((a: any) => (
            <li key={a.id} className="flex flex-wrap gap-x-4 py-3 text-[14px]">
              <span className="w-36 text-ink-3 tnum">{heure(a.horodatage)}</span>
              <span className="w-44 text-ink-2">{ROLES[a.role] ?? a.role}</span>
              <span className="font-medium">{a.action.replaceAll("_", " ")}</span>
              <span className="text-ink-2">{a.objet}</span>
              {a.details && <span className="w-full ps-[22rem] text-[12.5px] text-ink-3">{JSON.stringify(a.details)}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
