import { BarChart3, Check, CircleAlert, Donut, Columns3, FileText, Flag, LayoutDashboard, Loader2, Maximize2, Minimize2,
  Plus, RotateCcw, Send, ShieldCheck, Sparkles, X } from "lucide-react";
import { Fragment, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, entetesSession, lienApi, refUrl, type Echeance, type LigneMarche, type Source } from "../api";
import { useApp } from "../contexte";
import { millions } from "../format";
import { Bouton, Simule, Tampon, useDonnees } from "../ui";
import { estDemandeGraphique, interpreterDemande, SUGGESTIONS_GRAPHIQUES, typeParDefaut } from "./DemandeGraphique";
import { RafikAvatar } from "./RafikAvatar";
import { ajouterVisuel, regrouper, RenduVisuel, SOURCES, type Def, type Donnees } from "./Visuels";

interface Etape { outil: string; libelle: string; t?: number }
interface Proposition { reference: string; type: string; libelle: string; date: string; detail?: string; simule: boolean }
interface Msg {
  role: "user" | "assistant"; texte: string; etapes?: Etape[]; sources?: Source[]; controles?: any;
  propositions?: Proposition[]; documents?: { reference: string; type: string; url: string }[];
  echange_id?: number; en_cours?: boolean; confirmees?: Record<number, "ok" | string>; suites?: string[]; debut?: number; fin?: number;
  /** Graphique demandé : calculé par le moteur sur les données réelles, jamais par l'IA. */
  graphique?: { def: Def; typeExplicite: Def["type"] | null; alternatives: string[] };
}

const ETAPES_AR: Record<string, string> = {
  rechercher_textes: "البحث في الأمر والوثائق", lire_un_article: "قراءة الفصل", verifier_seuil: "احتساب العتبة (الفصل 50)",
  commission_competente: "تحديد اللجنة المختصة", etat_marche: "قراءة ملف الصفقة", lister_marches: "البحث في المحفظة",
  alertes: "احتساب الآجال", calculer_delai: "احتساب الأجل", tableau_de_bord: "احتساب المؤشرات",
  proposer_evenement: "إعداد التسجيل (للتأكيد)", preparer_document: "إعداد مشروع الوثيقة",
  controle: "التثبت من الأرقام والمراجع",
};

// Questions d'exemple dans la langue de l'interface (Rafik répond toujours dans la langue de la question).
const EXEMPLES: Record<"fr" | "ar", Record<string, string[]>> = {
  fr: {
    general: [
      "Des travaux estimés à 480 000 DT TTC peuvent-ils passer en procédure simplifiée ?",
      "Quelles échéances sont dépassées ou proches cette semaine ?",
      "Quel est le délai de présentation du règlement définitif après la réception définitive ?",
      "Explique la règle du délai d'avis de la commission de contrôle.",
    ],
    marche: [
      "Fais le point sur ce marché : étapes, échéances et points à vérifier.",
      "Quelle commission est compétente pour la prochaine étape ?",
      "Prépare le projet de PV d'ouverture des offres.",
    ],
  },
  ar: {
    general: [
      "أشغال بقيمة 480 ألف دينار، هل يمكن إبرامها وفق الإجراءات المبسطة ؟",
      "ما هي الآجال المنقضية أو القريبة هذا الأسبوع ؟",
      "ما هي آجال عرض الختم النهائي على لجنة مراقبة الصفقات بعد القبول النهائي ؟",
      "ما هي اللجنة المختصة بفتح العروض في الإجراءات المبسطة ؟",
    ],
    marche: [
      "ما هي وضعية هذه الصفقة : المراحل والآجال ونقاط التثبت ؟",
      "ما هي اللجنة المختصة بالمرحلة القادمة ؟",
      "حضر مشروع محضر فتح العروض.",
    ],
  },
};

/** Rendu d'une réponse : paragraphes, listes, gras, citations « [Art. N — …] » en tampons cliquables. */
function Reponse({ texte }: { texte: string }) {
  const lignes = texte.split("\n");
  const blocs: ReactNode[] = [];
  let liste: string[] = [];
  const vider = () => {
    if (liste.length) {
      blocs.push(<ul key={blocs.length} className="my-1.5 space-y-1 ps-5 [list-style:disc] marker:text-afi-2">
        {liste.map((l, i) => <li key={i} dir="auto">{enLigne(l)}</li>)}</ul>);
      liste = [];
    }
  };
  for (const l of lignes) {
    const m = l.match(/^\s*(?:[-*•–]|\d+[.)])\s+(.*)$/);
    if (m) { liste.push(m[1]); continue; }
    vider();
    if (l.trim()) blocs.push(<p key={blocs.length} dir="auto" className="my-1.5 first:mt-0 last:mb-0">{enLigne(l)}</p>);
  }
  vider();
  return <div className="text-[14.5px] leading-relaxed text-ink">{blocs}</div>;
}

