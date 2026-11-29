// Accueil : l'essentiel du jour. Trois chiffres, la liste « à faire » (regroupée par règle pour éviter les
// répétitions), l'avancement du plan. Les graphiques détaillés sont dans « Analyses ».
import { ArrowRight, CalendarClock, ClipboardCheck, FilePlus2, MessageSquareText, TriangleAlert } from "lucide-react";
import { useMemo } from "react";
import { Link, useNavigate } from "react-router-dom";
import { refUrl, type Echeance } from "../api";
import { OngletsPilotage } from "../composants/Pilotage";
import { useApp } from "../contexte";
import { dateCourte, jours } from "../format";
import { Categorie, Etat, Vide, useDonnees } from "../ui";

function GrandChiffre({ valeur, libelle, detail, ton, I, lien }:
  { valeur: number | string; libelle: string; detail?: string; ton: "alerte" | "attention" | "info"; I: typeof CalendarClock; lien: () => void }) {
  const c = { alerte: ["text-stamp", "bg-stamp-soft"], attention: ["text-orange", "bg-saffron-soft"], info: ["text-afi-2", "bg-steel-soft"] }[ton];
  return (
    <button type="button" onClick={lien} className="carte carte-lien group flex flex-col gap-4 p-6 text-start">
      <span className="flex w-full items-center justify-between">
        <span className={`flex h-12 w-12 items-center justify-center rounded-2xl ${c[1]} ${c[0]}`}><I size={24} /></span>
        <ArrowRight size={18} className="text-ink-3 transition-transform group-hover:translate-x-1 rtl:-scale-x-100" />
      </span>
      <span>
        <span className={`block text-[44px] font-bold leading-none tnum ${valeur ? c[0] : "text-olive"}`}>{valeur}</span>
        <span className="mt-2 block text-[16px] font-semibold text-ink">{libelle}</span>
        {detail && <span className="mt-0.5 block text-[13px] text-ink-3">{detail}</span>}
      </span>
    </button>
  );
}

