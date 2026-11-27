import { Lock } from "lucide-react";
import { useState } from "react";
import { api, type Regle } from "../api";
import { useApp } from "../contexte";
import { dateCourte } from "../format";
import { Bouton, Categorie, Etat, Simule, Tampon, Titre, useDonnees } from "../ui";

const PHASES: Record<string, string> = { publicite: "Publicité", ouverture: "Ouverture des offres", evaluation: "Évaluation",
  controle: "Contrôle", attribution: "Attribution", execution: "Exécution", paiement: "Paiements", cloture: "Clôture" };
const VALIDATION: Record<string, [string, string]> = {
  valide: ["Validée", "text-olive"], en_attente_note: ["En attente de la note", "text-saffron"],
  a_verifier: ["À vérifier", "text-saffron"], bloque_conflit: ["Bloquée : contradiction", "text-stamp"],
};

export function Regles() {
  const { role, langue, rafraichir } = useApp();
  const { donnees, erreur, recharger } = useDonnees<{ regles: Regle[]; conflits: any[] }>("/api/regles");
  const { donnees: textes } = useDonnees<any[]>("/api/textes");
  const [message, setMessage] = useState<{ ton: "ok" | "ko"; texte: string } | null>(null);
  const admin = role === "admin_juridique";
  if (!donnees) return <Etat erreur={erreur} />;

  async function action(f: () => Promise<any>, ok: string) {
    setMessage(null);
    try { await f(); setMessage({ ton: "ok", texte: ok }); }
    catch (e: any) { setMessage({ ton: "ko", texte: e.message }); }
    recharger(); rafraichir();
  }
  const notes = (textes ?? []).filter((x) => x.statut_validation !== "valide");
  const parPhase = Object.keys(PHASES).map((p) => [p, donnees.regles.filter((r) => r.phase === p)] as const).filter(([, rs]) => rs.length);

  return (
    <div className="space-y-10">
      <div>
        <h1 className="text-[24px] font-semibold">{langue === "ar" ? "القواعد والآجال" : "Règles et délais"}</h1>
        <p className="mt-1 max-w-3xl text-[14px] text-ink-2">
          Référentiel unique des délais : réglementaires (décret), internes AFI (notes de la Direction générale), contractuels
          (cahier des charges du marché). Une règle interne ne s'applique qu'après validation de sa note ; une note qui contredit
          le décret est bloquée.
        </p>
      </div>
      {message && <p role="status" className={`border-s-4 px-4 py-3 text-[14px] ${message.ton === "ok" ? "border-olive bg-olive-soft text-olive" : "border-stamp bg-stamp-soft text-stamp"}`}>{message.texte}</p>}

      {(admin || notes.length > 0) && (
        <section>
          <Titre>Notes internes à valider</Titre>
          {!admin ? <p className="text-ink-3">Visible et validable par l'administrateur juridique uniquement.</p>
            : notes.length === 0 ? <p className="text-ink-3">Aucune note en attente.</p> : (
              <ul className="space-y-3">
                {notes.map((n) => (
                  <li key={n.code} className="simule-hachures rounded-md border border-line p-4">
                    <div className="flex flex-wrap items-center gap-2"><span className="font-medium">{n.titre}</span>{n.simule && <Simule />}</div>
                    <p className="text-[13px] text-ink-3 tnum">{n.organisme}, {dateCourte(n.date_publication)}</p>
                    <div className="mt-3 flex gap-2">
                      <Bouton onClick={() => action(() => api.post(`/api/textes/${n.code}/valider`, { justification: "Validation par l'administrateur juridique (démonstration)" }),
                        "Note validée : la règle qu'elle fonde est active et les échéances sont recalculées.")}>
                        Valider la note et activer sa règle
                      </Bouton>
                    </div>
                  </li>
                ))}
              </ul>
            )}
        </section>
      )}

      {donnees.conflits.length > 0 && (
        <section>
          <Titre>Contradictions détectées</Titre>
          <ul className="space-y-3">
            {donnees.conflits.map((c, i) => (
              <li key={i} className="border-s-4 border-stamp bg-stamp-soft/60 px-4 py-3 text-[14px]">
                <p><span className="font-medium">{c.source}</span> : {c.duree} à compter de « {c.declencheur} »</p>
                <p>contredit <span className="font-medium">{c.source_superieure}</span> : {c.duree_superieure} à compter de « {c.declencheur_superieur} ».</p>
                <p className="mt-1 text-ink-2">Le texte réglementaire prévaut. Statut de la note : {VALIDATION[c.statut]?.[0] ?? c.statut}. Une validation humaine est nécessaire pour corriger ou retirer la note.</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {parPhase.map(([phase, rs]) => (
        <section key={phase}>
          <Titre>{PHASES[phase]}</Titre>
          <ul className="divide-y divide-line">
            {rs.map((r) => <LigneRegle key={r.code} r={r} admin={admin} action={action} />)}
          </ul>
        </section>
      ))}
    </div>
  );
}

function LigneRegle({ r, admin, action }: { r: Regle; admin: boolean; action: (f: () => Promise<any>, ok: string) => void }) {
  const [just, setJust] = useState("");
  const [val, cls] = VALIDATION[r.statut_validation] ?? [r.statut_validation, "text-ink-2"];
  const sansDuree = r.duree === 0 && r.code !== "DELAI_EXECUTION";
  const duree = sansDuree ? "aucune durée fixée par le texte"
    : r.sens === "avant" ? `${r.duree} ${r.unite === "ouvrables" ? "jours ouvrables" : "jours"} avant`
    : r.sens === "min" ? `au moins ${r.duree} jours` : r.duree ? `${r.duree} ${r.unite === "ouvrables" ? "jours ouvrables" : "jours"}` : "durée du marché";
  return (
    <li className={`py-3 ${r.simule ? "simule-hachures" : ""}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <p className={`font-medium ${r.actif ? "" : "text-ink-3"}`}>{!r.actif && <Lock size={13} className="me-1 inline align-[-1px]" />}{r.intitule}</p>
          {r.intitule_ar && <p dir="rtl" lang="ar" className="ar text-[14px] text-ink-2">{r.intitule_ar}</p>}
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[13px]">
            <Categorie code={r.categorie} />
            {r.simule && <Simule />}
            {r.article && r.categorie === "reglementaire" ? <Tampon libelle={`Art. ${r.article}`} numero={r.article} /> : <span className="text-ink-3">{r.source}</span>}
            <span className="text-ink-2 tnum">{duree}</span>
          </div>
          {r.note && <p className="mt-1 max-w-3xl text-[12.5px] text-ink-3">{r.note}</p>}
        </div>
        <div className="text-end text-[13px]">
          <p className={`font-medium ${cls}`}>{val}</p>
          <p className="text-ink-3">{sansDuree ? "Information" : r.actif ? "Active" : "Inactive"}</p>
          {admin && !sansDuree && r.statut_validation !== "en_attente_note" && r.statut_validation !== "bloque_conflit" && (
            <div className="mt-2 flex flex-col items-end gap-1.5">
              {r.statut_validation === "a_verifier" && !r.actif && (
                <input value={just} onChange={(e) => setJust(e.target.value)} placeholder="Texte qui fonde la règle"
                  className="w-56 rounded border border-line-2 px-2 py-1 text-[12.5px]" />
              )}
              <Bouton ton="contour" onClick={() => action(
                () => api.post(`/api/regles/${r.code}/${r.actif ? "desactiver" : "activer"}`, { justification: just || null }),
                r.actif ? "Règle désactivée." : "Règle activée.")}>
                {r.actif ? "Désactiver" : "Activer"}
              </Bouton>
            </div>
          )}
        </div>
      </div>
    </li>
  );
}
