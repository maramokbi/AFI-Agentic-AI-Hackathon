"""Référentiel paramétrable : seuils de l'article 50, commissions, règles de délai, jours fériés.

Chaque règle porte sa catégorie (réglementaire, interne AFI, contractuelle, indicative), sa source exacte, son
événement déclencheur et son unité. Les chiffres réglementaires ont été relus dans le texte du décret (voir les tests
`test_referentiel.py` qui vérifient que chaque durée figure bien dans l'article cité).
"""
from __future__ import annotations

import datetime as dt

D = "D2014-1039"

SEUILS = [
    # catégorie, libellé FR, libellé AR, min, max
    ("travaux", "Travaux", "الأشغال", 200_000, 500_000),
    ("info", "Études et fournitures de biens ou services en informatique et technologies de la communication",
     "الدراسات والتزود بمواد وخدمات في مجال الإعلامية وتكنولوجيا الاتصال", 100_000, 200_000),
    ("fournitures_autres", "Fournitures de biens ou services dans les autres secteurs",
     "التزود بمواد وخدمات في القطاعات الأخرى", 100_000, 300_000),
    ("etudes_autres", "Études dans les autres secteurs", "الدراسات في القطاعات الأخرى", 50_000, 100_000),
]

# nature d'un marché → catégorie de l'article 50
CATEGORIE_ART50 = {
    "travaux": "travaux",
    "fournitures_info": "info",
    "etudes_info": "info",
    "fournitures_autres": "fournitures_autres",
    "services_autres": "fournitures_autres",
    "etudes": "etudes_autres",
}

COMMISSIONS = [
    ("achats_specifique", "Commission d'achats spécifique aux marchés à procédure simplifiée",
     "لجنة الشراءات الخاصة بالصفقات الخاضعة للإجراءات المبسطة",
     "Ouverture et évaluation des offres des marchés à procédure simplifiée, proposition d'attribution ; examen des "
     "avenants et des litiges de ces marchés.", "Art. 51 — Décret 2014-1039",
     "Ne pas lui attribuer les compétences d'une commission de contrôle. Quorum : divergence entre le texte français "
     "(« tous ses membres ») et le texte arabe (« أغلبية أعضائها ») de la version disponible : à vérifier au JORT."),
    ("ouverture", "Commission permanente d'ouverture des offres", "اللجنة القارة لفتح العروض",
     "Ouvre les offres (procédure ordinaire) ; présidée par le représentant de l'acheteur public.",
     "Art. 58 — Décret 2014-1039",
     "Ne pas lui attribuer l'évaluation, qui relève de la commission d'évaluation."),
    ("evaluation", "Commission d'évaluation des offres", "لجنة تقييم العروض",
     "Analyse les offres selon la méthodologie insérée dans les cahiers des charges et établit le rapport "
     "d'évaluation.", "Art. 63 — Décret 2014-1039",
     "Le rapport est établi et signé par ses membres ; Rafik ne s'y substitue pas."),
    ("controle_interne", "Commission interne de contrôle des marchés publics (de l'entreprise publique)",
     "لجنة المراقبة الداخلية للصفقات العمومية",
     "Examine les dossiers soumis à son contrôle et émet ses avis ; composition fixée par l'article 161.",
     "Art. 157 et 161 — Décret 2014-1039",
     "La commission de contrôle compétente dépend des seuils de compétence en vigueur (non paramétrés : décision de "
     "l'AFI à fournir). Le tableau de l'AFI mentionne la « Commission interne de contrôle des marchés »."),
    ("conseil_administration", "Conseil d'administration", "مجلس الإدارة",
     "Pour les entreprises publiques, l'avis des commissions de contrôle est consultatif ; le conseil peut passer "
     "outre dans les conditions de l'article 163.", "Art. 163 — Décret 2014-1039",
     "Statut juridique de l'AFI au regard des articles 162 et 163 à confirmer par l'AFI."),
]

