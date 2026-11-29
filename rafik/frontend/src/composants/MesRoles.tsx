// « Vos rôles » : après une attribution ou un changement de rôles par l'administrateur, l'employé voit ses
// responsabilités, ce qu'il peut et ne peut pas faire, et des liens directs vers les écrans utiles.
import { Check, ShieldCheck, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import type { Role } from "../api";
import { useApp } from "../contexte";

interface Fiche { fr: string; ar: string; mission: [string, string]; peut: [string, string][]; nePeutPas: [string, string][]; liens: { to: string; fr: string; ar: string }[] }

export const FICHES: Record<Role, Fiche> = {
  agent_marches: {
    fr: "Agent des marchés", ar: "عون الصفقات",
    mission: ["Vous suivez la passation et l'exécution des marchés au quotidien : vous enregistrez les étapes datées et préparez les projets de documents.",
      "تتابع إبرام الصفقات وتنفيذها يوميا : تسجل المراحل المؤرخة وتحضر مشاريع الوثائق."],
    peut: [["Enregistrer une étape (ouverture, rapport, signature…) après confirmation", "تسجيل مرحلة بعد التأكيد"],
      ["Préparer le projet de PV d'ouverture (Word ou impression)", "إعداد مشروع محضر فتح العروض"],
      ["Consulter marchés, échéances, textes, règles ; interroger Rafik", "الاطلاع على الصفقات والآجال والنصوص وسؤال رفيق"]],
    nePeutPas: [["Consulter le journal d'audit", "الاطلاع على السجل"], ["Activer une règle ou valider une note interne", "تفعيل قاعدة أو المصادقة على مذكرة"]],
    liens: [{ to: "/", fr: "À faire aujourd'hui", ar: "للقيام به اليوم" }, { to: "/echeances", fr: "Échéances", ar: "الآجال" }, { to: "/marches", fr: "Marchés", ar: "الصفقات" }],
  },
  dg: {
    fr: "Direction générale", ar: "الإدارة العامة",
    mission: ["Vous pilotez le portefeuille : vue consolidée, alertes escaladées, indicateurs et traçabilité des échanges avec Rafik.",
      "تقود المحفظة : رؤية شاملة، تنبيهات، مؤشرات وتتبع المبادلات مع رفيق."],
    peut: [["Consulter les analyses, le tableau de suivi et le plan prévisionnel", "الاطلاع على التحاليل وجدول المتابعة والمخطط"],
      ["Consulter le journal d'audit (actions et questions posées à Rafik)", "الاطلاع على سجل التدقيق"],
      ["Exporter et imprimer les vues", "تصدير وطباعة الشاشات"]],
    nePeutPas: [["Enregistrer une étape de marché", "تسجيل مرحلة صفقة"], ["Activer une règle ou valider une note interne", "تفعيل قاعدة أو المصادقة على مذكرة"]],
    liens: [{ to: "/analyses", fr: "Analyses", ar: "التحاليل" }, { to: "/tableau-afi", fr: "Tableau de suivi AFI", ar: "جدول المتابعة" }, { to: "/journal", fr: "Journal", ar: "السجل" }],
  },
  admin_juridique: {
    fr: "Administrateur juridique", ar: "المشرف القانوني",
    mission: ["Vous tenez le référentiel juridique : textes, versions, règles de délai et notes internes, avant qu'ils ne s'appliquent.",
      "تمسك المرجع القانوني : النصوص والقواعد والمذكرات الداخلية قبل تطبيقها."],
    peut: [["Valider une note interne ou la bloquer si elle contredit le décret", "المصادقة على مذكرة داخلية أو حجبها"],
      ["Activer ou désactiver une règle de délai", "تفعيل أو تعطيل قاعدة أجل"],
      ["Voir les textes en attente de validation ; consulter le journal", "رؤية النصوص في انتظار المصادقة والسجل"]],
    nePeutPas: [["Enregistrer une étape de marché", "تسجيل مرحلة صفقة"], ["Gérer les comptes ou les fichiers de données (espace Admin)", "إدارة الحسابات أو ملفات المعطيات"]],
    liens: [{ to: "/regles", fr: "Règles et délais", ar: "القواعد والآجال" }, { to: "/textes", fr: "Textes", ar: "النصوص" }, { to: "/journal", fr: "Journal", ar: "السجل" }],
  },
};

export function CarteRole({ r, fermer }: { r: Role; fermer?: () => void }) {
  const { langue } = useApp();
  const k = langue === "ar" ? 1 : 0;
  const f = FICHES[r];
  return (
    <div className="carte p-5">
      <p className="flex items-center gap-2 text-[16px] font-semibold text-ink"><ShieldCheck size={18} className="text-afi-2" /> {f[langue === "ar" ? "ar" : "fr"]}</p>
      <p className="mt-2 text-[14px] leading-relaxed text-ink-2">{f.mission[k]}</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div><p className="text-[12px] font-semibold uppercase tracking-wide text-olive">{langue === "ar" ? "يمكنك" : "Vous pouvez"}</p>
          <ul className="mt-1 space-y-1 text-[13.5px] text-ink-2">{f.peut.map((x) => <li key={x[0]} className="flex gap-1.5"><Check size={15} className="mt-0.5 shrink-0 text-olive" />{x[k]}</li>)}</ul></div>
        <div><p className="text-[12px] font-semibold uppercase tracking-wide text-ink-3">{langue === "ar" ? "ليس من صلاحياتك" : "Hors de votre rôle"}</p>
          <ul className="mt-1 space-y-1 text-[13.5px] text-ink-3">{f.nePeutPas.map((x) => <li key={x[0]} className="flex gap-1.5"><X size={15} className="mt-0.5 shrink-0" />{x[k]}</li>)}</ul></div>
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        {f.liens.map((l) => <Link key={l.to} to={l.to} onClick={fermer} className="rounded-lg bg-steel-soft px-3 py-1.5 text-[13px] font-medium text-afi hover:bg-afi hover:text-white">{langue === "ar" ? l.ar : l.fr} →</Link>)}
      </div>
    </div>
  );
}

/** S'ouvre une fois après chaque nouvelle attribution de rôles (comparaison avec les rôles déjà présentés). */
export function MesRoles() {
  const { session, langue, visite } = useApp();
  const [ouvert, setOuvert] = useState(false);
  const roles = session?.utilisateur.roles ?? [];
  const cle = `rafik.roles_vus.${session?.utilisateur.id}`;
  const signature = [...roles].sort().join(",");
  useEffect(() => {
    if (!session || visite) return;
    if (localStorage.getItem(cle) !== signature) setOuvert(true);
  }, [session?.utilisateur.id, signature, visite]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!ouvert || !session) return null;
  const fermer = () => { localStorage.setItem(cle, signature); setOuvert(false); };
  return (
    <div className="fixed inset-0 z-[75] flex items-center justify-center bg-ink/45 p-4" onClick={fermer}>
      <div onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-label="Vos rôles"
        className="apparaitre max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-paper p-6 shadow-2xl">
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-[22px] font-bold text-ink">{langue === "ar" ? "صفاتك في رفيق" : "Vos rôles dans Rafik"}</h2>
            <p className="text-[14px] text-ink-2">{langue === "ar" ? "حددها المشرف. هذا ما يمكنك فعله وأين تجده." : "Attribués par l'administrateur. Voici ce que vous pouvez faire et où le trouver."}</p>
          </div>
          <button type="button" onClick={fermer} aria-label="Fermer" className="rounded-lg p-1.5 text-ink-3 hover:bg-panel"><X size={18} /></button>
        </div>
        <div className="space-y-4">{roles.map((r) => <CarteRole key={r} r={r} fermer={fermer} />)}</div>
        {roles.length > 1 && <p className="mt-4 text-[13px] text-ink-3">{langue === "ar" ? "غير الصفة من قائمتك أعلى الشاشة." : "Changez de rôle de travail depuis votre menu, en haut à droite."}</p>}
        <div className="mt-5 flex justify-end"><button type="button" onClick={fermer} className="rounded-lg bg-afi px-4 py-2 text-[14px] font-medium text-white hover:bg-ink">{langue === "ar" ? "فهمت" : "J'ai compris"}</button></div>
      </div>
    </div>
  );
}
