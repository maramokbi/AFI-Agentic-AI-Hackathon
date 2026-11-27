// Mise en forme des dates, montants, statuts et catégories (une catégorie = une couleur dans toute l'application).

export const date = (d?: string | null, langue = "fr") => {
  if (!d) return "—";
  const [a, m, j] = d.slice(0, 10).split("-").map(Number);
  return new Date(a, m - 1, j).toLocaleDateString(langue === "ar" ? "ar-TN" : "fr-FR",
    { day: "2-digit", month: "short", year: "numeric" });
};
export const dateCourte = (d?: string | null) => (d ? d.slice(0, 10).split("-").reverse().join("/") : "—");

export const montant = (x?: number | null) =>
  x == null ? "—" : `${x.toLocaleString("fr-FR", { minimumFractionDigits: 3, maximumFractionDigits: 3 })} DT`;

export const millions = (x?: number | null) =>
  x == null ? "—" : x >= 1e6 ? `${(x / 1e6).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} M DT`
    : `${Math.round(x / 1000).toLocaleString("fr-FR")} k DT`;

export const CATEGORIES: Record<string, { fr: string; ar: string; classe: string }> = {
  reglementaire: { fr: "Réglementaire", ar: "ترتيبي", classe: "text-steel bg-steel-soft" },
  interne: { fr: "Interne AFI", ar: "داخلي", classe: "text-olive bg-olive-soft" },
  contractuel: { fr: "Contractuel", ar: "تعاقدي", classe: "text-umber bg-umber-soft" },
  indicatif: { fr: "Indicatif", ar: "إرشادي", classe: "text-ink-2 bg-paper" },
  qualite: { fr: "Qualité des données", ar: "جودة البيانات", classe: "text-ink-2 bg-paper" },
};

export const STATUTS: Record<string, { fr: string; ar: string; classe: string; barre: string }> = {
  depasse: { fr: "Dépassé", ar: "منقضي", classe: "text-stamp bg-stamp-soft", barre: "bg-stamp" },
  echeance: { fr: "Aujourd'hui", ar: "اليوم", classe: "text-stamp bg-stamp-soft", barre: "bg-stamp" },
  rappel: { fr: "Bientôt", ar: "قريبا", classe: "text-saffron bg-saffron-soft", barre: "bg-saffron" },
  a_venir: { fr: "À venir", ar: "قادم", classe: "text-steel bg-steel-soft", barre: "bg-steel" },
  respecte: { fr: "Respecté", ar: "محترم", classe: "text-olive bg-olive-soft", barre: "bg-olive" },
  conforme: { fr: "Conforme", ar: "مطابق", classe: "text-olive bg-olive-soft", barre: "bg-olive" },
  non_conforme: { fr: "Non conforme", ar: "غير مطابق", classe: "text-stamp bg-stamp-soft", barre: "bg-stamp" },
  regularise_en_retard: { fr: "Fait en retard", ar: "أنجز متأخرا", classe: "text-saffron bg-saffron-soft", barre: "bg-saffron" },
  inactif: { fr: "Règle non activée", ar: "قاعدة غير مفعلة", classe: "text-ink-3 bg-paper", barre: "bg-line-2" },
  non_renseigne: { fr: "Non renseigné", ar: "غير مسجل", classe: "text-ink-3 bg-paper", barre: "bg-line-2" },
  attente_declencheur: { fr: "En attente du dossier complet", ar: "في انتظار اكتمال الملف", classe: "text-ink-2 bg-paper", barre: "bg-line-2" },
};

export const PHASES_ORDRE = ["programmation", "publicite", "ouverture", "evaluation", "controle", "attribution",
  "execution", "paiement", "cloture"];

export const jours = (n: number | null | undefined, langue = "fr") => {
  if (n == null) return "";
  if (langue === "ar") return n < 0 ? `منذ ${-n} يوما` : n === 0 ? "اليوم" : `بعد ${n} يوما`;
  return n < 0 ? `il y a ${-n} j` : n === 0 ? "aujourd'hui" : `dans ${n} j`;
};