# code, intitulé FR, intitulé AR, phase, catégorie, source, article, déclencheur, clôture, sens, durée, unité,
# condition, sujet, rappel, actif, statut, note
REGLES = [
    ("PUB_AO_30J", "Publication de l'avis d'appel d'offres au moins 30 jours avant la date limite de réception",
     "نشر إعلان الدعوة إلى المنافسة 30 يوما على الأقل قبل التاريخ الأقصى لقبول العروض",
     "publicite", "reglementaire", "Art. 53 — Décret 2014-1039 (version modifiée par le décret 2018-416)", 53,
     "publication_tuneps", "ouverture_plis", "min", 30, "jours", {"procedure": "ordinaire"}, "delai_publicite", 5, True,
     "valide", "Réduction possible à 15 jours en cas d'urgence dûment justifiée (même article). Le texte dit « jours » "
     "sans préciser « ouvrables » : calcul en jours calendaires, signalé."),
    ("PUB_SIMPLIFIEE", "Délai de réception des offres en procédure simplifiée : délai raisonnable fixé par l'acheteur public",
     "أجل قبول العروض في الإجراءات المبسطة : آجال معقولة يحددها المشتري العمومي",
     "publicite", "reglementaire", "Art. 51 — Décret 2014-1039", 51, "publication_tuneps", "ouverture_plis", "min", 0,
     "jours", {"procedure": "simplifiee"}, "delai_publicite_simplifiee", 0, False, "valide",
     "Aucune durée uniforme : le texte laisse l'acheteur public fixer un délai raisonnable. Rafik n'en invente pas."),
    ("INVIT_OUVERTURE", "Invitation des membres de la commission d'ouverture des offres",
     "استدعاء أعضاء لجنة فتح العروض", "ouverture", "reglementaire", "Art. 58 — Décret 2014-1039", 58,
     "ouverture_plis", "convocation_commission", "avant", 3, "ouvrables", {"procedure": "ordinaire"},
     "invitation_ouverture", 2, True, "valide",
     "Le texte précise « trois jours ouvrables » (le cahier des charges de Rafik dit « trois jours »)."),
    ("INVIT_ACHATS", "Invitation des membres de la commission d'achats spécifique avant l'ouverture",
     "استدعاء أعضاء لجنة الشراءات قبل فتح العروض", "ouverture", "reglementaire",
     "Cahier des charges de Rafik (section IV) — attribué à l'art. 51", 51, "ouverture_plis", "convocation_commission",
     "avant", 3, "ouvrables", {"procedure": "simplifiee"}, "invitation_achats", 2, False, "a_verifier",
     "À VÉRIFIER : le cahier des charges attribue cette règle à l'article 51, mais elle ne figure ni dans le texte "
     "français ni dans le texte arabe de l'article 51 de la version disponible. Règle désactivée jusqu'à vérification "
     "par l'administrateur juridique (texte modificatif ou manuel de procédures de l'AFI)."),
    ("EVAL_15J", "Établissement et transmission du rapport d'évaluation", "إعداد تقرير التقييم وإحالته",
     "evaluation", "interne", "Note de la Direction générale de l'AFI (référence et date à fournir)", None,
     "envoi_evaluation", "rapport_evaluation", "max", 15, "ouvrables", None, "delai_evaluation", 5, False,
     "en_attente_note",
     "Délai interne AFI, pas un délai du décret 2014-1039. Inactif tant que la note de la Direction générale n'est pas "
     "versée et validée (annexe 2.3 du cahier des charges). Le tableau Excel applique 15 jours calendaires."),
    ("VALIDITE_OFFRES", "Validité des offres (J120) : signature avant l'expiration",
     "صلوحية العروض (120 يوما) : الإمضاء قبل انقضائها", "attribution", "contractuel",
     "Cahier des charges de chaque marché — paramètre du tableau de suivi de l'AFI (J120)", None,
     "ouverture_plis", "signature", "max", 120, "jours", {"lendemain": True}, "validite_offres", 45, True, "valide",
     "Le décret ne fixe pas la durée de validité des offres (art. 76 y renvoie) : elle vient du cahier des charges. "
     "Paramètre repris du tableau AFI : 120 jours à compter du lendemain de l'ouverture, rappel à J120-45."),
    ("AVIS_CONTROLE_20J", "Avis de la commission de contrôle sur le rapport d'évaluation",
     "رأي لجنة مراقبة الصفقات بخصوص تقرير التقييم", "controle", "reglementaire", "Art. 72 — Décret 2014-1039", 72,
     "dossier_complet_controle", "avis_commission_controle", "max", 20, "jours", None, "delai_avis_controle", 5, True,
     "valide",
     "Le délai court à partir de la réception d'un dossier COMPLET (complétude constatée par un agent habilité), "
     "pas de la première transmission. Art. 168 : à défaut d'avis dans les 20 jours, l'avis est réputé favorable et "
     "l'acheteur public prend une décision écrite."),
    ("CAUTION_PROV_20J", "Restitution du cautionnement provisoire au titulaire",
     "إرجاع الضمان الوقتي لصاحب الصفقة", "attribution", "reglementaire", "Art. 76 — Décret 2014-1039", 76,
     "notification", "restitution_caution_provisoire", "max", 20, "jours", None, "caution_provisoire", 5, True, "valide",
     "Après constitution du cautionnement définitif, dans les vingt jours à partir de la notification du marché."),
    ("DELAI_EXECUTION", "Délai d'exécution contractuel", "أجل التنفيذ التعاقدي", "execution", "contractuel",
     "Marché (délai contractuel en jours) et ordre de service de commencement", 83,
     "ordre_service_commencement", "reception_provisoire", "max", 0, "jours", {"duree_du_marche": True},
     "delai_execution", 15, True, "valide", "Durée propre à chaque marché ; modifiable seulement par avenant (art. 83 à 87)."),
    ("CONSTAT_TRAVAUX_8J", "Constatation et acceptation du projet de décompte provisoire (travaux)",
     "معاينة وقبول مشروع الكشف الوقتي (أشغال)", "paiement", "reglementaire", "Art. 101 — Décret 2014-1039", 101,
     "depot_decompte", "acceptation_decompte", "max", 8, "jours", {"nature": "travaux"}, "constat_travaux", 3, True,
     "valide", "À partir du terme fixé par le marché ou, à défaut, de la demande du titulaire. Retard = intérêts moratoires."),
    ("CONSTAT_FOURN_15J", "Constatation des fournitures de biens et services", "معاينة التزود بالمواد والخدمات",
     "paiement", "reglementaire", "Art. 101 — Décret 2014-1039", 101, "livraison", "constatation", "max", 15, "jours",
     {"nature_pas": "travaux"}, "constat_fournitures", 5, True, "valide",
     "À partir de la date de livraison. Retard = intérêts moratoires."),
    ("MOTIFS_15J", "Notification des motifs empêchant l'acompte ou le paiement pour solde",
     "إعلام صاحب الصفقة بأسباب عدم الخلاص", "paiement", "reglementaire", "Art. 102 — Décret 2014-1039", 102,
     "constatation", "notification_motifs", "max", 15, "jours", None, "motifs_paiement", 5, False, "valide",
     "Seulement si des prestations constatées ne peuvent être payées. Retard = intérêts moratoires."),
    ("MANDATEMENT_30J", "Mandatement des sommes dues (ou acte qui en tient lieu)", "تأمير المبالغ المستحقة",
     "paiement", "reglementaire", "Art. 103 — Décret 2014-1039", 103, "constatation", "mandatement", "max", 30,
     "jours", None, "mandatement", 5, True, "valide",
     "45 jours pour les bâtiments civils réalisés par maître d'ouvrage délégué. Retard = intérêts moratoires."),
    ("PAIEMENT_15J", "Paiement par le comptable public ou l'agent habilité", "الخلاص من قبل المحاسب العمومي",
     "paiement", "reglementaire", "Art. 103 — Décret 2014-1039", 103, "mandatement", "paiement", "max", 15, "jours",
     None, "paiement", 5, True, "valide", "Sous réserve de la présentation de toutes les pièces justificatives."),
    ("REGL_DEF_90J", "Soumission du règlement définitif à la commission de contrôle compétente",
     "عرض الختم النهائي على لجنة مراقبة الصفقات", "cloture", "reglementaire", "Art. 104 — Décret 2014-1039", 104,
     "reception_definitive", "soumission_reglement_definitif", "max", 90, "jours", None, "reglement_definitif", 15,
     True, "valide", "À compter de la réception définitive."),
    ("REGL_DEF_20J", "Examen du règlement définitif par la commission de contrôle",
     "بت لجنة مراقبة الصفقات في ملف الختم النهائي", "cloture", "reglementaire", "Art. 104 — Décret 2014-1039", 104,
     "dossier_complet_reglement", "avis_reglement_definitif", "max", 20, "jours", None, "examen_reglement", 5, True,
     "valide", "À compter de la réception de toutes les pièces et éclaircissements requis."),
]

