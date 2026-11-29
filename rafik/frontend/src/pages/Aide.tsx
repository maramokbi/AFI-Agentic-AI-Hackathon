// Aide « Comment utiliser Rafik » : prise en main, écrans, rôles, questions types, données. Bilingue.
import { BarChart3, BookOpen, CalendarClock, CircleHelp, Database, FolderOpen, Home, MessageSquareText, Scale, ShieldCheck, Sparkles, Table2 } from "lucide-react";
import { useState } from "react";
import { useApp } from "../contexte";
import { ROLES_LIB } from "../composants/Cadre";
import { CarteRole } from "../composants/MesRoles";

type Bloc = { I: typeof Home; titre: [string, string]; texte: [string, string] };

const ECRANS: Bloc[] = [
  { I: Home, titre: ["Accueil", "الاستقبال"], texte: ["Trois chiffres (en retard, cette semaine, points à vérifier) et la liste « À faire aujourd'hui ». Cliquez un numéro de marché pour ouvrir son dossier.", "ثلاثة أرقام وقائمة « للقيام به اليوم ». اضغط على رقم صفقة لفتح ملفها."] },
  { I: BarChart3, titre: ["Analyses", "التحاليل"], texte: ["Graphiques du portefeuille calculés sur les données réelles. « Ajouter un visuel » compose votre propre graphique (mesure × regroupement).", "رسوم بيانية محتسبة من المعطيات الحقيقية. « إضافة رسم » لتكوين رسمك الخاص."] },
  { I: Table2, titre: ["Tableau de suivi AFI", "جدول متابعة الصفقات"], texte: ["Le classeur que vous connaissez, mêmes colonnes et même ordre. Cherchez, filtrez, triez en cliquant un titre de colonne ; une ligne ouvre la fiche.", "نفس الأعمدة والترتيب. ابحث، صف، رتب بالضغط على عنوان العمود."] },
  { I: CalendarClock, titre: ["Échéances", "الآجال"], texte: ["Toutes les échéances par urgence, avec le détail du calcul. « Enregistrer l'étape » (agent des marchés) clôt l'échéance et recalcule le dossier.", "كل الآجال حسب الأولوية مع طريقة الاحتساب."] },
  { I: FolderOpen, titre: ["Marchés", "الصفقات"], texte: ["La liste et la fiche de chaque marché : chronologie, lots, échéances, points à vérifier, projet de PV.", "قائمة الصفقات وملف كل صفقة."] },
  { I: BookOpen, titre: ["Textes", "النصوص"], texte: ["Le décret 2014-1039 en français et en arabe, dans sa version en vigueur à la date choisie.", "الأمر 2014-1039 بالعربية والفرنسية حسب التاريخ."] },
  { I: Scale, titre: ["Règles et délais", "القواعد والآجال"], texte: ["Le registre des règles de délai, leur source et leur catégorie. L'administrateur juridique active les notes internes.", "سجل قواعد الآجال ومصادرها."] },
];

const QUESTIONS: [string, string][] = [
  ["Quelles échéances sont dépassées ou proches cette semaine ?", "ما هي الآجال المنقضية أو القريبة هذا الأسبوع ؟"],
  ["Explique l'article 72 en détail.", "اشرح الفصل 72 بالتفصيل."],
  ["Résume le dossier du marché 06/2026.", "لخص ملف الصفقة 06/2026."],
  ["Des travaux estimés à 480 000 DT TTC peuvent-ils passer en procédure simplifiée ?", "أشغال بقيمة 480 ألف دينار، هل يمكن إبرامها وفق الإجراءات المبسطة ؟"],
  ["Quels appels d'offres du plan prévisionnel ne sont pas encore lancés ?", "ما هي طلبات العروض المدرجة بالمخطط التي لم تنطلق بعد ؟"],
];

