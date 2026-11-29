// Accueil : l'essentiel du jour. Un bandeau d'accueil avec Rafik, quatre chiffres, la liste « à faire » (regroupée par
// règle pour éviter les répétitions), les semaines à venir et l'avancement du plan. Détails dans « Analyses ».
import { ArrowRight, BarChart3, CalendarClock, ClipboardCheck, FilePlus2, MessageSquareText, Rocket, TriangleAlert } from "lucide-react";
import { useMemo, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { refUrl, type Echeance } from "../api";
import { ColonnesEmpilees } from "../composants/Graphiques";
import { Jauge, Sparkline } from "../composants/GraphiquesPlus";
import { OngletsPilotage } from "../composants/Pilotage";
import { RafikAvatar } from "../composants/RafikAvatar";
import corps from "../assets/rafik-corps.png";
import { useApp } from "../contexte";
import { dateCourte, jours } from "../format";
import { Categorie, Etat, Vide, useDonnees } from "../ui";

function GrandChiffre({ valeur, libelle, detail, ton, I, lien, tendance, pied }:
  { valeur: number | string; libelle: string; detail?: string; ton: "alerte" | "attention" | "info" | "bon"; I: typeof CalendarClock;
    lien: () => void; tendance?: number[]; pied?: ReactNode }) {
  const c = { alerte: ["text-stamp", "bg-stamp-soft", "var(--color-stamp)"], attention: ["text-orange", "bg-saffron-soft", "var(--color-orange)"],
    info: ["text-afi-2", "bg-steel-soft", "var(--color-afi-2)"], bon: ["text-olive", "bg-olive-soft", "var(--color-olive)"] }[ton];
  return (
    <button type="button" onClick={lien} className="carte carte-lien group relative flex flex-col gap-3 overflow-hidden p-5 text-start">
      <span className="absolute inset-x-0 top-0 h-1" style={{ background: c[2], opacity: 0.85 }} aria-hidden />
      <span className="flex w-full items-center justify-between">
        <span className={`flex h-11 w-11 items-center justify-center rounded-2xl ${c[1]} ${c[0]}`}><I size={22} /></span>
        <ArrowRight size={17} className="text-ink-3 transition-transform group-hover:translate-x-1 rtl:-scale-x-100 rtl:group-hover:-translate-x-1" />
      </span>
      <span className="flex items-end justify-between gap-2">
        <span>
          <span className={`block text-[40px] font-bold leading-none tnum ${valeur === 0 ? "text-olive" : c[0]}`}>{valeur}</span>
          <span className="mt-2 block text-[15px] font-semibold text-ink">{libelle}</span>
          {detail && <span className="mt-0.5 block text-[12.5px] text-ink-3">{detail}</span>}
        </span>
        {tendance && <span className="shrink-0 pb-1"><Sparkline valeurs={tendance} couleur={c[2]} largeur={96} hauteur={34} /></span>}
      </span>
      {pied}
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
  const { donnees: an } = useDonnees<any>("/api/analytique");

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
  const pctPlan = sy?.appels_offres ? Math.round((sy.lances / sy.appels_offres) * 100) : null;
  const semaines: any[] = an?.semaines ?? [];
  const tendance = semaines.map((w) => (w.echeance || 0) + (w.rappel || 0) + (w.a_venir || 0));
  const aujourdhui = new Date(tb.aujourd_hui ?? Date.now()).toLocaleDateString(ar ? "ar-TN" : "fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const resume = ar
    ? `${retard ? `${retard} آجال منقضية` : "لا آجال منقضية"}، ${semaine} هذا الأسبوع${pctPlan != null ? `، والمخطط التقديري منطلق بنسبة ${pctPlan} %` : ""}.`
    : `${retard ? `${retard} échéance${retard > 1 ? "s" : ""} en retard` : "Aucune échéance en retard"}, ${semaine} cette semaine${pctPlan != null ? `, et le plan prévisionnel est lancé à ${pctPlan} %` : ""}.`;

  return (
    <div className="space-y-7">
      <OngletsPilotage />

      <section className="fond-hero relative isolate overflow-hidden rounded-3xl px-7 py-8 text-white shadow-[var(--shadow-releve)] lg:px-10 lg:py-10">
        <div className="bandeau-afi absolute inset-x-0 top-0 h-1.5" aria-hidden />
        <svg aria-hidden className="absolute -end-20 -top-24 -z-10 h-[380px] w-[380px] opacity-[.16]" viewBox="0 0 200 200">
          {["#ffed00", "#ce651b", "#008d36", "#04b4e3", "#0a6fa9"].map((c, i) => (
            <circle key={c} cx="100" cy="100" r={90 - i * 15} fill="none" stroke={c} strokeWidth="8" strokeDasharray={`${150 - i * 18} 400`} transform={`rotate(${i * 40 + 20} 100 100)`} />
          ))}
        </svg>
        <img src={corps} alt="" aria-hidden className="pointer-events-none absolute -bottom-12 end-6 -z-10 hidden h-[125%] max-h-[340px] select-none object-contain object-top drop-shadow-[0_18px_30px_rgb(0_0_0/.35)] md:block xl:end-14 rtl:-scale-x-100" />
        <div className="max-w-xl md:max-w-[60%]">
          <p className="inline-flex items-center gap-2 rounded-full bg-white/12 px-3 py-1 text-[12.5px] font-medium first-letter:uppercase text-white/85">{aujourdhui}</p>
          <h1 className="mt-3 text-[30px] font-bold leading-tight tracking-tight lg:text-[34px]">
            {ar ? `مرحبا ${prenom ?? ""}` : `${heure < 18 ? "Bonjour" : "Bonsoir"} ${prenom ?? ""}`} <span className="vague">👋</span>
          </h1>
          <p className="mt-2 text-[16px] leading-relaxed text-white/85">{resume}</p>
          <div className="mt-6 flex flex-wrap gap-2.5">
            <button type="button" onClick={() => poserQuestion(ar ? "لخص لي وضعية اليوم : الآجال المنقضية والقريبة والنقاط للتثبت." : "Résume-moi la situation du jour : échéances en retard, proches et points à vérifier.")}
              className="inline-flex items-center gap-2.5 rounded-xl bg-white py-1.5 ps-1.5 pe-4 text-[14px] font-semibold text-ink shadow-lg transition-transform hover:-translate-y-0.5">
              <RafikAvatar taille={30} /> {ar ? "اطلب ملخص اليوم من رفيق" : "Mon résumé du jour par Rafik"}
            </button>
            <button type="button" onClick={() => nav("/echeances")}
              className="inline-flex items-center gap-2 rounded-xl border border-white/30 px-4 py-2 text-[14px] font-medium text-white hover:bg-white/10">
              <CalendarClock size={17} /> {ar ? "كل الآجال" : "Toutes les échéances"}
            </button>
          </div>
        </div>
      </section>

      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4" data-visite="accueil-chiffres">
        <GrandChiffre valeur={retard} ton="alerte" I={TriangleAlert} libelle={ar ? "آجال منقضية" : "Échéances en retard"}
          detail={retard ? (ar ? "يجب معالجتها أولا" : "À traiter en priorité") : (ar ? "لا شيء متأخر" : "Rien en retard")} lien={() => nav("/echeances")} />
        <GrandChiffre valeur={semaine} ton="attention" I={CalendarClock} libelle={ar ? "هذا الأسبوع" : "Cette semaine"}
          detail={ar ? "اتجاه 8 أسابيع" : "Tendance sur 8 semaines"} lien={() => nav("/echeances")} tendance={tendance.length > 1 ? tendance : undefined} />
        <GrandChiffre valeur={points} ton="info" I={ClipboardCheck} libelle={ar ? "نقاط للتثبت" : "Points à vérifier"}
          detail={ar ? "في الملفات" : "Signalés dans les dossiers"} lien={() => nav("/analyses#points")} />
        <GrandChiffre valeur={pctPlan != null ? `${pctPlan} %` : "—"} ton="bon" I={Rocket} libelle={ar ? "المخطط المنطلق" : "Plan lancé"}
          detail={sy ? `${sy.lances} / ${sy.appels_offres} ${ar ? "طلب عروض" : "appels d'offres"}` : (ar ? "المخطط غير محمل" : "Plan non chargé")} lien={() => nav("/plan")}
          pied={pctPlan != null ? <span className="h-2 w-full overflow-hidden rounded-full bg-paper"><span className="grandir-x block h-full rounded-full bg-[linear-gradient(90deg,var(--color-vert),var(--color-olive))]" style={{ width: `${pctPlan}%` }} /></span> : undefined} />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.55fr_1fr]">
        <section className="carte p-6" data-visite="a-faire">
          <div className="mb-4 flex items-baseline justify-between gap-3">
            <h2 className="text-[19px] font-bold text-ink">{ar ? "للقيام به اليوم" : "À faire aujourd'hui"}
              {aFaire.length > 0 && <span className="ms-2 rounded-full bg-paper px-2 py-0.5 align-middle text-[12.5px] font-semibold text-ink-2 tnum">{aFaire.length}</span>}</h2>
            <Link to="/echeances" className="text-[13.5px] font-medium text-steel hover:underline">{ar ? "كل الآجال" : "Toutes les échéances"}</Link>
          </div>
          {aFaire.length === 0 ? (
            <Vide titre={ar ? "لا شيء عاجل" : "Rien d'urgent"} texte={ar ? "لا آجال منقضية أو قريبة خلال 7 أيام." : "Aucune échéance dépassée ni dans les 7 prochains jours."} />
          ) : (
            <ul className="space-y-3">
              {aFaire.map((g, n) => {
                const e = g[0];
                const enRetard = e.statut === "depasse";
                const intitule = ar && e.regle.intitule_ar ? e.regle.intitule_ar : e.regle.intitule;
                return (
                  <li key={e.regle.code + e.statut} style={{ animationDelay: `${n * 50}ms` }}
                    className={`apparaitre flex flex-wrap items-start gap-4 rounded-2xl border p-4 transition-colors ${enRetard ? "border-stamp/20 bg-stamp-soft/35 hover:border-stamp/40" : "border-line hover:border-line-2"}`}>
                    <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${enRetard ? "bg-stamp text-white" : "bg-saffron-soft text-orange"}`} aria-hidden>
                      {enRetard ? <TriangleAlert size={19} /> : <CalendarClock size={19} />}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-[15px] font-semibold leading-snug text-ink">{intitule}</p>
                      <p className="mt-1 flex flex-wrap items-center gap-2 text-[13px] text-ink-3">
                        <span className={enRetard ? "font-semibold text-stamp" : "font-semibold text-orange"}>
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
                          className="inline-flex items-center gap-1.5 rounded-xl border border-line-2 bg-panel px-3 py-1.5 text-[13px] font-medium hover:border-olive hover:text-olive">
                          <FilePlus2 size={15} /> {ar ? "تسجيل" : "Enregistrer"}
                        </button>
                      )}
                      <button type="button" title={ar ? "اسأل رفيق" : "Demander à Rafik"} aria-label={ar ? "اسأل رفيق" : "Demander à Rafik"}
                        onClick={() => poserQuestion(ar ? `اشرح الأجل « ${intitule} » للصفقات ${g.map((x) => x.marche).join("، ")} وما يجب فعله.`
                          : `Explique l'échéance « ${e.regle.intitule} » pour ${g.length > 1 ? "les marchés" : "le marché"} ${g.map((x) => x.marche).join(", ")} et ce qu'il faut faire.`)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-line-2 bg-panel py-1 ps-1 pe-2.5 text-[13px] font-medium text-ink-2 hover:border-afi-2 hover:text-afi">
                        <RafikAvatar taille={24} /> {ar ? "اسأل" : "Rafik"}
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <div className="space-y-6">
          {semaines.length > 0 && (
            <section className="carte zone-graphique p-6">
              <div className="mb-3 flex items-baseline justify-between gap-2">
                <h2 className="text-[16px] font-bold text-ink">{ar ? "الأسابيع القادمة" : "Les 8 prochaines semaines"}</h2>
                <Link to="/analyses" className="text-[13px] font-medium text-steel hover:underline">{ar ? "التحاليل" : "Analyses"}</Link>
              </div>
              <ColonnesEmpilees hauteur={170} surClic={() => nav("/echeances")}
                colonnes={semaines.map((w) => ({ cle: w.debut, libelle: w.libelle, detail: `${ar ? "أسبوع" : "Semaine du"} ${w.libelle}`,
                  valeurs: { echeance: w.echeance, rappel: w.rappel, a_venir: w.a_venir } }))}
                series={[{ cle: "echeance", libelle: ar ? "اليوم" : "Aujourd'hui", couleur: "var(--color-stamp)" },
                  { cle: "rappel", libelle: ar ? "قريبا" : "Bientôt", couleur: "var(--color-orange)" },
                  { cle: "a_venir", libelle: ar ? "قادم" : "À venir", couleur: "var(--color-afi-2)" }]} />
            </section>
          )}
          {sy && sy.appels_offres > 0 && (
            <section className="carte zone-graphique p-6">
              <h2 className="mb-2 text-[16px] font-bold text-ink">{ar ? "تقدم المخطط التقديري" : "Avancement du plan prévisionnel"}</h2>
              <Jauge valeur={sy.lances} total={sy.appels_offres} couleur="var(--color-vert)"
                libelle={ar ? "طلبات عروض منطلقة" : "Appels d'offres lancés"}
                detail={sy.ouverture_prevue_depassee_sans_lancement > 0
                  ? `${sy.ouverture_prevue_depassee_sans_lancement} ${ar ? "بموعد فتح متجاوز دون انطلاق" : "avec une ouverture prévue passée, non lancés"}` : undefined} />
              <Link to="/plan" className="mt-3 block text-center text-[13.5px] font-medium text-steel hover:underline">{ar ? "عرض المخطط" : "Voir le plan"}</Link>
            </section>
          )}
          <section className="carte p-6">
            <h2 className="flex items-center gap-2 text-[16px] font-bold text-ink"><RafikAvatar taille={28} /> {ar ? "اسأل رفيق" : "Demander à Rafik"}</h2>
            <div className="mt-3 space-y-2">
              {(ar ? ["لخص وضعية محفظة الصفقات", "ما هي الآجال المنقضية هذا الأسبوع ؟", "ما هي طلبات العروض التي لم تنطلق بعد ؟"]
                : ["Résume la situation du portefeuille de marchés", "Quelles échéances sont dépassées cette semaine ?", "Quels appels d'offres du plan ne sont pas encore lancés ?"]).map((q) => (
                <button key={q} type="button" onClick={() => poserQuestion(q)} dir="auto"
                  className="flex w-full items-center gap-2 rounded-xl border border-line px-3 py-2.5 text-start text-[14px] text-ink-2 transition-colors hover:border-afi-2 hover:bg-steel-soft/50 hover:text-ink">
                  <MessageSquareText size={15} className="shrink-0 text-ink-3" /> {q}</button>
              ))}
              {(ar ? ["رسم بياني للمبالغ حسب صاحب الصفقة", "رسم كلفة المخطط حسب التمويل"]
                : ["Graphique des montants par titulaire", "Graphique du coût du plan par financement"]).map((q) => (
                <button key={q} type="button" onClick={() => poserQuestion(q)} dir="auto"
                  className="flex w-full items-center gap-2 rounded-xl border border-afi-2/25 bg-steel-soft/40 px-3 py-2.5 text-start text-[14px] font-medium text-afi transition-colors hover:bg-steel-soft">
                  <BarChart3 size={15} className="shrink-0" /> {q}</button>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
