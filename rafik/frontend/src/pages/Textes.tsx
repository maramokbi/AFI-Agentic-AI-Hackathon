import { Search } from "lucide-react";
import { useState } from "react";
import { BoutonImprimer } from "../composants/Outils";
import { api } from "../api";
import { useApp } from "../contexte";
import { dateCourte, montant } from "../format";
import { Bouton, Etat, Simule, Tampon, Titre, useDonnees } from "../ui";

const RANGS: Record<string, string> = { reglementaire: "Texte réglementaire", doctrine: "Doctrine / guide", interne: "Document interne AFI", contractuel: "Document contractuel" };

/** Rapport d'analyse des résultats : répartition, articles, versions, pertinence relative, synthèse par Rafik. */
function RapportRecherche({ res, q, date, arabe }: { res: any[]; q: string; date: string; arabe: boolean }) {
  const { poserQuestion, langue } = useApp();
  const ar = langue === "ar";
  const parRang: Record<string, number> = {};
  for (const r of res) parRang[r.rang] = (parRang[r.rang] ?? 0) + 1;
  const articles: number[] = res.filter((r) => r.texte === "D2014-1039").map((r) => r.article);
  const modifies = res.filter((r) => r.version !== "initiale").length;
  const simules = res.filter((r) => r.simule).length;
  const uneLangue = res.filter((r) => !r.extraits?.fr || !r.extraits?.ar).length;
  return (
    <aside className="carte h-fit space-y-4 p-5 lg:sticky lg:top-4" aria-label="Rapport d'analyse">
      <div>
        <p className="text-[12px] font-semibold uppercase tracking-wide text-ink-3">{ar ? "تقرير البحث" : "Rapport d'analyse"}</p>
        <p className="mt-1 text-[15px] font-semibold text-ink" dir="auto">« {q} »</p>
        <p className="text-[12.5px] text-ink-3">
          {date ? (ar ? "النص الساري في " : "Version en vigueur le ") + dateCourte(date) : (ar ? "النص الساري اليوم" : "Version en vigueur aujourd'hui")}
          {" · "}{arabe ? (ar ? "سؤال بالعربية" : "question en arabe") : (ar ? "سؤال بالفرنسية" : "question en français")}
        </p>
      </div>
      <dl className="grid grid-cols-3 gap-2 text-center">
        <div className="rounded-lg bg-paper p-2"><dt className="text-[11.5px] text-ink-3">{ar ? "نتائج" : "Résultats"}</dt><dd className="text-[20px] font-bold tnum">{res.length}</dd></div>
        <div className="rounded-lg bg-paper p-2"><dt className="text-[11.5px] text-ink-3">{ar ? "فصول" : "Articles"}</dt><dd className="text-[20px] font-bold tnum">{articles.length}</dd></div>
        <div className="rounded-lg bg-paper p-2"><dt className="text-[11.5px] text-ink-3">{ar ? "منقحة" : "Modifiés"}</dt><dd className="text-[20px] font-bold tnum">{modifies}</dd></div>
      </dl>
      <div>
        <p className="mb-1.5 text-[13px] font-medium text-ink">{ar ? "حسب نوع النص" : "Par nature de texte"}</p>
        <ul className="space-y-1 text-[13px]">
          {Object.entries(parRang).map(([k, n]) => (
            <li key={k} className="flex items-center gap-2"><span className="flex-1 text-ink-2">{RANGS[k] ?? k}</span>
              <span className="h-2 rounded-full bg-afi-2" style={{ width: `${(n / res.length) * 90}px` }} />
              <span className="w-5 text-end font-semibold tnum">{n}</span></li>
          ))}
        </ul>
      </div>
      {articles.length > 0 && (
        <div>
          <p className="mb-1.5 text-[13px] font-medium text-ink">{ar ? "الفصول المعنية" : "Articles concernés"}</p>
          <div className="flex flex-wrap gap-1.5">{articles.map((n) => <Tampon key={n} libelle={`Art. ${n}`} numero={n} date={date || undefined} />)}</div>
        </div>
      )}
      <ul className="space-y-1 text-[12.5px] text-ink-3">
        {modifies > 0 && <li>• {modifies} {ar ? "نتيجة في صيغتها المنقحة (2018)" : "résultat(s) dans leur version modifiée (2018)"}</li>}
        {simules > 0 && <li>• {simules} {ar ? "وثيقة افتراضية" : "document(s) SIMULÉ(S)"}</li>}
        {uneLangue > 0 && <li>• {uneLangue} {ar ? "نتيجة بلغة واحدة" : "résultat(s) dans une seule langue"}</li>}
        <li>• {ar ? "المصدر : الأمر 2014-1039 والوثائق المصادق عليها ؛ الرائد الرسمي هو المرجع." : "Source : décret 2014-1039 et documents validés ; le JORT fait foi."}</li>
      </ul>
      <button type="button" disabled={!articles.length}
        onClick={() => poserQuestion(arabe || ar ? "لخص ما تقوله الفصول " + articles.join("، ") + " حول : " + q
          : "Résume ce que disent les articles " + articles.join(", ") + " sur : " + q)}
        className="w-full rounded-lg bg-afi px-3 py-2 text-[13.5px] font-medium text-white hover:bg-ink disabled:opacity-40">
        {ar ? "ملخص مفصل من رفيق" : "Synthèse détaillée par Rafik"}
      </button>
    </aside>
  );
}