const FAQ: [string, string, string, string][] = [
  ["Pourquoi je ne vois pas certains menus ?", "L'administrateur vous a attribué des rôles ; chaque rôle donne des droits précis (par exemple, seul l'agent des marchés enregistre une étape). Demandez-lui un rôle supplémentaire si besoin.",
    "لماذا لا أرى بعض القوائم ؟", "يحدد المشرف صفاتك، ولكل صفة صلاحيات محددة."],
  ["D'où viennent les chiffres ?", "Du tableau de suivi et du plan prévisionnel de l'AFI, dans la version active indiquée en haut de l'écran. Quand l'administrateur importe une mise à jour, tous les écrans se rechargent.",
    "من أين تأتي الأرقام ؟", "من جدول المتابعة والمخطط التقديري، حسب النسخة النشطة المذكورة أعلى الشاشة."],
  ["Rafik peut-il décider à ma place ?", "Non. Rafik calcule, cherche et prépare ; il ne signe, n'attribue ni n'approuve rien. Chaque enregistrement demande votre confirmation.",
    "هل يقرر رفيق مكاني ؟", "لا. رفيق يحتسب ويبحث ويحضر، ولا يمضي ولا يسند أي شيء."],
  ["Une réponse de Rafik est fausse : que faire ?", "Cliquez « Signaler une erreur » sous la réponse : l'échange est enregistré dans le journal pour correction.",
    "جواب رفيق خاطئ : ماذا أفعل ؟", "اضغط « الإبلاغ عن خطأ » تحت الجواب."],
];

