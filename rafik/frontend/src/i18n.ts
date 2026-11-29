// Libellés de l'interface en français et en arabe. Les contenus métier (objets des marchés, articles) gardent
// leur langue d'origine ; les libellés arabes des règles et des commissions viennent de l'API.

export type Langue = "fr" | "ar";

const FR = {
  app_sous_titre: "Marchés publics de l'AFI",
  nav_tableau: "Tableau de bord", nav_marches: "Marchés", nav_echeances: "Échéances", nav_textes: "Textes",
  nav_regles: "Règles et délais", nav_journal: "Journal",
  role: "Rôle", aujourd_hui: "Date de référence", demander: "Demander à Rafik", fermer: "Fermer",
  a_traiter: "À traiter", a_traiter_vide: "Aucune échéance dépassée ni proche.",
  points_a_verifier: "Points à vérifier", portefeuille: "Où en sont les consultations",
  inclure_simules: "Inclure les marchés simulés", echeances: "Échéances", lots: "Lots", evenements: "Dossier",
  voir_calcul: "Voir le calcul", masquer_calcul: "Masquer le calcul", source: "Source",
  enregistrer_evenement: "Enregistrer une étape", projet_pv: "Projet de PV d'ouverture",
  confirmer: "Confirmer l'enregistrement", annuler: "Annuler", simule: "SIMULÉ",
  nature_deduite: "nature déduite de l'intitulé", recherche_textes: "Chercher dans les textes",
  lire_a_la_date: "Version en vigueur le", articles: "Articles", ecrire: "Écrivez votre question en français, en arabe ou en tunisien…",
  envoyer: "Envoyer", nouvelle_conversation: "Nouvelle conversation", signaler: "Signaler une erreur",
  chiffres_verifies: "Chiffres vérifiés", citations_verifiees: "Citations vérifiées", mode_sur: "Mode sûr",
  mode_degrade: "Sans IA", refus: "Action réservée", sources: "Sources", reinit: "Réinitialiser la démonstration",
  aucun_resultat: "Aucun résultat.", chargement: "Chargement…", erreur_reseau: "Le serveur Rafik ne répond pas. Vérifiez qu'il est lancé (port 8010).",
  onglet_accueil: "Accueil", onglet_synthese: "Analyses", onglet_tableau_afi: "Tableau de suivi AFI", onglet_plan: "Plan prévisionnel",
  donnees_a_jour: "Données mises à jour", donnees_source: "Données", version: "version",
  mes_actions: "Actions à mener", en_retard: "En retard", cette_semaine: "Cette semaine", ce_mois: "Dans les 30 jours",
  plus_tard: "Plus tard", ouvrir_dossier: "Ouvrir le dossier", enregistrer_etape: "Enregistrer l'étape",
  tout: "Tout", rechercher: "Rechercher", admin_donnees: "Admin des données",
};

const AR: typeof FR = {
  app_sous_titre: "الصفقات العمومية للوكالة العقارية الصناعية",
  nav_tableau: "لوحة القيادة", nav_marches: "الصفقات", nav_echeances: "الآجال", nav_textes: "النصوص",
  nav_regles: "القواعد والآجال", nav_journal: "السجل",
  role: "الصفة", aujourd_hui: "تاريخ المرجع", demander: "اسأل رفيق", fermer: "إغلاق",
  a_traiter: "للمعالجة", a_traiter_vide: "لا توجد آجال منقضية أو قريبة.",
  points_a_verifier: "نقاط للتثبت", portefeuille: "أين وصلت الاستشارات",
  inclure_simules: "إدراج الصفقات الافتراضية", echeances: "الآجال", lots: "الأقساط", evenements: "الملف",
  voir_calcul: "عرض طريقة الاحتساب", masquer_calcul: "إخفاء طريقة الاحتساب", source: "المصدر",
  enregistrer_evenement: "تسجيل مرحلة", projet_pv: "مشروع محضر فتح العروض",
  confirmer: "تأكيد التسجيل", annuler: "إلغاء", simule: "افتراضي",
  nature_deduite: "طبيعة مستنتجة من العنوان", recherche_textes: "البحث في النصوص",
  lire_a_la_date: "النص الساري بتاريخ", articles: "الفصول", ecrire: "اكتب سؤالك بالعربية أو بالفرنسية أو بالدارجة…",
  envoyer: "إرسال", nouvelle_conversation: "محادثة جديدة", signaler: "الإبلاغ عن خطأ",
  chiffres_verifies: "أرقام متثبت منها", citations_verifiees: "مراجع متثبت منها", mode_sur: "وضع آمن",
  mode_degrade: "دون ذكاء اصطناعي", refus: "قرار محجوز", sources: "المصادر", reinit: "إعادة ضبط العرض",
  aucun_resultat: "لا توجد نتائج.", chargement: "جاري التحميل…", erreur_reseau: "خادم رفيق لا يستجيب.",
  onglet_accueil: "الاستقبال", onglet_synthese: "التحاليل", onglet_tableau_afi: "جدول متابعة الصفقات", onglet_plan: "المخطط التقديري",
  donnees_a_jour: "تم تحيين المعطيات", donnees_source: "المعطيات", version: "نسخة",
  mes_actions: "إجراءات للقيام بها", en_retard: "متأخرة", cette_semaine: "هذا الأسبوع", ce_mois: "خلال 30 يوما",
  plus_tard: "لاحقا", ouvrir_dossier: "فتح الملف", enregistrer_etape: "تسجيل المرحلة",
  tout: "الكل", rechercher: "بحث", admin_donnees: "إدارة المعطيات",
};

export const DICT = { fr: FR, ar: AR };
export type Cle = keyof typeof FR;
