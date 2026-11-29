// Visite guidée « Comment utiliser Rafik » : met en évidence chaque zone de l'écran, une à une.
// Lancée automatiquement à la première connexion de chaque employé, puis depuis le menu ou la page Aide.
import { useEffect, useLayoutEffect, useState } from "react";
import { useApp } from "../contexte";

interface Etape { cible: string; fr: [string, string]; ar: [string, string] }

const ETAPES: Etape[] = [
  { cible: "navigation", fr: ["Le menu", "Tableau de bord, marchés, échéances, textes du décret et règles de délai. Vous ne voyez que ce que vos rôles permettent."],
    ar: ["القائمة", "لوحة القيادة، الصفقات، الآجال، النصوص والقواعد. تظهر فقط الوظائف المسموح بها لصفتك."] },
  { cible: "onglets-pilotage", fr: ["Quatre vues", "Accueil (l'essentiel du jour), Analyses (graphiques), Tableau de suivi AFI (le classeur que vous connaissez) et Plan prévisionnel."],
    ar: ["أربع واجهات", "الاستقبال، التحاليل، جدول متابعة الصفقات كما تعرفونه، والمخطط التقديري."] },
  { cible: "accueil-chiffres", fr: ["Trois chiffres", "Ce qui est en retard, ce qui arrive cette semaine, et les points à vérifier. Cliquez pour voir le détail."],
    ar: ["ثلاثة أرقام", "المتأخر، ما يحل هذا الأسبوع، ونقاط التثبت. اضغط للتفاصيل."] },
  { cible: "a-faire", fr: ["À faire aujourd'hui", "Chaque ligne mène au dossier. L'agent des marchés peut enregistrer l'étape qui clôt l'échéance ; tout le monde peut demander à Rafik."],
    ar: ["للقيام به اليوم", "كل سطر يفتح الملف. يمكن لعون الصفقات تسجيل المرحلة، والجميع يمكنه سؤال رفيق."] },
  { cible: "bouton-rafik", fr: ["Rafik", "Posez une question en français, en arabe ou en tunisien. Dites « explique » ou « résume » pour une réponse détaillée ; Rafik propose ensuite des questions de suite."],
    ar: ["رفيق", "اسأل بالعربية أو بالفرنسية أو بالدارجة. قل « اشرح » أو « لخص » لجواب مفصل، ويقترح رفيق أسئلة متابعة."] },
  { cible: "panneau-rafik", fr: ["Rafik", "Posez une question en français, en arabe ou en tunisien. Dites « explique » ou « résume » pour une réponse détaillée ; Rafik propose ensuite des questions de suite."],
    ar: ["رفيق", "اسأل بالعربية أو بالفرنسية أو بالدارجة. قل « اشرح » أو « لخص » لجواب مفصل، ويقترح رفيق أسئلة متابعة."] },
  { cible: "menu-utilisateur", fr: ["Votre compte", "Changez de rôle si l'administrateur vous en a attribué plusieurs, relancez cette visite, modifiez votre mot de passe ou déconnectez-vous."],
    ar: ["حسابك", "غير الصفة إن كانت لك أكثر من صفة، أعد الجولة، غير كلمة العبور أو اخرج."] },
  { cible: "nav-aide", fr: ["Besoin d'aide ?", "La page Aide explique chaque écran et donne des exemples de questions à poser à Rafik."],
    ar: ["تحتاج مساعدة ؟", "صفحة المساعدة تشرح كل شاشة وتعطي أمثلة أسئلة."] },
];

export function Visite() {
  const { visite, setVisite, langue } = useApp();
  const [i, setI] = useState(0);
  const [cadre, setCadre] = useState<DOMRect | null>(null);
  const etapes = ETAPES.filter((e) => typeof document !== "undefined" && document.querySelector(`[data-visite="${e.cible}"]`));
  const e = etapes[Math.min(i, etapes.length - 1)];

  useEffect(() => { if (visite) setI(0); }, [visite]);
  useLayoutEffect(() => {
    if (!visite || !e) return;
    const el = document.querySelector(`[data-visite="${e.cible}"]`) as HTMLElement | null;
    el?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    const maj = () => setCadre(el?.getBoundingClientRect() ?? null);
    maj();
    const t = window.setTimeout(maj, 350);
    window.addEventListener("resize", maj);
    return () => { clearTimeout(t); window.removeEventListener("resize", maj); };
  }, [visite, i, e?.cible]);
  useEffect(() => {
    if (!visite) return;
    const touche = (ev: KeyboardEvent) => { if (ev.key === "Escape") setVisite(false); };
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, [visite, setVisite]);
  if (!visite || !e) return null;

  const [titre, texte] = langue === "ar" ? e.ar : e.fr;
  const m = 6;
  const r = cadre ?? new DOMRect(window.innerWidth / 2 - 100, window.innerHeight / 2 - 40, 200, 80);
  // élément haut (menu latéral, panneau) : carte à côté ; sinon dessous ou dessus, toujours dans la fenêtre
  const haut = r.height > window.innerHeight * 0.5;
  const rtl = document.documentElement.dir === "rtl";
  const enBas = !haut && r.bottom + 220 < window.innerHeight;
  const gauche = haut
    ? (rtl ? Math.max(12, r.left - 356) : Math.min(window.innerWidth - 352, r.right + 16))
    : Math.max(12, Math.min(r.left, window.innerWidth - 352));
  const position = haut ? { top: Math.max(12, Math.min(r.top + 80, window.innerHeight - 260)) }
    : enBas ? { top: r.bottom + 16 } : { top: Math.max(12, r.top - 236) };
  const dernier = i >= etapes.length - 1;
  return (
    <div className="fixed inset-0 z-[80]" role="dialog" aria-modal="true" aria-label={titre}>
      <div className="absolute rounded-xl transition-all duration-300"
        style={{ left: r.left - m, top: r.top - m, width: r.width + 2 * m, height: r.height + 2 * m,
          boxShadow: "0 0 0 4px var(--color-ciel), 0 0 0 9999px rgb(15 42 68 / .55)" }} />
      <div className="apparaitre absolute w-[340px] rounded-xl bg-panel p-5 shadow-2xl"
        style={{ left: gauche, ...position }}>
        <p className="text-[12px] font-semibold uppercase tracking-wide text-afi-2 tnum">{i + 1} / {etapes.length}</p>
        <p className="mt-1 text-[17px] font-semibold text-ink">{titre}</p>
        <p className="mt-1.5 text-[14px] leading-relaxed text-ink-2">{texte}</p>
        <div className="mt-4 flex items-center gap-2">
          <button type="button" onClick={() => setVisite(false)} className="text-[13px] text-ink-3 hover:text-ink">{langue === "ar" ? "تخطي" : "Passer"}</button>
          <span className="flex-1" />
          {i > 0 && <button type="button" onClick={() => setI(i - 1)} className="rounded-lg border border-line-2 px-3 py-1.5 text-[13.5px]">{langue === "ar" ? "السابق" : "Précédent"}</button>}
          <button type="button" autoFocus onClick={() => dernier ? setVisite(false) : setI(i + 1)}
            className="rounded-lg bg-afi px-3.5 py-1.5 text-[13.5px] font-medium text-white hover:bg-ink">
            {dernier ? (langue === "ar" ? "إنهاء" : "Terminer") : (langue === "ar" ? "التالي" : "Suivant")}
          </button>
        </div>
      </div>
    </div>
  );
}
