// « Rafik, fais-moi un graphique… » : la demande (français, arabe, tunisien) est traduite en définition de visuel
// (données, mesure, regroupement, type). Les valeurs sont ensuite calculées par regrouper() sur les données réelles :
// l'IA n'invente aucun chiffre, et le choix fait est affiché pour que l'employé puisse le corriger d'un clic.
import { SOURCES, type Def, type Source } from "./Visuels";

// accents latins retirés ; l'arabe est recomposé (NFC) pour que « أ » reste une seule lettre
const norm = (s: string) => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").normalize("NFC").replace(/[’']/g, " ");

const DECLENCHEUR = new RegExp([
  "\\bgraph", "\\bchart", "diagramme", "\\bcourbe", "camembert", "histogramme", "visualis", "\\bvisuel", "\\bdessine",
  "\\btrace\\b", "\\bplot", "\\brepartition", "\\banneau\\b", "\\bdonut", "\\bpie\\b", "\\bbarres\\b",
  "رسم", "مبيان", "بياني", "شارت", "قراف", "ڨراف", "grafik", "توزيع",
].join("|"));

/** La question demande-t-elle un graphique (plutôt qu'une réponse en texte) ? */
export const estDemandeGraphique = (texte: string) => DECLENCHEUR.test(norm(texte));

const t = (re: string) => new RegExp(re);
const SRC: [Source, RegExp][] = [
  ["lots", t("titulaire|attributaire|fournisseur|entreprise|societe|gagnant|صاحب|أصحاب|اصحاب|المزود|الشركة|الشركات|decision du (ca|conseil)|مجلس الإدارة")],
  ["plan", t("\\bplan\\b|previsionnel|المخطط|تقديري|التقديري|financement|تمويل|\\bbudget|\\bcout|كلفة|تكلفة|bailleur")],
  ["echeances", t("echeance|\\bdelai|retard|urgence|آجال|الآجال|اجال|أجل|متأخر|متاخر|\\bregle|قاعدة|القواعد")],
];
const MESURE: [string, RegExp, Source[]][] = [
  ["montant", t("montant|\\bdt\\b|dinar|valeur|مبلغ|مبالغ|قيمة|دينار|flous|9adech"), ["marches", "lots"]],
  ["cout", t("montant|\\bcout|budget|\\bdt\\b|dinar|valeur|كلفة|تكلفة|مبلغ|مبالغ|دينار"), ["plan"]],
  ["lots", t("nombre de lots|\\blots\\b|أقساط|الأقساط"), ["marches"]],
  ["a_verifier", t("a verifier|anomal|نقاط التثبت|للتثبت"), ["marches"]],
  ["alertes", t("alerte|تنبيه"), ["marches"]],
];
const DIMENSION: Record<Source, [string, RegExp][]> = {
  marches: [["procedure", t("procedure|إجراء|اجراء|الإجراءات|الاجراءات")], ["nature", t("nature|\\btype|طبيعة|نوع")],
    ["tentative", t("tentative|relance|إعادة|اعادة|معاد")], ["verifier", t("verifier|anomal|تثبت")],
    ["phase", t("phase|etape|statut|avancement|مرحلة|المراحل|المرحلة|وضعية")]],
  echeances: [["categorie", t("categorie|صنف|نوع")], ["regle", t("\\bregle|قاعدة|القواعد")], ["marche", t("marche|صفقة|الصفقات")],
    ["statut", t("urgence|statut|retard|استعجال|متأخر")]],
  plan: [["financement", t("financement|تمويل|bailleur|ممول")], ["procedure", t("procedure|إجراء|اجراء")],
    ["mois", t("\\bmois|calendrier|mensuel|month|شهر|الأشهر|اشهر|\\bdate")], ["lance", t("lance|realis|انطلق|منجز|انطلاق")],
    ["feuille", t("appel|consultation|feuille|طلبات العروض|الاستشارات|استشارة")]],
  lots: [["procedure", t("procedure|إجراء|اجراء")], ["statut", t("phase|statut|etape|مرحلة")], ["decision", t("decision|conseil|\\bca\\b|مجلس")],
    ["marche", t("par marche|حسب الصفقة")], ["titulaire", t("titulaire|attributaire|fournisseur|entreprise|societe|صاحب|الشركة|المزود")]],
};
const TYPE: [Def["type"], RegExp][] = [
  ["anneau", t("camembert|anneau|donut|\\bpie\\b|circulaire|repartition|proportion|دائري|حلقي|نسب|توزيع")],
  ["colonnes", t("colonne|histogramme|vertical|evolution|courbe|أعمدة|عمودي|تطور")],
  ["barres", t("barre|horizontal|classement|\\btop\\b|palmares|أشرطة|ترتيب")],
];

export interface DemandeGraphique { def: Def; typeExplicite: Def["type"] | null; alternatives: string[] }

/** Traduit la demande en visuel. Le regroupement est cherché d'abord après « par / selon / حسب ». */
export function interpreterDemande(texte: string): DemandeGraphique {
  const n = norm(texte);
  const source: Source = SRC.find(([, re]) => re.test(n))?.[0] ?? "marches";
  const src = SOURCES[source];
  const mesure = MESURE.find(([cle, re, srcs]) => srcs.includes(source) && cle in src.mesures && re.test(n))?.[0] ?? "nombre";
  const apres = n.split(/\b(?:par|selon|suivant|by|per)\b|حسب|بحسب/).slice(1).join(" ");
  const dims = DIMENSION[source];
  const dimension = (apres && dims.find(([, re]) => re.test(apres))?.[0]) || dims.find(([, re]) => re.test(n))?.[0]
    || Object.keys(src.dimensions)[0];
  const typeExplicite = TYPE.find(([, re]) => re.test(n))?.[0] ?? null;
  const titre = `${src.mesures[mesure].lib} par ${src.dimensions[dimension].lib.toLowerCase()}`;
  return {
    def: { id: "chat", source, mesure, dimension, type: typeExplicite ?? "barres", titre },
    typeExplicite,
    alternatives: Object.keys(src.dimensions).filter((d) => d !== dimension),
  };
}

/** Type affiché quand l'employé n'en a pas demandé : anneau pour peu de parts, colonnes pour les mois, sinon barres. */
export const typeParDefaut = (dimension: string, nbValeurs: number): Def["type"] =>
  dimension === "mois" ? "colonnes" : nbValeurs <= 6 ? "anneau" : "barres";

/** Suggestions de graphiques proposées dans la conversation (une par source de données). */
export const SUGGESTIONS_GRAPHIQUES = {
  fr: ["Graphique des marchés par phase", "Répartition des montants par titulaire", "Graphique du coût du plan par financement",
    "Graphique des échéances par urgence"],
  ar: ["رسم بياني للصفقات حسب المرحلة", "توزيع المبالغ حسب صاحب الصفقة", "رسم كلفة المخطط التقديري حسب التمويل",
    "رسم الآجال حسب درجة الاستعجال"],
};
