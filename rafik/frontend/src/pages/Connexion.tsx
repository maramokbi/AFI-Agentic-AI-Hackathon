// Connexion des employés (nom + mot de passe) et demande d'accès. Aucun rôle ne se choisit ici : l'administrateur
// valide chaque demande et attribue les rôles dans l'espace Admin.
import { CheckCircle2, Eye, EyeOff, LogIn, UserPlus } from "lucide-react";
import { useState } from "react";
import { api, ErreurApi, type Session } from "../api";
import { useApp } from "../contexte";
import corps from "../assets/rafik-corps.png";
import { RafikAvatar } from "../composants/RafikAvatar";

export function Connexion() {
  const { ouvrirSession, langue, setLangue } = useApp();
  const ar = langue === "ar";
  const [mode, setMode] = useState<"connexion" | "demande">("connexion");
  const [nom, setNom] = useState("");
  const [mdp, setMdp] = useState("");
  const [mdp2, setMdp2] = useState("");
  const [service, setService] = useState("");
  const [motif, setMotif] = useState("");
  const [voir, setVoir] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [encours, setEncours] = useState(false);
  const [envoyee, setEnvoyee] = useState<string | null>(null);

  async function soumettre() {
    setErr(null);
    if (mode === "demande" && mdp !== mdp2) { setErr(ar ? "كلمتا العبور غير متطابقتين." : "Les deux mots de passe ne correspondent pas."); return; }
    setEncours(true);
    try {
      if (mode === "connexion") ouvrirSession(await api.post<Session>("/api/auth/connexion", { nom, mot_de_passe: mdp }));
      else {
        await api.post("/api/auth/demande", { nom, mot_de_passe: mdp, service: service || null, motif: motif || null });
        setEnvoyee(nom); setMdp(""); setMdp2("");
      }
    } catch (e) { setErr(e instanceof ErreurApi ? e.message : (ar ? "الخادم لا يستجيب." : "Le serveur Rafik ne répond pas.")); }
    finally { setEncours(false); }
  }

  const champ = "mt-1 w-full rounded-lg border border-line-2 bg-panel px-3 py-2.5 text-[15px] outline-none focus:border-afi-2 focus:ring-2 focus:ring-afi-2/15";
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      {/* bandeau d'identité */}
      <aside className="fond-hero relative isolate hidden flex-col justify-between overflow-hidden p-12 text-white lg:flex">
        <div className="bandeau-afi absolute inset-x-0 top-0 h-1.5" />
        <svg aria-hidden className="absolute -bottom-28 -end-28 -z-10 h-[520px] w-[520px] opacity-[.16]" viewBox="0 0 200 200">
          {["#ffed00", "#ce651b", "#008d36", "#04b4e3", "#0a6fa9"].map((c, i) => (
            <circle key={c} cx="100" cy="100" r={90 - i * 15} fill="none" stroke={c} strokeWidth="9" strokeDasharray={`${140 - i * 18} 400`} transform={`rotate(${i * 38} 100 100)`} />
          ))}
        </svg>
        {/* Rafik en pied, avec sa bulle d'accueil */}
        <img src={corps} alt="Rafik" className="pointer-events-none absolute bottom-0 end-10 -z-10 h-[78%] max-h-[640px] select-none object-contain drop-shadow-[0_24px_40px_rgb(0_0_0/.4)] xl:end-20 rtl:-scale-x-100" />
        <div className="bulle-rafik absolute end-[44%] top-[30%] max-w-[230px] rounded-2xl rounded-ee-sm bg-white px-4 py-3 text-[14px] leading-snug text-ink shadow-[var(--shadow-flotte)] xl:end-[40%]" style={{ animationDelay: ".6s" }}>
          <p className="font-semibold">{ar ? "مرحبا ! أنا رفيق" : "Bonjour ! Je suis Rafik"} <span className="vague">👋</span></p>
          <p className="mt-0.5 text-[13px] text-ink-2">{ar ? "أساعدك في متابعة الصفقات والآجال." : "Je vous aide à suivre les marchés et les délais."}</p>
        </div>
        <div className="flex items-center gap-3">
          <RafikAvatar taille={44} anneau />
          <span className="text-[13px] text-white/75">Agence Foncière Industrielle</span>
        </div>
        <div className="relative max-w-[46%] xl:max-w-md">
          <h1 className="text-[40px] font-bold leading-tight">Rafik</h1>
          <p className="mt-3 text-[18px] leading-relaxed text-white/85">
            {ar ? "مساعد الصفقات العمومية : الآجال، الملفات، النصوص، في مكان واحد." : "L'assistant des marchés publics de l'AFI : échéances, dossiers et textes, au même endroit."}
          </p>
          <ul className="mt-8 space-y-3 text-[15px] text-white/80">
            {(ar ? ["الآجال محتسبة من التواريخ الحقيقية", "كل جواب مع مصدره", "رفيق يساعد ولا يقرر"]
              : ["Échéances calculées à partir des dates réelles", "Chaque réponse cite sa source", "Rafik assiste, il ne décide jamais"]).map((x) => (
              <li key={x} className="flex items-center gap-2.5"><CheckCircle2 size={18} className="text-ciel" /> {x}</li>
            ))}
          </ul>
        </div>
        <p className="text-[12.5px] text-white/50">{ar ? "لا تغادر أي معطيات هذا الحاسوب." : "Aucune donnée ne quitte ce poste."}</p>
      </aside>

      <main className="flex items-center justify-center bg-paper p-5">
        <div className="w-full max-w-[420px]">
          <div className="mb-6 flex items-center justify-between">
            <p className="flex items-center gap-2.5 text-[22px] font-bold text-ink lg:hidden"><RafikAvatar taille={40} anneau /> Rafik</p>
            <div className="ms-auto flex overflow-hidden rounded-lg border border-line-2 bg-panel text-[13px]" role="group" aria-label="Langue">
              {(["fr", "ar"] as const).map((l) => (
                <button key={l} type="button" onClick={() => setLangue(l)} aria-pressed={langue === l}
                  className={`px-3 py-1.5 ${langue === l ? "bg-afi text-white" : "text-ink-2 hover:bg-paper"}`}>{l === "fr" ? "Français" : "العربية"}</button>
              ))}
            </div>
          </div>

          <div className="carte overflow-hidden shadow-[0_12px_40px_-24px_rgb(15_42_68/.45)]">
            <div className="grid grid-cols-2 border-b border-line text-[14.5px]" role="tablist">
              {([["connexion", ar ? "الدخول" : "Se connecter", LogIn], ["demande", ar ? "طلب نفاذ" : "Demander un accès", UserPlus]] as const).map(([k, lib, I]) => (
                <button key={k} type="button" role="tab" aria-selected={mode === k} onClick={() => { setMode(k); setErr(null); setEnvoyee(null); }}
                  className={`flex items-center justify-center gap-2 py-3.5 font-medium transition-colors ${mode === k ? "bg-panel text-afi shadow-[inset_0_-2px_0_var(--color-afi-2)]" : "bg-paper/70 text-ink-3 hover:text-ink"}`}>
                  <I size={17} /> {lib}
                </button>
              ))}
            </div>

            {envoyee ? (
              <div className="space-y-3 p-7 text-center" role="status">
                <CheckCircle2 size={40} className="mx-auto text-olive" />
                <p className="text-[17px] font-semibold text-ink">{ar ? "تم إرسال طلبك" : "Demande envoyée"}</p>
                <p className="text-[14px] text-ink-2">
                  {ar ? `يجب أن يصادق المشرف على حساب « ${envoyee} » ويحدد صفاتك. ستتمكن بعد ذلك من الدخول.`
                    : `L'administrateur doit valider le compte « ${envoyee} » et vous attribuer vos rôles. Vous pourrez ensuite vous connecter.`}
                </p>
                <button type="button" onClick={() => { setMode("connexion"); setEnvoyee(null); }} className="text-[14px] font-medium text-steel hover:underline">
                  {ar ? "العودة إلى الدخول" : "Revenir à la connexion"}
                </button>
              </div>
            ) : (
              <form onSubmit={(e) => { e.preventDefault(); soumettre(); }} className="space-y-4 p-7">
                <label className="block text-[13.5px] font-medium text-ink-2">{ar ? "الاسم واللقب" : "Nom et prénom"}
                  <input id="connexion-nom" value={nom} onChange={(e) => setNom(e.target.value)} required autoComplete="username" dir="auto" className={champ} />
                </label>
                <label className="block text-[13.5px] font-medium text-ink-2">{ar ? "كلمة العبور" : "Mot de passe"}
                  <span className="relative block">
                    <input id="connexion-mdp" type={voir ? "text" : "password"} value={mdp} onChange={(e) => setMdp(e.target.value)} required
                      autoComplete={mode === "connexion" ? "current-password" : "new-password"} minLength={mode === "demande" ? 8 : undefined} className={`${champ} pe-10`} />
                    <button type="button" onClick={() => setVoir(!voir)} aria-label={voir ? "Masquer" : "Afficher"} className="absolute end-2.5 top-1/2 -translate-y-[calc(50%-2px)] text-ink-3 hover:text-ink">
                      {voir ? <EyeOff size={17} /> : <Eye size={17} />}
                    </button>
                  </span>
                  {mode === "demande" && <span className="mt-1 block text-[12px] font-normal text-ink-3">{ar ? "8 أحرف على الأقل" : "8 caractères au moins"}</span>}
                </label>
                {mode === "demande" && <>
                  <label className="block text-[13.5px] font-medium text-ink-2">{ar ? "تأكيد كلمة العبور" : "Confirmer le mot de passe"}
                    <input id="connexion-mdp2" type={voir ? "text" : "password"} value={mdp2} onChange={(e) => setMdp2(e.target.value)} required autoComplete="new-password" className={champ} />
                  </label>
                  <label className="block text-[13.5px] font-medium text-ink-2">{ar ? "المصلحة (اختياري)" : "Service (facultatif)"}
                    <input id="connexion-service" value={service} onChange={(e) => setService(e.target.value)} dir="auto" placeholder={ar ? "مثال : مصلحة الصفقات" : "ex. Service des marchés"} className={champ} />
                  </label>
                  <label className="block text-[13.5px] font-medium text-ink-2">{ar ? "ملاحظة للمشرف (اختياري)" : "Message pour l'administrateur (facultatif)"}
                    <input id="connexion-motif" value={motif} onChange={(e) => setMotif(e.target.value)} dir="auto" placeholder={ar ? "مثال : متابعة الآجال" : "ex. suivi des échéances de passation"} className={champ} />
                  </label>
                </>}
                {err && <p role="alert" className="rounded-lg bg-stamp-soft px-3 py-2 text-[13.5px] text-stamp">{err}</p>}
                <button type="submit" disabled={encours}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-afi py-3 text-[15px] font-semibold text-white transition-colors hover:bg-ink disabled:opacity-50">
                  {encours ? "…" : mode === "connexion" ? (ar ? "دخول" : "Se connecter") : (ar ? "إرسال الطلب" : "Envoyer la demande")}
                </button>
                {mode === "connexion" && (
                  <p className="text-center text-[13px] text-ink-3">
                    {ar ? "ليس لديك حساب ؟ " : "Pas encore de compte ? "}
                    <button type="button" onClick={() => setMode("demande")} className="font-medium text-steel hover:underline">{ar ? "اطلب نفاذا" : "Demandez un accès"}</button>
                  </p>
                )}
              </form>
            )}
          </div>
          <p className="mt-5 text-center text-[12.5px] text-ink-3">
            {ar ? "الصفات (عون الصفقات، الإدارة العامة، المشرف القانوني) يحددها المشرف." : "Vos rôles (agent des marchés, Direction générale, administrateur juridique) sont attribués par l'administrateur."}
          </p>
        </div>
      </main>
    </div>
  );
}
