import { FilePlus2, Lock, MessageSquareText } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { refUrl, type Echeance } from "../api";
import { useApp } from "../contexte";
import { dateCourte, jours, STATUTS } from "../format";
import { Categorie, numeroArticle, Simule, Statut, Tampon } from "../ui";

/** Une échéance : barre de couleur selon l'urgence, catégorie, source citée, détail du calcul dépliable. */
export function EcheanceLigne({ e, avecMarche = false, actions = false }: { e: Echeance; avecMarche?: boolean; actions?: boolean }) {
  const { t, langue, role, poserQuestion } = useApp();
  const nav = useNavigate();
  const [ouvert, setOuvert] = useState(false);
  const barre = STATUTS[e.statut]?.barre ?? "bg-line-2";
  const inactif = !e.regle.actif;
  const n = e.regle.article ?? numeroArticle(e.regle.source);
  return (
    <li className={`relative border-b border-line py-3 ps-4 last:border-b-0 ${e.simule ? "simule-hachures" : ""}`}>
      <span className={`absolute inset-y-3 start-0 w-1 rounded-full ${barre}`} aria-hidden />
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
        <div className="min-w-0 flex-1">
          <p className={`font-medium ${inactif ? "text-ink-3" : "text-ink"}`}>
            {inactif && <Lock size={13} className="me-1 inline align-[-1px]" />}
            {langue === "ar" && e.regle.intitule_ar ? e.regle.intitule_ar : e.regle.intitule}
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[13px] text-ink-2">
            {avecMarche && (
              <Link to={`/marches/${refUrl(e.marche)}`} className="font-medium text-ink underline-offset-2 hover:underline">
                {e.marche}
              </Link>
            )}
            {e.simule && <Simule />}
            <Categorie code={e.regle.categorie} />
            {n && e.regle.texte === "D2014-1039"
              ? <Tampon libelle={`Art. ${n}`} numero={n} />
              : <span className="text-ink-3">{e.regle.source}</span>}
          </div>
        </div>
        <div className="text-end">
          <p className="font-medium tnum">{dateCourte(e.date)}</p>
          <Statut code={e.statut} jours={["depasse", "echeance", "rappel", "a_venir"].includes(e.statut) ? jours(e.jours_restants, langue) : undefined} />
        </div>
      </div>
      <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12.5px]">
        <button onClick={() => setOuvert(!ouvert)} aria-expanded={ouvert} className="text-steel hover:underline">
          {ouvert ? t("masquer_calcul") : t("voir_calcul")}
        </button>
        {actions && role === "agent_marches" && e.regle.cloture && !inactif && (
          <button onClick={() => nav(`/marches/${refUrl(e.marche)}?etape=${e.regle.cloture}`)}
            className="inline-flex items-center gap-1 text-olive hover:underline"><FilePlus2 size={13} /> {t("enregistrer_etape")}</button>
        )}
        {actions && (
          <button onClick={() => poserQuestion(`Sur le marché ${e.marche}, l'échéance « ${e.regle.intitule} » est au ${dateCourte(e.date)}. Que dois-je faire et sur quelle base ?`)}
            className="inline-flex items-center gap-1 text-steel hover:underline"><MessageSquareText size={13} /> {t("demander")}</button>
        )}
      </div>
      {ouvert && (
        <div className="mt-1.5 rounded-md bg-paper px-3 py-2 text-[13px] text-ink-2">
          <ol className="list-decimal space-y-0.5 ps-5 tnum">{e.calcul.map((l, i) => <li key={i}>{l}</li>)}</ol>
          <p className="mt-1.5 text-ink-3">{t("source")} : {e.regle.source}</p>
          {e.regle.note && <p className="mt-1 text-ink-3">{e.regle.note}</p>}
        </div>
      )}
    </li>
  );
}