# Jours fériés : dates fixes (décret présidentiel n° 2021-223) ; fêtes religieuses = dates prévisionnelles à confirmer
JOURS_FERIES = [
    (dt.date(2026, 1, 1), "Jour de l'An", False), (dt.date(2026, 3, 20), "Fête de l'Indépendance", False),
    (dt.date(2026, 3, 21), "Aïd el-Fitr (prévisionnel)", True), (dt.date(2026, 3, 22), "Aïd el-Fitr, 2e jour (prévisionnel)", True),
    (dt.date(2026, 4, 9), "Journée des Martyrs", False), (dt.date(2026, 5, 1), "Fête du Travail", False),
    (dt.date(2026, 5, 27), "Aïd el-Idha (prévisionnel)", True), (dt.date(2026, 5, 28), "Aïd el-Idha, 2e jour (prévisionnel)", True),
    (dt.date(2026, 6, 16), "Ras el Am el Hijri (prévisionnel)", True), (dt.date(2026, 7, 25), "Fête de la République", False),
    (dt.date(2026, 8, 13), "Fête de la Femme", False), (dt.date(2026, 8, 25), "Mouled (prévisionnel)", True),
    (dt.date(2026, 10, 15), "Fête de l'Évacuation", False), (dt.date(2026, 12, 17), "Fête de la Révolution", False),
    (dt.date(2027, 1, 1), "Jour de l'An", False), (dt.date(2027, 3, 20), "Fête de l'Indépendance", False),
    (dt.date(2027, 4, 9), "Journée des Martyrs", False), (dt.date(2027, 5, 1), "Fête du Travail", False),
]