export function Aide() {
  const { langue, setVisite, poserQuestion, session } = useApp();
  const ar = langue === "ar";
  const k = ar ? 1 : 0;
  const [faq, setFaq] = useState<number | null>(0);
  return (
    <div className="space-y-10">
      <div className="carte relative overflow-hidden p-8">
        <div className="bandeau-afi absolute inset-x-0 top-0 h-1" />
        <div className="flex flex-wrap items-center gap-6">
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-steel-soft text-afi"><CircleHelp size={28} /></span>
          <div className="min-w-0 flex-1">
            <h1 className="text-[28px] font-bold text-ink">{ar ? "كيف تستعمل رفيق" : "Comment utiliser Rafik"}</h1>
            <p className="mt-1 text-[15px] text-ink-2">{ar ? "دقيقتان للتعرف على الشاشات والأسئلة المفيدة." : "Deux minutes pour connaître les écrans et les bonnes questions."}</p>
          </div>
          <button type="button" onClick={() => setVisite(true)}
            className="inline-flex items-center gap-2 rounded-lg bg-afi px-4 py-2.5 text-[14.5px] font-medium text-white hover:bg-ink">
            <Sparkles size={17} /> {ar ? "ابدأ الجولة التعريفية" : "Lancer la visite guidée"}
          </button>
        </div>
      </div>

      <section>
        <h2 className="mb-4 text-[20px] font-semibold text-ink">{ar ? "البداية في 3 خطوات" : "Prise en main en 3 étapes"}</h2>
        <ol className="grid gap-4 md:grid-cols-3">
          {(ar ? [["ابدأ بالاستقبال", "ما هو متأخر وما يحل هذا الأسبوع."], ["افتح الملف", "اضغط على رقم الصفقة لرؤية المراحل والآجال."], ["اسأل رفيق", "سؤال، شرح، ملخص : مع المصدر دائما."]]
            : [["Commencez par l'Accueil", "Ce qui est en retard et ce qui arrive cette semaine."], ["Ouvrez le dossier", "Cliquez le numéro du marché : étapes, échéances, points à vérifier."], ["Demandez à Rafik", "Une question, une explication, un résumé : toujours avec la source."]]).map(([t, d], i) => (
            <li key={t} className="carte flex gap-4 p-6">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-afi text-[15px] font-bold text-white">{i + 1}</span>
              <span><span className="block font-semibold text-ink">{t}</span><span className="mt-1 block text-[14px] text-ink-2">{d}</span></span>
            </li>
          ))}
        </ol>
      </section>

      <section>
        <h2 className="mb-4 text-[20px] font-semibold text-ink">{ar ? "الشاشات" : "Les écrans"}</h2>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {ECRANS.map(({ I, titre, texte }) => (
            <div key={titre[0]} className="carte p-5">
              <p className="flex items-center gap-2.5 font-semibold text-ink"><span className="flex h-9 w-9 items-center justify-center rounded-xl bg-steel-soft text-afi"><I size={18} /></span>{titre[k]}</p>
              <p className="mt-2.5 text-[14px] leading-relaxed text-ink-2">{texte[k]}</p>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-4 text-[20px] font-semibold text-ink">{ar ? "صفاتك : المسؤوليات والصلاحيات" : "Vos rôles : responsabilités et permissions"}</h2>
        <div className="grid gap-4 lg:grid-cols-2">{session?.utilisateur.roles.map((r) => <CarteRole key={r} r={r} />)}</div>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="carte p-6">
          <h2 className="flex items-center gap-2 text-[18px] font-semibold text-ink"><MessageSquareText size={20} className="text-afi-2" /> {ar ? "اسأل رفيق" : "Poser une question à Rafik"}</h2>
          <ul className="mt-3 space-y-2 text-[14px] text-ink-2">
            <li>• {ar ? "اكتب بالعربية أو بالفرنسية أو بالدارجة (حتى بالحروف اللاتينية)." : "Écrivez en français, en arabe ou en tunisien (même en lettres latines)."}</li>
            <li>• {ar ? "قل « اشرح » أو « لخص » للحصول على جواب مفصل ومنظم." : "Dites « explique » ou « résume » pour une réponse détaillée et structurée."}</li>
            <li>• {ar ? "بعد كل جواب، يقترح رفيق أسئلة للمتابعة." : "Après chaque réponse, Rafik propose des questions de suite."}</li>
            <li>• {ar ? "كل رقم وكل فصل متثبت منه آليا ؛ الشارة الخضراء تؤكد ذلك." : "Chaque chiffre et chaque article cité est vérifié par le code (pastille verte)."}</li>
          </ul>
          <p className="mt-5 text-[13px] font-medium text-ink-3">{ar ? "جرب :" : "Essayez :"}</p>
          <div className="mt-2 space-y-2">
            {QUESTIONS.map((q) => (
              <button key={q[0]} type="button" onClick={() => poserQuestion(q[k])} dir="auto"
                className="block w-full rounded-lg border border-line px-3 py-2.5 text-start text-[14px] text-ink-2 hover:border-afi-2 hover:bg-steel-soft/50 hover:text-ink">{q[k]}</button>
            ))}
          </div>
        </div>
        <div className="space-y-6">
          <div className="carte p-6">
            <h2 className="flex items-center gap-2 text-[18px] font-semibold text-ink"><ShieldCheck size={20} className="text-olive" /> {ar ? "صفاتك" : "Vos rôles"}</h2>
            <p className="mt-2 text-[14px] text-ink-2">{ar ? "يحددها المشرف. صفاتك الحالية :" : "Attribués par l'administrateur. Vos rôles actuels :"}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {session?.utilisateur.roles.map((r) => <span key={r} className="rounded-full bg-steel-soft px-3 py-1 text-[13.5px] font-medium text-afi">{ROLES_LIB[r][ar ? "ar" : "fr"]}</span>)}
            </div>
            <ul className="mt-4 space-y-1.5 text-[13.5px] text-ink-2">
              <li><b className="text-ink">{ROLES_LIB.agent_marches[ar ? "ar" : "fr"]}</b> — {ar ? "تسجيل المراحل، مشاريع الوثائق" : "enregistre les étapes, prépare les projets de documents"}</li>
              <li><b className="text-ink">{ROLES_LIB.dg[ar ? "ar" : "fr"]}</b> — {ar ? "رؤية شاملة والسجل" : "vue consolidée, alertes, journal"}</li>
              <li><b className="text-ink">{ROLES_LIB.admin_juridique[ar ? "ar" : "fr"]}</b> — {ar ? "تفعيل القواعد والمذكرات الداخلية" : "active les règles et les notes internes"}</li>
            </ul>
          </div>
          <div className="carte p-6">
            <h2 className="flex items-center gap-2 text-[18px] font-semibold text-ink"><Database size={20} className="text-afi-2" /> {ar ? "المعطيات" : "Les données"}</h2>
            <p className="mt-2 text-[14px] leading-relaxed text-ink-2">{ar ? "جدول المتابعة والمخطط التقديري يحينهما مشرف المعطيات. عند كل تحيين تتجدد الشاشات آليا ويستعمل رفيق النسخة الجديدة."
              : "Le tableau de suivi et le plan prévisionnel sont mis à jour par l'administrateur des données. À chaque mise à jour, les écrans se rechargent et Rafik utilise la nouvelle version."}</p>
          </div>
        </div>
      </section>

      <section>
        <h2 className="mb-4 text-[20px] font-semibold text-ink">{ar ? "أسئلة متكررة" : "Questions fréquentes"}</h2>
        <div className="carte divide-y divide-line">
          {FAQ.map((f, i) => (
            <div key={f[0]}>
              <button type="button" onClick={() => setFaq(faq === i ? null : i)} aria-expanded={faq === i}
                className="flex w-full items-center justify-between gap-3 px-6 py-4 text-start text-[15px] font-medium text-ink hover:bg-paper/60">
                {ar ? f[2] : f[0]} <span className="text-ink-3" aria-hidden>{faq === i ? "−" : "+"}</span>
              </button>
              {faq === i && <p className="px-6 pb-5 text-[14px] leading-relaxed text-ink-2">{ar ? f[3] : f[1]}</p>}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