export function Accueil() {
  const { langue, role, poserQuestion, session } = useApp();
  const nav = useNavigate();
  const ar = langue === "ar";
  const { donnees: alertes, erreur, recharger } = useDonnees<Echeance[]>("/api/alertes?horizon=7");
  const { donnees: tb } = useDonnees<any>("/api/tableau-de-bord");
  const { donnees: plan } = useDonnees<any>("/api/plan");

  const reels = useMemo(() => (alertes ?? []).filter((e) => !e.simule), [alertes]);
  // une ligne par règle : la même échéance sur plusieurs marchés ne se répète pas
  const aFaire = useMemo(() => {
    const m = new Map<string, Echeance[]>();
    for (const e of reels) m.set(e.regle.code + (e.statut === "depasse" ? "!" : ""), [...(m.get(e.regle.code + (e.statut === "depasse" ? "!" : "")) ?? []), e]);
    return [...m.values()].sort((a, b) => (a[0].statut === "depasse" ? 0 : 1) - (b[0].statut === "depasse" ? 0 : 1)
      || (a[0].date ?? "").localeCompare(b[0].date ?? ""));
  }, [reels]);
  if (!alertes || !tb) return <><OngletsPilotage /><Etat erreur={erreur} reessayer={recharger} /></>;

  const retard = reels.filter((e) => e.statut === "depasse").length;
  const semaine = reels.length - retard;
  const points = tb.indicateurs.points_a_verifier.valeur;
  const prenom = session?.utilisateur.nom.split(" ")[0];
  const heure = new Date().getHours();
  const sy = plan?.synthese;

  return (
    <div className="space-y-8">
      <OngletsPilotage />
      <div>
        <h1 className="text-[28px] font-bold tracking-tight text-ink">
          {ar ? `مرحبا ${prenom ?? ""}` : `${heure < 18 ? "Bonjour" : "Bonsoir"} ${prenom ?? ""}`}
        </h1>
        <p className="mt-1 text-[15px] text-ink-3">{ar ? "هذا ما يتطلب انتباهك اليوم." : "Voici ce qui demande votre attention aujourd'hui."}</p>
      </div>

      <div className="grid gap-5 md:grid-cols-3" data-visite="accueil-chiffres">
        <GrandChiffre valeur={retard} ton="alerte" I={TriangleAlert} libelle={ar ? "آجال منقضية" : "Échéances en retard"}
          detail={retard ? (ar ? "يجب معالجتها أولا" : "À traiter en priorité") : (ar ? "لا شيء متأخر" : "Rien en retard")} lien={() => nav("/echeances")} />
        <GrandChiffre valeur={semaine} ton="attention" I={CalendarClock} libelle={ar ? "هذا الأسبوع" : "Cette semaine"}
          detail={ar ? "آجال خلال 7 أيام" : "Échéances dans les 7 jours"} lien={() => nav("/echeances")} />
        <GrandChiffre valeur={points} ton="info" I={ClipboardCheck} libelle={ar ? "نقاط للتثبت" : "Points à vérifier"}
          detail={ar ? "في الملفات" : "Signalés dans les dossiers"} lien={() => nav("/analyses#points")} />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <section className="carte p-6" data-visite="a-faire">
          <div className="mb-4 flex items-baseline justify-between gap-3">
            <h2 className="text-[19px] font-semibold text-ink">{ar ? "للقيام به اليوم" : "À faire aujourd'hui"}</h2>
            <Link to="/echeances" className="text-[13.5px] font-medium text-steel hover:underline">{ar ? "كل الآجال" : "Toutes les échéances"}</Link>
          </div>
          {aFaire.length === 0 ? (
            <Vide titre={ar ? "لا شيء عاجل" : "Rien d'urgent"} texte={ar ? "لا آجال منقضية أو قريبة خلال 7 أيام." : "Aucune échéance dépassée ni dans les 7 prochains jours."} />
          ) : (
            <ul className="divide-y divide-line">
              {aFaire.map((g) => {
                const e = g[0];
                const enRetard = e.statut === "depasse";
                const intitule = ar && e.regle.intitule_ar ? e.regle.intitule_ar : e.regle.intitule;
                return (
                  <li key={e.regle.code + e.statut} className="flex flex-wrap items-start gap-4 py-4 first:pt-0 last:pb-0">
                    <span className={`mt-1 h-10 w-1.5 shrink-0 rounded-full ${enRetard ? "bg-stamp" : "bg-orange"}`} aria-hidden />
                    <div className="min-w-0 flex-1">
                      <p className="text-[15.5px] font-medium leading-snug text-ink">{intitule}</p>
                      <p className="mt-1 flex flex-wrap items-center gap-2 text-[13px] text-ink-3">
                        <span className={enRetard ? "font-medium text-stamp" : "font-medium text-orange"}>
                          {enRetard ? (ar ? "متأخر" : "En retard") : jours(e.jours_restants, langue)}
                        </span>
                        <Categorie code={e.regle.categorie} />
                        <span>· {g.length} {ar ? "صفقة" : g.length > 1 ? "marchés" : "marché"}</span>
                      </p>
                      <div className="mt-2.5 flex flex-wrap gap-1.5">
                        {g.map((x) => (
                          <Link key={x.marche} to={`/marches/${refUrl(x.marche)}`} title={`${dateCourte(x.date)} · ${jours(x.jours_restants, langue)}`}
                            className={`tampon tnum ${enRetard ? "text-stamp hover:bg-stamp-soft" : "text-orange hover:bg-saffron-soft"}`}>
                            {x.marche}
                          </Link>
                        ))}
                      </div>
                    </div>
                    <div className="flex shrink-0 gap-1.5">
                      {role === "agent_marches" && e.regle.cloture && g.length === 1 && (
                        <button type="button" onClick={() => nav(`/marches/${refUrl(e.marche)}?etape=${e.regle.cloture}`)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-line-2 px-3 py-1.5 text-[13px] font-medium hover:border-olive hover:text-olive">
                          <FilePlus2 size={15} /> {ar ? "تسجيل" : "Enregistrer"}
                        </button>
                      )}
                      <button type="button" title={ar ? "اسأل رفيق" : "Demander à Rafik"} aria-label={ar ? "اسأل رفيق" : "Demander à Rafik"}
                        onClick={() => poserQuestion(ar ? `اشرح الأجل « ${intitule} » للصفقات ${g.map((x) => x.marche).join("، ")} وما يجب فعله.`
                          : `Explique l'échéance « ${e.regle.intitule} » pour ${g.length > 1 ? "les marchés" : "le marché"} ${g.map((x) => x.marche).join(", ")} et ce qu'il faut faire.`)}
                        className="rounded-lg border border-line-2 p-2 text-ink-3 hover:border-steel hover:text-steel"><MessageSquareText size={16} /></button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <div className="space-y-6">
          {sy && sy.appels_offres > 0 && (
            <section className="carte p-6">
              <h2 className="text-[16px] font-semibold text-ink">{ar ? "تقدم المخطط التقديري" : "Avancement du plan prévisionnel"}</h2>
              <p className="mt-3 flex items-baseline gap-2">
                <span className="whitespace-nowrap text-[34px] font-bold leading-none text-afi tnum">{Math.round((sy.lances / sy.appels_offres) * 100)} %</span>
                <span className="text-[13.5px] text-ink-3 tnum">{sy.lances} / {sy.appels_offres} {ar ? "طلب عروض منطلق" : "appels d'offres lancés"}</span>
              </p>
              <div className="mt-3 h-3 overflow-hidden rounded-full bg-paper" role="progressbar" aria-valuenow={sy.lances} aria-valuemin={0} aria-valuemax={sy.appels_offres}>
                <div className="h-full rounded-full bg-afi-2" style={{ width: `${(sy.lances / sy.appels_offres) * 100}%` }} />
              </div>
              {sy.ouverture_prevue_depassee_sans_lancement > 0 && (
                <p className="mt-3 text-[13px] text-saffron">{sy.ouverture_prevue_depassee_sans_lancement} {ar ? "بموعد فتح متجاوز دون مقابل" : "avec une ouverture prévue passée, sans correspondance"}</p>
              )}
              <Link to="/plan" className="mt-3 inline-block text-[13.5px] font-medium text-steel hover:underline">{ar ? "عرض المخطط" : "Voir le plan"}</Link>
            </section>
          )}
          <section className="carte p-6">
            <h2 className="text-[16px] font-semibold text-ink">{ar ? "اسأل رفيق" : "Demander à Rafik"}</h2>
            <div className="mt-3 space-y-2">
              {(ar ? ["لخص وضعية محفظة الصفقات", "ما هي الآجال المنقضية هذا الأسبوع ؟", "ما هي طلبات العروض التي لم تنطلق بعد ؟"]
                : ["Résume la situation du portefeuille de marchés", "Quelles échéances sont dépassées cette semaine ?", "Quels appels d'offres du plan ne sont pas encore lancés ?"]).map((q) => (
                <button key={q} type="button" onClick={() => poserQuestion(q)} dir="auto"
                  className="block w-full rounded-lg border border-line px-3 py-2.5 text-start text-[14px] text-ink-2 hover:border-afi-2 hover:bg-steel-soft/50 hover:text-ink">{q}</button>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