const ARABE = /[\u0600-\u06FF]/;

export function Textes() {
  const { t, langue, ouvrirArticle } = useApp();
  const { donnees: textes, erreur } = useDonnees<any[]>("/api/textes");
  const [date, setDate] = useState("");
  const { donnees: sommaire } = useDonnees<any>(`/api/textes/D2014-1039/articles${date ? `?date=${date}` : ""}`);
  const [q, setQ] = useState("");
  const [res, setRes] = useState<any[] | null>(null);
  const [qRes, setQRes] = useState("");
  const [encours, setEncours] = useState(false);
  const [filtre, setFiltre] = useState("");

  async function chercher(e: React.FormEvent) {
    e.preventDefault();
    if (q.trim().length < 2) return;
    setRes(null); setEncours(true);
    try { setRes(await api.get(`/api/recherche?q=${encodeURIComponent(q)}${date ? `&date=${date}` : ""}`)); setQRes(q); }
    finally { setEncours(false); }
  }
  if (!textes) return <Etat erreur={erreur} />;
  const arts = (sommaire?.articles ?? []).filter((a: any) => !filtre || `${a.numero} ${a.section ?? ""} ${a.apercu}`.toLowerCase().includes(filtre.toLowerCase()));

  return (
    <div className="space-y-10">
      <div>
        <h1 className="text-[24px] font-semibold">{langue === "ar" ? "النصوص" : "Textes de référence"}</h1>
        <p className="mt-1 max-w-3xl text-[14px] text-ink-2">
          Le décret 2014-1039 article par article, en français et en arabe, avec ses versions. Rafik ne répond qu'à partir
          de ces textes ; les notes internes ne sont appliquées qu'après validation par l'administrateur juridique.
        </p>
      </div>

      <section>
        <Titre>{t("recherche_textes")}</Titre>
        <form onSubmit={chercher} className="flex flex-wrap gap-2">
          <label className="flex min-w-72 flex-1 items-center gap-2 rounded-md border border-line-2 bg-panel px-3 py-1.5 focus-within:border-steel">
            <Search size={16} className="text-ink-3" />
            <input value={q} onChange={(e) => setQ(e.target.value)} dir="auto" placeholder="ex. délai d'avis de la commission de contrôle, لجنة الشراءات…"
              className="w-full bg-transparent text-[14px] outline-none" />
          </label>
          <label className="flex items-center gap-2 text-[13px] text-ink-2">{t("lire_a_la_date")}
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="rounded border border-line-2 px-2 py-1 tnum" />
          </label>
          <Bouton type="submit" disabled={encours}>{encours ? (langue === "ar" ? "جار البحث…" : "Recherche…") : (langue === "ar" ? "بحث" : "Chercher")}</Bouton>
          {res && <BoutonImprimer titre={`Recherche : ${qRes}`} />}
        </form>
        {encours && <div className="mt-4 space-y-2" aria-busy="true">{[0, 1, 2].map((i) => <div key={i} className="squelette h-20 rounded-xl" />)}</div>}
        {res && (
          <div className="mt-4 grid gap-5 lg:grid-cols-[1fr_320px]">
          <ol className="space-y-3">
            {res.length === 0 && <p className="text-ink-3">{t("aucun_resultat")}</p>}
            {res.map((r, i) => (
              <li key={i} className={`rounded-md border border-line bg-panel p-3 ${r.simule ? "simule-hachures" : ""}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <Tampon libelle={r.reference} numero={r.texte === "D2014-1039" ? r.article : undefined} date={date || undefined} />
                  {r.version !== "initiale" && <span className="text-[12px] text-saffron">version {r.version}</span>}
                  {r.simule && <Simule />}
                  <span className="text-[12px] text-ink-3">{RANGS[r.rang] ?? r.rang}</span>
                </div>
                <Pertinence score={r.score ?? 0} max={Math.max(...res.map((x) => x.score ?? 0), 0.0001)} />
                {/* langue de la question (ou de l'interface) : l'extrait arabe passe en premier pour une recherche en arabe */}
                {(ARABE.test(qRes) || langue === "ar" ? ["ar", "fr"] : ["fr", "ar"]).map((lg, k) => r.extraits[lg] && (lg === "ar"
                  ? <p key={lg} dir="rtl" lang="ar" className={`loi-ar mt-2 text-[15px] ${k === 0 ? "line-clamp-5 text-ink" : "line-clamp-2 text-ink-3"}`}>{r.extraits.ar}</p>
                  : <p key={lg} className={`loi mt-2 text-[14.5px] ${k === 0 ? "line-clamp-5 text-ink" : "line-clamp-2 text-ink-3"}`}>{r.extraits.fr}</p>))}
              </li>
            ))}
          </ol>
          {res.length > 0 && <RapportRecherche res={res} q={qRes} date={date} arabe={ARABE.test(qRes)} />}
          </div>
        )}
      </section>

      <div className="grid gap-10 lg:grid-cols-[1fr_1.2fr]">
        <section>
          <Titre>Registre des textes</Titre>
          <ul className="space-y-3">
            {textes.map((x) => (
              <li key={x.code} className={`border-s-2 ps-3 ${x.rang === "reglementaire" ? "border-steel" : "border-olive"} ${x.simule ? "simule-hachures" : ""}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[12.5px] font-medium text-ink-3">{RANGS[x.rang] ?? x.rang}</span>
                  {x.simule && <Simule />}
                  {x.statut_validation !== "valide" && <span className="rounded-sm bg-saffron-soft px-1.5 text-[12px] text-saffron">En attente de validation</span>}
                </div>
                <p className="font-medium">{x.titre}</p>
                {x.titre_ar && <p dir="rtl" lang="ar" className="ar text-[14px] text-ink-2">{x.titre_ar}</p>}
                <p className="text-[12.5px] text-ink-3 tnum">{x.organisme}{x.date_publication ? `, ${dateCourte(x.date_publication)}` : ""}
                  {x.articles ? `, ${x.articles} article(s)` : ""}</p>
                {x.reference_source && <p className="mt-0.5 text-[12.5px] text-ink-3">{x.reference_source}</p>}
              </li>
            ))}
          </ul>
        </section>

        <section>
          <Titre aside={<input value={filtre} onChange={(e) => setFiltre(e.target.value)} placeholder="Filtrer (n°, mot)"
            className="w-40 rounded border border-line-2 px-2 py-1 text-[13px]" />}>
            Décret 2014-1039 : {t("articles").toLowerCase()} {date ? `en vigueur le ${dateCourte(date)}` : "en vigueur"}
          </Titre>
          <ul className="max-h-[34rem] divide-y divide-line overflow-y-auto rounded-md border border-line bg-panel">
            {arts.map((a: any) => (
              <li key={a.numero}>
                <button onClick={() => ouvrirArticle(a.numero, date || undefined)} className="block w-full px-3 py-2 text-start hover:bg-paper">
                  <span className="font-medium tnum">{a.libelle}</span>
                  {a.modifie && <span className="ms-2 text-[12px] text-saffron">modifié en 2018</span>}
                  {a.section && <span className="ms-2 text-[12px] text-ink-3">{a.section}</span>}
                  <span className="mt-0.5 block truncate text-[13px] text-ink-2" dir="auto">{a.apercu}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      </div>
      <Calculateurs />
      <CalculPenalites />
    </div>
  );
}

const nombre = (s: string) => Number(s.replace(/\s/g, "").replace(",", ".")) || 0;
const joursEntre = (a: string, b: string) => Math.round((new Date(b).getTime() - new Date(a).getTime()) / 86400000);

/** Pénalités de retard (document AFI « غرامات التأخير ») : taux contractuel × montant HT × jours de retard,
 *  plafonnées à 5 % du montant final HT. Calcul déterministe, chaque étape affichée. */
function CalculPenalites() {
  const { langue } = useApp();
  const ar = langue === "ar";
  const [mt, setMt] = useState("1 500 000");
  const [mtFinal, setMtFinal] = useState("");
  const [taux, setTaux] = useState("1000");
  const [autre, setAutre] = useState("800");
  const [mode, setMode] = useState<"jours" | "dates">("dates");
  const [nbJours, setNbJours] = useState("45");
  const [prevue, setPrevue] = useState("2026-09-30");
  const [reelle, setReelle] = useState("2026-11-29");
  const montantHT = nombre(mt);
  const montantFinal = nombre(mtFinal) || montantHT;
  const diviseur = taux === "autre" ? nombre(autre) : Number(taux);
  const retard = Math.max(0, mode === "jours" ? Math.round(nombre(nbJours)) : joursEntre(prevue, reelle));
  const brute = diviseur ? (montantHT / diviseur) * retard : 0;
  const plafond = montantFinal * 0.05;
  const appliquee = Math.min(brute, plafond);
  const plafonne = brute > plafond;
  const joursPlafond = montantHT && diviseur ? Math.floor(plafond / (montantHT / diviseur)) : 0;
  const champ = "mt-1 w-full rounded-xl border border-line-2 bg-panel px-3 py-2 text-[14px] outline-none focus:border-afi-2";
  return (
    <section className="carte overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-[linear-gradient(90deg,var(--color-saffron-soft),transparent)] px-6 py-4">
        <div>
          <h2 className="text-[17px] font-bold text-ink">{ar ? "احتساب غرامات التأخير" : "Calcul des pénalités de retard"}</h2>
          <p className="text-[12.5px] text-ink-3">{ar ? "المصدر : وثيقة الوكالة « غرامات التأخير » — سقف 5 % من المبلغ النهائي دون أداء"
            : "Source : document AFI « غرامات التأخير » — plafond de 5 % du montant final HT"}</p>
        </div>
        <span className="rounded-full bg-panel px-2.5 py-1 text-[11.5px] font-semibold text-saffron ring-1 ring-saffron/30">{ar ? "دون ذكاء اصطناعي" : "Sans IA"}</span>
      </div>
      <div className="grid gap-6 p-6 lg:grid-cols-[1fr_1.1fr]">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-[13px] font-medium text-ink-2">{ar ? "مبلغ الصفقة دون أداء (د)" : "Montant du marché HT (DT)"}
            <input value={mt} onChange={(e) => setMt(e.target.value)} inputMode="decimal" className={`${champ} tnum`} /></label>
          <label className="text-[13px] font-medium text-ink-2">{ar ? "المبلغ النهائي دون أداء (اختياري)" : "Montant final HT (facultatif)"}
            <input value={mtFinal} onChange={(e) => setMtFinal(e.target.value)} inputMode="decimal" placeholder={ar ? "= مبلغ الصفقة" : "= montant du marché"} className={`${champ} tnum`} /></label>
          <label className="text-[13px] font-medium text-ink-2">{ar ? "النسبة المحددة بالصفقة (لكل يوم)" : "Taux fixé au marché (par jour)"}
            <select value={taux} onChange={(e) => setTaux(e.target.value)} className={champ}>
              <option value="400">1/400</option><option value="600">1/600</option><option value="1000">1/1000</option>
              <option value="autre">{ar ? "نسبة أخرى" : "Autre taux"}</option>
            </select></label>
          {taux === "autre" ? (
            <label className="text-[13px] font-medium text-ink-2">{ar ? "1 / ..." : "Dénominateur (1/…)"}
              <input value={autre} onChange={(e) => setAutre(e.target.value)} inputMode="numeric" className={`${champ} tnum`} /></label>
          ) : <span className="hidden sm:block" />}
          <fieldset className="sm:col-span-2">
            <legend className="text-[13px] font-medium text-ink-2">{ar ? "التأخير" : "Retard"}</legend>
            <div className="mt-1 inline-flex overflow-hidden rounded-xl border border-line-2 text-[13px]">
              {([["dates", ar ? "بين تاريخين" : "Entre deux dates"], ["jours", ar ? "عدد الأيام" : "Nombre de jours"]] as const).map(([k, lib]) => (
                <button key={k} type="button" onClick={() => setMode(k)} aria-pressed={mode === k}
                  className={`px-3 py-1.5 ${mode === k ? "bg-afi text-white" : "text-ink-2 hover:bg-paper"}`}>{lib}</button>
              ))}
            </div>
            {mode === "dates" ? (
              <div className="mt-2 grid gap-3 sm:grid-cols-2">
                <label className="text-[12.5px] text-ink-3">{ar ? "الأجل التعاقدي" : "Fin contractuelle prévue"}
                  <input type="date" value={prevue} onChange={(e) => setPrevue(e.target.value)} className={`${champ} tnum`} /></label>
                <label className="text-[12.5px] text-ink-3">{ar ? "تاريخ الإنجاز الفعلي" : "Achèvement réel (ou aujourd'hui)"}
                  <input type="date" value={reelle} onChange={(e) => setReelle(e.target.value)} className={`${champ} tnum`} /></label>
              </div>
            ) : (
              <input value={nbJours} onChange={(e) => setNbJours(e.target.value)} inputMode="numeric" aria-label="Jours de retard" className={`${champ} mt-2 max-w-40 tnum`} />
            )}
          </fieldset>
        </div>
        <div className="rounded-2xl border border-line bg-paper/60 p-5">
          <p className="text-[12px] font-semibold uppercase tracking-wide text-ink-3">{ar ? "الغرامة المطبقة" : "Pénalité applicable"}</p>
          <p className={`mt-1 text-[34px] font-bold leading-none tnum ${plafonne ? "text-stamp" : "text-ink"}`}>{montant(appliquee)}</p>
          {plafonne && <p className="mt-1.5 text-[13px] font-medium text-stamp">{ar ? "تم بلوغ السقف (5 %)" : "Plafond de 5 % atteint"}</p>}
          <div className="mt-4">
            <div className="flex justify-between text-[11.5px] text-ink-3"><span>0</span><span>{ar ? "السقف" : "Plafond"} {montant(plafond)}</span></div>
            <div className="mt-1 h-2.5 overflow-hidden rounded-full bg-line">
              <div className={`grandir-x h-full rounded-full ${plafonne ? "bg-stamp" : "bg-[linear-gradient(90deg,var(--color-orange),var(--color-saffron))]"}`}
                style={{ width: `${plafond ? Math.min(100, (brute / plafond) * 100) : 0}%` }} />
            </div>
          </div>
          <ol className="mt-4 space-y-1 text-[13px] text-ink-2 tnum">
            <li>1. {ar ? "أيام التأخير" : "Jours de retard"} : <b>{retard}</b>{mode === "dates" && <span className="text-ink-3"> ({dateCourte(prevue)} → {dateCourte(reelle)})</span>}</li>
            <li>2. {ar ? "غرامة اليوم" : "Pénalité par jour"} : {montant(montantHT)} × 1/{diviseur || "—"} = <b>{montant(diviseur ? montantHT / diviseur : 0)}</b></li>
            <li>3. {ar ? "الغرامة الخام" : "Pénalité brute"} : × {retard} {ar ? "يوما" : "j"} = <b>{montant(brute)}</b></li>
            <li>4. {ar ? "السقف" : "Plafond"} : 5 % × {montant(montantFinal)} = <b>{montant(plafond)}</b></li>
            <li>5. {ar ? "المطبق" : "Retenue"} : min(3, 4) = <b>{montant(appliquee)}</b></li>
          </ol>
          {!plafonne && joursPlafond > 0 && <p className="mt-3 text-[12.5px] text-ink-3">{ar ? `يبلغ السقف بعد ${joursPlafond} يوما من التأخير.` : `Le plafond serait atteint après ${joursPlafond} jours de retard.`}</p>}
          <p className="mt-3 border-t border-line pt-3 text-[12px] leading-snug text-ink-3">
            {ar ? "تطبق الغرامات دون تنبيه مسبق ولا تمنع المطالبة بجبر الأضرار ولا حق الوكالة في فسخ الصفقة. يبقى القرار للمصلحة المختصة."
              : "Appliquées sans mise en demeure préalable ; elles n'empêchent ni la réparation d'autres préjudices ni la résiliation par l'AFI. La décision reste au service compétent."}
          </p>
        </div>
      </div>
    </section>
  );
}

/** Outils déterministes accessibles sans l'IA : seuil de l'article 50, commission compétente, calcul de délai. */
function Calculateurs() {
  const [nature, setNature] = useState("travaux");
  const [mt, setMt] = useState("480000");
  const [seuil, setSeuil] = useState<any>(null);
  const [proc, setProc] = useState("simplifiee");
  const [etape, setEtape] = useState("ouverture");
  const [com, setCom] = useState<any>(null);
  const [dep, setDep] = useState("2026-09-30");
  const [duree, setDuree] = useState("90");
  const [unite, setUnite] = useState("jours");
  const [delai, setDelai] = useState<any>(null);
  return (
    <section>
      <Titre>Calculs sans IA</Titre>
      <div className="grid gap-6 md:grid-cols-3">
        <form className="space-y-2" onSubmit={async (e) => { e.preventDefault(); setSeuil(await api.post("/api/outils/seuil", { nature, montant_ttc: Number(mt.replace(/\s/g, "").replace(",", ".")) })); }}>
          <p className="font-medium">Procédure simplifiée ? (art. 50)</p>
          <select value={nature} onChange={(e) => setNature(e.target.value)} className="w-full rounded border border-line-2 px-2 py-1.5 text-[14px]">
            <option value="travaux">Travaux</option><option value="informatique">Études et fournitures informatiques</option>
            <option value="fournitures">Fournitures, autres secteurs</option><option value="etudes">Études, autres secteurs</option>
          </select>
          <input value={mt} onChange={(e) => setMt(e.target.value)} inputMode="decimal" className="w-full rounded border border-line-2 px-2 py-1.5 tnum" aria-label="Valeur estimée TTC (DT)" />
          <Bouton type="submit" ton="contour">Vérifier</Bouton>
          {seuil?.ok && <p className={`text-[13.5px] ${seuil.eligible ? "text-olive" : "text-stamp"}`}>{seuil.conclusion}
            <span className="block text-ink-3">Bornes : {montant(seuil.borne_min)} à {montant(seuil.borne_max)}. <Tampon libelle="Art. 50" numero={50} /></span></p>}
        </form>
        <form className="space-y-2" onSubmit={async (e) => { e.preventDefault(); setCom(await api.get(`/api/outils/commission?procedure=${proc}&etape=${etape}`)); }}>
          <p className="font-medium">Quelle commission ?</p>
          <select value={proc} onChange={(e) => setProc(e.target.value)} className="w-full rounded border border-line-2 px-2 py-1.5 text-[14px]">
            <option value="ordinaire">Procédure ordinaire</option><option value="simplifiee">Procédure simplifiée</option>
          </select>
          <select value={etape} onChange={(e) => setEtape(e.target.value)} className="w-full rounded border border-line-2 px-2 py-1.5 text-[14px]">
            <option value="ouverture">Ouverture des offres</option><option value="evaluation">Évaluation</option>
            <option value="controle">Contrôle</option><option value="avenant">Avenants</option><option value="decision">Décision après avis</option>
          </select>
          <Bouton type="submit" ton="contour">Identifier</Bouton>
          {com?.commissions?.map((c: any) => <p key={c.code} className="text-[13.5px]"><span className="font-medium">{c.nom}</span>
            <span className="block text-ink-3">{c.fondement}</span></p>)}
          {com?.remarque && <p className="text-[12.5px] text-ink-3">{com.remarque}</p>}
        </form>
        <form className="space-y-2" onSubmit={async (e) => { e.preventDefault(); setDelai(await api.get(`/api/outils/delai?depart=${dep}&duree=${duree}&unite=${unite}`)); }}>
          <p className="font-medium">Calculer une échéance</p>
          <input type="date" value={dep} onChange={(e) => setDep(e.target.value)} className="w-full rounded border border-line-2 px-2 py-1.5 tnum" aria-label="Date de départ" />
          <div className="flex gap-2">
            <input value={duree} onChange={(e) => setDuree(e.target.value)} inputMode="numeric" className="w-20 rounded border border-line-2 px-2 py-1.5 tnum" aria-label="Durée" />
            <select value={unite} onChange={(e) => setUnite(e.target.value)} className="flex-1 rounded border border-line-2 px-2 py-1.5 text-[14px]">
              <option value="jours">jours</option><option value="ouvrables">jours ouvrables</option>
            </select>
          </div>
          <Bouton type="submit" ton="contour">Calculer</Bouton>
          {delai && <div className="text-[13.5px]"><p className="font-medium tnum">Échéance : {dateCourte(delai.echeance)}</p>
            {delai.calcul.map((l: string, i: number) => <p key={i} className="text-ink-3">{l}</p>)}</div>}
        </form>
      </div>
    </section>
  );
}

function Pertinence({ score, max }: { score: number; max: number }) {
  const p = Math.round((score / max) * 100);
  return (
    <div className="mt-1.5 flex items-center gap-2" title="Pertinence relative au meilleur résultat">
      <span className="h-1.5 w-24 overflow-hidden rounded-full bg-paper"><span className="block h-full rounded-full bg-afi-2" style={{ width: `${p}%` }} /></span>
      <span className="text-[11.5px] text-ink-3 tnum">{p} %</span>
    </div>
  );
}