function enLigne(s: string): ReactNode[] {
  // citations entre crochets, gras, et mentions simples « l'article 72 », « art. 104 », « الفصل 51 »
  const morceaux = s.split(/(\[[^\]]{2,90}\]|\*\*[^*]+\*\*|(?:\b[Ll]['’])?\b(?:[Aa]rticle|[Aa]rt\.)\s*\d{1,3}\b|الفصل\s*\d{1,3})/g);
  return morceaux.map((p, i) => {
    if (!p) return null;
    if (p.startsWith("**") && p.endsWith("**")) return <strong key={i}>{p.slice(2, -2)}</strong>;
    const simple = p.match(/^(?:[Ll]['’])?(?:[Aa]rticle|[Aa]rt\.)\s*(\d{1,3})$|^الفصل\s*(\d{1,3})$/);
    if (simple) {
      const n = Number(simple[1] ?? simple[2]);
      return <Fragment key={i}> <Tampon libelle={p.trim()} numero={n} /> </Fragment>;
    }
    if (p.startsWith("[") && p.endsWith("]")) {
      const inner = p.slice(1, -1);
      const art = inner.match(/^(?:Art(?:icle)?\.?|الفصل)\s*(\d{1,3})/i);
      if (art) return <Fragment key={i}> <Tampon libelle={inner} numero={Number(art[1])} /> </Fragment>;
      const mar = inner.match(/^Marché\s+((?:SIM-)?\d{2}\/\d{4})/i);
      if (mar) return <Link key={i} to={`/marches/${refUrl(mar[1])}`} className="tampon text-umber hover:bg-umber-soft">{inner}</Link>;
      return <span key={i} className="tampon text-ink-2">{inner}</span>;
    }
    return <Fragment key={i}>{p}</Fragment>;
  });
}

function Controles({ c }: { c: any }) {
  const { t } = useApp();
  if (!c) return null;
  if (c.mode === "refus") return <Pastille ton="stamp" icone={<ShieldCheck size={13} />}>{t("refus")}</Pastille>;
  if (c.mode === "degrade") return <Pastille ton="saffron" icone={<CircleAlert size={13} />}>{t("mode_degrade")}</Pastille>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {c.mode === "sur" && <Pastille ton="saffron" icone={<ShieldCheck size={13} />}>{t("mode_sur")}</Pastille>}
      <Pastille ton={c.nombres_verifies ? "olive" : "saffron"} icone={c.nombres_verifies ? <Check size={13} /> : <CircleAlert size={13} />}>
        {t("chiffres_verifies")}
      </Pastille>
      <Pastille ton={c.citations_verifiees ? "olive" : "saffron"} icone={c.citations_verifiees ? <Check size={13} /> : <CircleAlert size={13} />}>
        {t("citations_verifiees")}
      </Pastille>
      {c.corrigee && <Pastille ton="steel">Corrigée après contrôle</Pastille>}
      {c.injection_detectee && <Pastille ton="stamp">Instruction suspecte ignorée</Pastille>}
    </div>
  );
}

function Pastille({ children, ton, icone }: { children: ReactNode; ton: string; icone?: ReactNode }) {
  const c: Record<string, string> = { olive: "text-olive bg-olive-soft", saffron: "text-saffron bg-saffron-soft",
    stamp: "text-stamp bg-stamp-soft", steel: "text-steel bg-steel-soft" };
  return <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11.5px] font-medium ${c[ton]}`}>{icone}{children}</span>;
}

/** Les données réelles nécessaires à un graphique de la conversation (chargées seulement pour la source demandée). */
function useDonneesGraphique(source: Def["source"]): { d: Donnees | null; n: number } {
  const { donnees: marches } = useDonnees<LigneMarche[]>(source === "marches" ? "/api/marches" : null);
  const { donnees: echeances } = useDonnees<Echeance[]>(source === "echeances" ? "/api/alertes?horizon=120" : null);
  const { donnees: plan } = useDonnees<any>(source === "plan" ? "/api/plan" : null);
  const { donnees: tafi } = useDonnees<any>(source === "lots" ? "/api/tableau-afi" : null);
  return useMemo(() => {
    const vide: Donnees = { marches: [], echeances: [], plan: [], lots: [] };
    if (source === "marches" && marches) { const x = marches.filter((m) => !m.simule); return { d: { ...vide, marches: x }, n: x.length }; }
    if (source === "echeances" && echeances) { const x = echeances.filter((e) => !e.simule); return { d: { ...vide, echeances: x }, n: x.length }; }
    if (source === "plan" && plan) return { d: { ...vide, plan: plan.lignes ?? [] }, n: (plan.lignes ?? []).length };
    if (source === "lots" && tafi) { const x = (tafi.lignes ?? []).filter((r: any) => r.reference); return { d: { ...vide, lots: x }, n: x.length }; }
    return { d: null, n: 0 };
  }, [source, marches, echeances, plan, tafi]);
}

/** Réponse « graphique » de Rafik : aperçu, choix du type et du regroupement, ajout au tableau de bord. */
function MessageGraphique({ g }: { g: NonNullable<Msg["graphique"]> }) {
  const { langue, session, notifier, setChatOuvert } = useApp();
  const nav = useNavigate();
  const ar = langue === "ar";
  const [def, setDef] = useState<Def>(g.def);
  const [type, setType] = useState<Def["type"] | null>(g.typeExplicite);
  const [ajoute, setAjoute] = useState(false);
  const { d, n } = useDonneesGraphique(def.source);
  const src = SOURCES[def.source];
  const items = d ? regrouper(def, d) : [];
  const typeVoulu = type ?? typeParDefaut(def.dimension, items.length);
  // un anneau au-delà de 6 parts n'est plus lisible : affiché en barres, et on le dit
  const tropDeParts = typeVoulu === "anneau" && items.length > 6;
  const typeAffiche = tropDeParts ? "barres" : typeVoulu;
  const mesure = src.mesures[def.mesure];
  const fmt = (v: number) => (mesure?.montant ? millions(v) : String(Math.round(v * 10) / 10));
  const total = items.reduce((a, i) => a + i.valeur, 0);
  const titre = `${mesure?.lib ?? ""} par ${(src.dimensions[def.dimension]?.lib ?? "").toLowerCase()}`;
  const visuel: Def = { ...def, type: typeAffiche, titre };
  const types: [Def["type"], typeof BarChart3, string][] = [["barres", BarChart3, ar ? "أشرطة" : "Barres"],
    ["colonnes", Columns3, ar ? "أعمدة" : "Colonnes"], ["anneau", Donut, ar ? "حلقة" : "Anneau"]];
  return (
    <div className="zone-graphique overflow-hidden rounded-2xl border border-line bg-panel shadow-[var(--shadow-doux)]">
      <div className="flex items-start justify-between gap-2 border-b border-line bg-[linear-gradient(180deg,var(--color-steel-soft),transparent)] px-4 py-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-afi-2">{ar ? "رسم بياني" : "Graphique"} · {src.lib}</p>
          <p className="text-[15px] font-semibold leading-snug text-ink">{titre}</p>
        </div>
        <div className="flex shrink-0 overflow-hidden rounded-lg border border-line-2 bg-panel" role="group" aria-label={ar ? "نوع الرسم" : "Type de graphique"}>
          {types.map(([k, I, lib]) => (
            <button key={k} type="button" onClick={() => setType(k)} aria-pressed={typeAffiche === k} title={lib}
              className={`p-1.5 ${typeAffiche === k ? "bg-afi text-white" : "text-ink-3 hover:bg-paper hover:text-ink"}`}><I size={15} /></button>
          ))}
        </div>
      </div>
      <div className="px-4 py-4">
        {!d ? <div className="squelette h-40 rounded-xl" /> : <RenduVisuel key={typeAffiche + def.dimension} def={visuel} d={d} />}
        {tropDeParts && <p className="mt-2 text-[12px] text-ink-3">{ar ? `${items.length} قيمة : عرض بالأشرطة لأنه أوضح من الحلقة.`
          : `${items.length} valeurs : affiché en barres, plus lisible qu'un anneau.`}</p>}
      </div>
      {d && items.length >= 2 && (
        <p className="mx-4 mb-3 rounded-lg bg-paper px-3 py-2 text-[13px] text-ink-2" dir="auto">
          <Sparkles size={13} className="me-1 inline text-afi-2" />
          {ar ? <>في المقدمة : <b>{items[0].libelle}</b> ({fmt(items[0].valeur)}، {Math.round((items[0].valeur / (total || 1)) * 100)} %) من مجموع {fmt(total)}.</>
            : <>En tête : <b>{items[0].libelle}</b> ({fmt(items[0].valeur)}, soit {Math.round((items[0].valeur / (total || 1)) * 100)} % du total de {fmt(total)}).</>}
        </p>
      )}
      <div className="space-y-2 border-t border-line px-4 py-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[12px] text-ink-3">{ar ? "تجميع حسب :" : "Regrouper par :"}</span>
          {[def.dimension, ...Object.keys(src.dimensions).filter((x) => x !== def.dimension)].map((k) => (
            <button key={k} type="button" onClick={() => setDef({ ...def, dimension: k })} aria-pressed={k === def.dimension}
              className={`rounded-full border px-2.5 py-0.5 text-[12px] ${k === def.dimension ? "border-afi-2 bg-steel-soft font-medium text-afi" : "border-line-2 text-ink-2 hover:border-afi-2"}`}>
              {src.dimensions[k].lib}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <button type="button" disabled={ajoute || items.length < 2}
            onClick={() => { ajouterVisuel(session?.utilisateur.id, visuel); setAjoute(true); notifier(ar ? "أضيف الرسم إلى لوحتك" : "Graphique ajouté à « Mes visuels »"); }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-afi px-3 py-1.5 text-[13px] font-medium text-white hover:bg-ink disabled:opacity-50">
            {ajoute ? <Check size={14} /> : <Plus size={14} />} {ajoute ? (ar ? "أضيف" : "Ajouté") : (ar ? "إضافة إلى لوحتي" : "Ajouter à mes visuels")}
          </button>
          <button type="button" onClick={() => { nav("/analyses#mes-visuels"); if (window.innerWidth < 1024) setChatOuvert(false); }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line-2 px-3 py-1.5 text-[13px] text-ink-2 hover:border-ink hover:text-ink">
            <LayoutDashboard size={14} /> {ar ? "التحاليل" : "Voir les analyses"}
          </button>
        </div>
        <p className="text-[11.5px] text-ink-3" dir="auto">
          {ar ? `محتسب من المعطيات الحقيقية (${n} سطرا). لا يقدّر الذكاء الاصطناعي أي رقم.`
            : `Calculé par le moteur sur les données réelles (${n} lignes). Aucun chiffre n'est estimé par l'IA.`}
        </p>
      </div>
    </div>
  );
}

export function Rafik() {
  const { t, role, marcheCourant, question, setChatOuvert, chatLarge, setChatLarge, rafraichir, langue, session } = useApp();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [saisie, setSaisie] = useState("");
  const [occupe, setOccupe] = useState(false);
  const [session_id] = useState(() => Math.random().toString(36).slice(2));
  const bas = useRef<HTMLDivElement>(null);
  const champ = useRef<HTMLTextAreaElement>(null);
  const { donnees: sante } = useDonnees<any>("/api/sante");
  const ar = langue === "ar";
  const iaPrete = sante?.moteurs?.llm;

  useEffect(() => { bas.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [msgs]);
  useEffect(() => { if (question) envoyer(question.texte); }, [question?.n]); // eslint-disable-line
  // hauteur du champ de saisie ajustée au texte
  useEffect(() => {
    const c = champ.current;
    if (!c) return;
    c.style.height = "auto";
    if (!saisie) { c.style.height = ""; c.style.overflowY = "hidden"; return; }
    c.style.height = `${Math.min(160, c.scrollHeight)}px`;
    c.style.overflowY = c.scrollHeight > 160 ? "auto" : "hidden";
  }, [saisie]);

  const maj = (f: (m: Msg) => Msg) => setMsgs((ms) => ms.map((m, i) => (i === ms.length - 1 ? f(m) : m)));

  async function envoyer(texte: string) {
    const q = texte.trim();
    if (!q || occupe) return;
    setSaisie("");
    // Graphique demandé : calculé ici, sur les données réelles, sans passer par le modèle de langue.
    if (estDemandeGraphique(q)) {
      const g = interpreterDemande(q);
      setMsgs((ms) => [...ms, { role: "user", texte: q }, { role: "assistant", graphique: g,
        texte: ar ? "تفضل، هذا الرسم البياني محتسب من المعطيات الحقيقية. يمكنك تغيير النوع أو التجميع :"
          : "Voici le graphique, calculé sur les données réelles. Vous pouvez changer le type ou le regroupement :" }]);
      return;
    }
    setOccupe(true);
    const historique = msgs.filter((m) => !m.en_cours && !m.graphique).slice(-8).map((m) => ({ role: m.role, content: m.texte }));
    const t0 = Date.now();
    setMsgs((ms) => [...ms, { role: "user", texte: q }, { role: "assistant", texte: "", etapes: [], en_cours: true, debut: t0 }]);
    try {
      const rep = await fetch("/api/chat", {
        method: "POST", headers: { "Content-Type": "application/json", ...entetesSession(), "X-Rafik-Role": role },
        body: JSON.stringify({ message: q, historique, contexte: { marche: marcheCourant }, session_id }),
      });
      if (!rep.ok || !rep.body) throw new Error(`Erreur ${rep.status}`);
      const lecteur = rep.body.getReader();
      const dec = new TextDecoder();
      let tampon = "";
      for (;;) {
        const { value, done } = await lecteur.read();
        if (done) break;
        tampon += dec.decode(value, { stream: true });
        const evts = tampon.split("\n\n");
        tampon = evts.pop() ?? "";
        for (const brut of evts) {
          const ligne = brut.replace(/^data: /, "");
          if (!ligne.trim()) continue;
          const e = JSON.parse(ligne);
          if (e.type === "etape") maj((m) => ({ ...m, etapes: [...(m.etapes ?? []), { outil: e.outil, libelle: e.libelle, t: Date.now() }] }));
          else if (e.type === "delta") maj((m) => ({ ...m, texte: m.texte + e.texte }));
          else if (e.type === "reponse") maj((m) => ({ ...m, texte: e.texte, sources: e.sources, controles: e.controles,
            propositions: e.propositions, documents: e.documents, echange_id: e.echange_id, suites: e.suites ?? [], en_cours: false }));
        }
      }
    } catch {
      maj((m) => ({ ...m, en_cours: false, texte: t("erreur_reseau"), controles: { mode: "degrade" } }));
    } finally {
      maj((m) => ({ ...m, en_cours: false, fin: m.fin ?? Date.now() }));
      setOccupe(false);
      champ.current?.focus();
    }
  }

  async function confirmer(idx: number, p: Proposition, k: number) {
    try {
      await api.post(`/api/marches/${refUrl(p.reference)}/evenements`,
        { type: p.type, date: p.date, detail: p.detail ?? "Enregistré depuis la conversation avec Rafik", confirme: true });
      setMsgs((ms) => ms.map((m, i) => (i === idx ? { ...m, confirmees: { ...m.confirmees, [k]: "ok" } } : m)));
      rafraichir();
    } catch (e: any) {
      setMsgs((ms) => ms.map((m, i) => (i === idx ? { ...m, confirmees: { ...m.confirmees, [k]: e.message } } : m)));
    }
  }

  const exemples = EXEMPLES[ar ? "ar" : "fr"][marcheCourant ? "marche" : "general"];
  const prenom = session?.utilisateur.nom.split(" ")[0] ?? "";

  return (
    <aside className="flex h-full flex-col bg-panel" aria-label="Rafik">
      <header className="relative flex items-center gap-3 overflow-hidden border-b border-line px-4 py-3">
        <div className="bandeau-afi absolute inset-x-0 top-0 h-[3px]" aria-hidden />
        <RafikAvatar taille={42} etat={occupe ? "occupe" : iaPrete === false ? "hors" : "pret"} anneau />
        <div className="min-w-0 flex-1">
          <p className="text-[15.5px] font-bold leading-tight text-ink">Rafik</p>
          <p className="truncate text-[12px] text-ink-3">
            {occupe ? (ar ? "رفيق يحضّر الجواب…" : "Rafik rédige sa réponse…")
              : marcheCourant ? (ar ? `الملف المفتوح : الصفقة ${marcheCourant}` : `Dossier ouvert : marché ${marcheCourant}`)
              : iaPrete === false ? (ar ? "دون ذكاء اصطناعي : أجوبة المحرك" : "IA indisponible : réponses du moteur")
              : (ar ? "مساعد الصفقات العمومية · يساعد ولا يقرر" : "Assistant marchés publics · il assiste, il ne décide pas")}
          </p>
        </div>
        {msgs.length > 0 && (
          <button onClick={() => setMsgs([])} className="rounded-lg p-1.5 text-ink-3 hover:bg-paper hover:text-ink" title={t("nouvelle_conversation")} aria-label={t("nouvelle_conversation")}>
            <RotateCcw size={16} />
          </button>
        )}
        <button onClick={() => setChatLarge(!chatLarge)} className="hidden rounded-lg p-1.5 text-ink-3 hover:bg-paper hover:text-ink lg:block"
          title={chatLarge ? (ar ? "تصغير" : "Réduire") : (ar ? "توسيع" : "Agrandir")} aria-label={chatLarge ? "Réduire" : "Agrandir"}>
          {chatLarge ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
        </button>
        <button onClick={() => setChatOuvert(false)} className="rounded-lg p-1.5 text-ink-3 hover:bg-paper hover:text-ink" aria-label={t("fermer")}>
          <X size={18} />
        </button>
      </header>

      <div className="defilement-fin flex-1 space-y-5 overflow-y-auto bg-[linear-gradient(180deg,#f7f9fb,#ffffff_240px)] px-4 py-5" aria-live="polite">
        {msgs.length === 0 && (
          <div className="fondu space-y-5">
            <div className="flex flex-col items-center pt-2 text-center">
              <RafikAvatar taille={92} anneau etat={iaPrete === false ? "hors" : "pret"} />
              <p className="mt-3 text-[18px] font-bold text-ink">{ar ? `مرحبا ${prenom}` : `Bonjour ${prenom}`} <span className="vague">👋</span></p>
              <p className="mt-1 max-w-sm text-[13.5px] leading-relaxed text-ink-2" dir="auto">
                {ar ? "أنا رفيق. اسألني عن قاعدة أو أجل أو لجنة أو صفقة، أو اطلب رسما بيانيا. كل جواب يذكر مصدره، والحسابات يجريها المحرك."
                  : "Je suis Rafik. Posez-moi une question sur une règle, un délai, une commission ou un marché — ou demandez-moi un graphique. Chaque réponse cite sa source ; les calculs sont faits par le moteur."}
              </p>
            </div>
            <div>
              <p className="mb-2 text-[11.5px] font-semibold uppercase tracking-wide text-ink-3">{ar ? "أسئلة" : "Questions"}</p>
              <div className="flex flex-col gap-2">
                {exemples.map((x) => (
                  <button key={x} onClick={() => envoyer(x)} dir="auto"
                    className="rounded-xl border border-line bg-panel px-3.5 py-2.5 text-start text-[13.5px] text-ink-2 shadow-[var(--shadow-doux)] transition-all hover:-translate-y-px hover:border-afi-2 hover:text-ink">
                    {x}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-2 text-[11.5px] font-semibold uppercase tracking-wide text-ink-3">{ar ? "رسوم بيانية" : "Graphiques"}</p>
              <div className="flex flex-wrap gap-2">
                {SUGGESTIONS_GRAPHIQUES[ar ? "ar" : "fr"].map((x) => (
                  <button key={x} onClick={() => envoyer(x)} dir="auto"
                    className="inline-flex items-center gap-1.5 rounded-full border border-afi-2/30 bg-steel-soft/60 px-3 py-1.5 text-[12.5px] font-medium text-afi hover:bg-steel-soft">
                    <BarChart3 size={13} /> {x}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {msgs.map((m, i) => m.role === "user" ? (
          <div key={i} className="apparaitre flex justify-end">
            <p dir="auto" className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-ee-md bg-[linear-gradient(135deg,var(--color-afi),var(--color-afi-2))] px-3.5 py-2.5 text-[14.5px] text-white shadow-[0_6px_16px_-10px_rgb(23_89_139/.8)]">{m.texte}</p>
          </div>
        ) : (
          <div key={i} className="apparaitre flex gap-2.5">
            <RafikAvatar taille={30} className="mt-0.5" />
            <div className="min-w-0 flex-1 space-y-2">
              {!!m.etapes?.length && <Progression m={m} />}
              {m.en_cours && !m.texte && !m.etapes?.length && (
                <div className="inline-flex items-center gap-1 rounded-2xl rounded-ss-md bg-paper px-4 py-3" aria-label="Rafik réfléchit">
                  {[0, 0.2, 0.4].map((d) => <span key={d} className="point-attente h-2 w-2 rounded-full bg-afi-2" style={{ animationDelay: `${d}s` }} />)}
                </div>
              )}
              {m.texte && (
                <div className="rounded-2xl rounded-ss-md border border-line bg-panel px-4 py-3 shadow-[var(--shadow-doux)]">
                  <Reponse texte={m.texte} />
                </div>
              )}
              {m.graphique && <MessageGraphique g={m.graphique} />}
              {!m.en_cours && m.controles && (
                <div className="space-y-2 pt-0.5">
                  <Controles c={m.controles} />
                  {!!m.propositions?.length && m.propositions.map((p, k) => (
                    <div key={k} className="rounded-xl border border-saffron/50 bg-saffron-soft/60 p-3 text-[13.5px]">
                      <p className="font-medium text-ink">
                        {ar
                          ? <>للتأكيد : تسجيل «{p.libelle}» بتاريخ <span className="tnum">{p.date.split("-").reverse().join("/")}</span> للصفقة {p.reference}</>
                          : <>À confirmer : enregistrer « {p.libelle} » le {p.date.split("-").reverse().join("/")} pour le marché {p.reference}</>}
                        {" "}{p.simule && <Simule />}</p>
                      {p.detail && <p className="text-ink-2" dir="auto">{p.detail}</p>}
                      <p className="mt-1 text-[12.5px] text-ink-3">{ar
                        ? "لا يُسجَّل أي شيء قبل تأكيدك، ثم تُعاد احتساب الآجال."
                        : "Rien n'est enregistré tant que vous ne confirmez pas. Les échéances seront recalculées."}</p>
                      <div className="mt-2">
                        {m.confirmees?.[k] === "ok" ? <span className="text-olive">{ar ? "تم التسجيل وأعيد احتساب الآجال." : "Enregistré. Échéances recalculées."}</span>
                          : m.confirmees?.[k] ? <span className="text-stamp">{m.confirmees[k]}</span>
                          : <Bouton onClick={() => confirmer(i, p, k)} disabled={role !== "agent_marches"}
                              title={role !== "agent_marches" ? "Seul un agent des marchés peut enregistrer une étape" : undefined}>
                              {t("confirmer")}</Bouton>}
                      </div>
                    </div>
                  ))}
                  {!!m.documents?.length && m.documents.map((d, k) => (
                    <a key={k} href={lienApi(d.url)} target="_blank" rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-lg border border-line-2 bg-panel px-3 py-1.5 text-[13.5px] hover:border-ink">
                      <FileText size={15} /> Ouvrir le projet de PV ({d.reference}) — projet à valider
                    </a>
                  ))}
                  {!!m.sources?.length && (
                    <details className="text-[12.5px] text-ink-2">
                      <summary className="cursor-pointer text-ink-3 hover:text-ink">{t("sources")} ({m.sources.length})</summary>
                      <ul className="mt-1 space-y-0.5 ps-4">
                        {m.sources.map((s, k) => <li key={k}>{s.reference}{s.simule ? " (SIMULÉ)" : ""}</li>)}
                      </ul>
                    </details>
                  )}
                  {!!m.suites?.length && i === msgs.length - 1 && (
                    <div className="space-y-1.5 pt-1">
                      <p className="text-[12px] font-medium text-ink-3">{ar ? "أسئلة للمتابعة" : "Pour aller plus loin"}</p>
                      {m.suites.map((q) => (
                        <button key={q} type="button" onClick={() => envoyer(q)} disabled={occupe} dir="auto"
                          className="block w-full rounded-xl border border-line bg-panel px-3 py-2 text-start text-[13.5px] text-ink-2 hover:border-afi-2 hover:bg-steel-soft/50 hover:text-ink disabled:opacity-50">
                          {q}
                        </button>
                      ))}
                    </div>
                  )}
                  {m.echange_id && <Signaler id={m.echange_id} />}
                </div>
              )}
            </div>
          </div>
        ))}
        <div ref={bas} />
      </div>

      <form onSubmit={(e) => { e.preventDefault(); envoyer(saisie); }} className="border-t border-line bg-panel p-3">
        <div className="flex items-end gap-2 rounded-2xl border border-line-2 bg-panel px-2 py-1.5 shadow-[var(--shadow-doux)] transition-shadow focus-within:border-afi-2 focus-within:shadow-[0_0_0_4px_rgb(10_111_169/.12)]">
          <button type="button" onClick={() => { setSaisie(ar ? "رسم بياني لـ " : "Graphique des "); champ.current?.focus(); }}
            title={ar ? "طلب رسم بياني" : "Demander un graphique"} aria-label={ar ? "طلب رسم بياني" : "Demander un graphique"}
            className="mb-0.5 rounded-xl p-2 text-afi-2 hover:bg-steel-soft"><BarChart3 size={17} /></button>
          <textarea ref={champ} value={saisie} onChange={(e) => setSaisie(e.target.value)} rows={1} dir="auto"
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); envoyer(saisie); } }}
            placeholder={ar ? "سؤالك، أو « رسم بياني لـ … »" : "Votre question, ou « graphique des … »"} aria-label={t("ecrire")} lang={langue}
            className="max-h-40 min-w-0 flex-1 resize-none overflow-hidden bg-transparent px-1 py-2 text-[14.5px] leading-5 outline-none placeholder:truncate placeholder:text-ink-3" />
          <button type="submit" disabled={occupe || !saisie.trim()} aria-label={t("envoyer")}
            className="mb-0.5 flex h-9 w-9 items-center justify-center rounded-xl bg-[linear-gradient(135deg,var(--color-afi),var(--color-afi-2))] text-white shadow-sm transition-transform hover:scale-105 disabled:scale-100 disabled:opacity-30">
            {occupe ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} className="rtl:-scale-x-100" />}
          </button>
        </div>
        <p className="mt-1.5 px-1 text-[11px] text-ink-3">{ar ? "Entrée للإرسال · Maj+Entrée لسطر جديد · رفيق يساعد ولا يقرر"
          : "Entrée pour envoyer · Maj+Entrée pour aller à la ligne · Rafik assiste, il ne décide pas"}</p>
      </form>
    </aside>
  );
}

function Signaler({ id }: { id: number }) {
  const { t } = useApp();
  const [ouvert, setOuvert] = useState(false);
  const [texte, setTexte] = useState("");
  const [fait, setFait] = useState(false);
  if (fait) return <p className="text-[12px] text-olive">Signalement enregistré dans le journal.</p>;
  if (!ouvert) return (
    <button onClick={() => setOuvert(true)} className="inline-flex items-center gap-1 text-[12px] text-ink-3 hover:text-stamp">
      <Flag size={12} /> {t("signaler")}
    </button>
  );
  return (
    <form className="flex gap-2" onSubmit={async (e) => {
      e.preventDefault();
      await api.post(`/api/echanges/${id}/signalement`, { commentaire: texte || "Réponse signalée comme erronée" });
      setFait(true);
    }}>
      <input value={texte} onChange={(e) => setTexte(e.target.value)} placeholder="Qu'est-ce qui est faux ?" autoFocus
        className="flex-1 rounded-lg border border-line-2 px-2 py-1 text-[13px]" />
      <Bouton type="submit" ton="contour">Envoyer</Bouton>
    </form>
  );
}

/** Étapes de Rafik : chaque étape avec sa durée, chronomètre pendant le traitement, temps total à la fin. */
function Progression({ m }: { m: Msg }) {
  const { langue } = useApp();
  const [, setTic] = useState(0);
  useEffect(() => {
    if (!m.en_cours) return;
    const t = window.setInterval(() => setTic((x) => x + 1), 200);
    return () => clearInterval(t);
  }, [m.en_cours]);
  const etapes = m.etapes ?? [];
  const sec = (ms: number) => `${(ms / 1000).toLocaleString(langue === "ar" ? "ar-TN" : "fr-FR", { maximumFractionDigits: 1, minimumFractionDigits: 1 })} s`;
  const fin = m.en_cours ? Date.now() : m.fin ?? Date.now();
  const total = m.debut ? fin - m.debut : null;
  return (
    <div className="rounded-xl border border-line bg-paper/70 px-3 py-2">
      <ol className="space-y-1 text-[12.5px] text-ink-2">
        {etapes.map((e, k) => {
          const courante = m.en_cours && k === etapes.length - 1 && !m.texte;
          const debut = e.t ?? m.debut ?? fin;
          const suivant = etapes[k + 1]?.t ?? (courante ? Date.now() : (m.texte ? debut : fin));
          return (
            <li key={k} className="flex items-center gap-1.5">
              {courante ? <Loader2 size={13} className="animate-spin text-afi-2" /> : <Check size={13} className="text-olive" />}
              <span className={`flex-1 ${courante ? "font-medium text-ink" : ""}`}>{langue === "ar" ? ETAPES_AR[e.outil] ?? e.libelle : e.libelle}</span>
              {e.t && <span className="text-[11.5px] text-ink-3 tnum">{sec(Math.max(0, suivant - debut))}</span>}
            </li>
          );
        })}
      </ol>
      {total != null && (
        <div className="mt-1.5 flex items-center gap-2 border-t border-line pt-1.5 text-[11.5px] text-ink-3">
          <span className="h-1 flex-1 overflow-hidden rounded-full bg-line">
            <span className={`block h-full rounded-full transition-[width] duration-500 ${m.en_cours ? "animate-pulse bg-afi-2" : "bg-olive"}`}
              style={{ width: m.en_cours ? `${Math.min(92, 15 + etapes.length * 20)}%` : "100%" }} />
          </span>
          <span className="tnum">{m.en_cours ? (langue === "ar" ? "جار…" : "En cours…") : (langue === "ar" ? "المدة" : "Total")} {sec(total)}</span>
        </div>
      )}
    </div>
  );
}
