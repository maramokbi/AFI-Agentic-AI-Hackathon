"""Types d'événements datés du cycle de vie d'un marché (ordre, libellés FR / AR, phase)."""
from __future__ import annotations

# code: (ordre, libellé FR, libellé AR, phase)
TYPES: dict[str, tuple[int, str, str, str]] = {
    "inscription_plan": (10, "Inscription au plan prévisionnel", "الإدراج بالمخطط التقديري", "programmation"),
    "publication_tuneps": (20, "Publication sur TUNEPS", "النشر على منظومة الشراءات على الخط (TUNEPS)", "publicite"),
    "convocation_commission": (25, "Convocation de la commission", "استدعاء اللجنة", "ouverture"),
    "ouverture_plis": (30, "Ouverture des offres", "فتح العروض", "ouverture"),
    "envoi_evaluation": (40, "Transmission pour évaluation", "الإحالة للتقييم", "evaluation"),
    "rapport_evaluation": (50, "Rapport d'évaluation reçu", "تسلم تقرير التقييم", "evaluation"),
    "soumission_commission_controle": (60, "Soumission à la commission de contrôle", "العرض على لجنة المراقبة", "controle"),
    "dossier_complet_controle": (62, "Complétude du dossier constatée", "معاينة اكتمال الملف", "controle"),
    "avis_commission_controle": (65, "Avis de la commission de contrôle", "رأي لجنة المراقبة", "controle"),
    "decision_ca": (70, "Décision du conseil d'administration", "قرار مجلس الإدارة", "attribution"),
    "signature": (80, "Signature du marché", "إمضاء الصفقة", "attribution"),
    "enregistrement": (85, "Enregistrement à la recette des finances", "التسجيل بالقباضة المالية", "attribution"),
    "notification": (88, "Notification au titulaire", "إعلام صاحب الصفقة", "attribution"),
    "restitution_caution_provisoire": (89, "Restitution du cautionnement provisoire", "إرجاع الضمان الوقتي", "attribution"),
    "ordre_service_commencement": (90, "Ordre de service de commencement", "إذن بداية الأشغال", "execution"),
    "livraison": (95, "Livraison", "التسليم", "execution"),
    "depot_decompte": (96, "Dépôt d'un projet de décompte", "إيداع مشروع كشف", "paiement"),
    "acceptation_decompte": (97, "Acceptation du décompte", "قبول الكشف", "paiement"),
    "constatation": (98, "Constatation des droits", "معاينة الحقوق", "paiement"),
    "notification_motifs": (99, "Notification des motifs de non-paiement", "الإعلام بأسباب عدم الخلاص", "paiement"),
    "mandatement": (100, "Mandatement", "التأمير بالدفع", "paiement"),
    "paiement": (101, "Paiement", "الخلاص", "paiement"),
    "reception_provisoire": (110, "Réception provisoire", "القبول الوقتي", "execution"),
    "reception_definitive": (120, "Réception définitive", "القبول النهائي", "cloture"),
    "soumission_reglement_definitif": (130, "Soumission du règlement définitif", "عرض الختم النهائي", "cloture"),
    "dossier_complet_reglement": (132, "Dossier de règlement définitif complet", "اكتمال ملف الختم النهائي", "cloture"),
    "avis_reglement_definitif": (135, "Avis sur le règlement définitif", "رأي حول الختم النهائي", "cloture"),
}

PHASES = {
    "programmation": ("Programmation", "البرمجة"),
    "publicite": ("Publicité", "الإشهار"),
    "ouverture": ("Ouverture des offres", "فتح العروض"),
    "evaluation": ("Évaluation", "التقييم"),
    "controle": ("Contrôle", "المراقبة"),
    "attribution": ("Attribution et signature", "الإسناد والإمضاء"),
    "execution": ("Exécution", "التنفيذ"),
    "paiement": ("Paiements", "الخلاص"),
    "cloture": ("Réception et règlement définitif", "القبول والختم النهائي"),
}

NATURES = {
    "travaux": ("Travaux", "أشغال"),
    "etudes": ("Études", "دراسات"),
    "etudes_info": ("Études informatiques", "دراسات إعلامية"),
    "fournitures_info": ("Fournitures informatiques", "تزود إعلامية"),
    "fournitures_autres": ("Fournitures", "تزود بمواد"),
    "services_autres": ("Services", "خدمات"),
}

PROCEDURES = {
    "ordinaire": ("Appel d'offres (procédure ordinaire)", "طلب عروض (إجراءات عادية)"),
    "simplifiee": ("Procédure simplifiée", "إجراءات مبسطة"),
    "cadre": ("Accord-cadre", "صفقة إطارية"),
}


def libelle(type_: str, langue: str = "fr") -> str:
    t = TYPES.get(type_)
    if not t:
        return type_
    return t[2] if langue in ("ar", "tn") else t[1]
