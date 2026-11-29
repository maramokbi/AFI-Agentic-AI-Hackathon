// Le visage de Rafik : avatar (menu, conversation, accueil) et bouton flottant pour lui parler.
import { X } from "lucide-react";
import { useEffect, useState } from "react";
import visage from "../assets/rafik-visage.png";
import visagePetit from "../assets/rafik-visage-96.png";
import { useApp } from "../contexte";

/** Visage de Rafik dans un médaillon (fond dégradé AFI). `etat` ajoute la pastille « en ligne ». */
export function RafikAvatar({ taille = 40, etat, anneau = false, className = "" }:
  { taille?: number; etat?: "pret" | "occupe" | "hors"; anneau?: boolean; className?: string }) {
  const src = taille > 64 ? visage : visagePetit;
  const pastille = { pret: "bg-[#2fbf71]", occupe: "bg-ciel animate-pulse", hors: "bg-[#c2cfda]" };
  return (
    <span className={`relative inline-flex shrink-0 ${className}`} style={{ width: taille, height: taille }}>
      <span className={`block h-full w-full overflow-hidden rounded-full bg-[radial-gradient(circle_at_50%_30%,#e0f4fb_0%,#bfe3f3_45%,#7fbfdc_100%)] ${anneau ? "ring-2 ring-white shadow-[0_4px_14px_-4px_rgb(11_34_56/.5)]" : ""}`}>
        <img src={src} alt="Rafik" draggable={false} className="h-full w-full scale-[1.06] object-cover object-top" />
      </span>
      {etat && <span className={`absolute bottom-0 end-0 block rounded-full ring-2 ring-white ${pastille[etat]}`}
        style={{ width: Math.max(9, taille * 0.24), height: Math.max(9, taille * 0.24) }} aria-hidden />}
    </span>
  );
}

/** Bouton flottant « parler à Rafik » : son visage, un halo aux couleurs de l'AFI et une bulle de bienvenue. */
export function LanceurRafik({ alertes = 0 }: { alertes?: number }) {
  const { setChatOuvert, langue, session } = useApp();
  const ar = langue === "ar";
  const cle = `rafik.bulle.${session?.utilisateur.id ?? "x"}.${new Date().toDateString()}`;
  const [bulle, setBulle] = useState(false);
  useEffect(() => {
    if (sessionStorage.getItem(cle)) return;
    const a = window.setTimeout(() => setBulle(true), 1400);
    const b = window.setTimeout(() => { setBulle(false); sessionStorage.setItem(cle, "1"); }, 11000);
    return () => { clearTimeout(a); clearTimeout(b); };
  }, [cle]);
  const prenom = session?.utilisateur.nom.split(" ")[0] ?? "";
  const ouvrir = () => { setBulle(false); sessionStorage.setItem(cle, "1"); setChatOuvert(true); };
  return (
    <div className="no-print fixed bottom-6 end-6 z-40 flex items-end gap-3">
      {bulle && (
        <div className="bulle-rafik relative mb-3 max-w-[270px] rounded-2xl rounded-ee-sm border border-line bg-panel px-4 py-3 text-[13.5px] leading-snug text-ink shadow-[var(--shadow-flotte)]" role="status">
          <button type="button" onClick={() => { setBulle(false); sessionStorage.setItem(cle, "1"); }} aria-label={ar ? "إغلاق" : "Fermer"}
            className="absolute end-1.5 top-1.5 rounded p-0.5 text-ink-3 hover:text-ink"><X size={13} /></button>
          <p className="pe-3 font-semibold">{ar ? `مرحبا ${prenom} !` : `Bonjour ${prenom} !`} <span className="vague">👋</span></p>
          <p className="mt-0.5 text-ink-2">{ar ? "أنا رفيق. سؤال عن صفقة أو أجل أو نص… أو رسم بياني ؟"
            : "Je suis Rafik. Une question sur un marché, un délai, un texte… ou un graphique ?"}</p>
          {alertes > 0 && <button type="button" onClick={ouvrir} className="mt-2 text-[12.5px] font-semibold text-stamp hover:underline">
            {ar ? `${alertes} آجال منقضية : لنراها معا` : `${alertes} échéance(s) en retard : voyons-les ensemble`}</button>}
        </div>
      )}
      <button type="button" onClick={ouvrir} data-visite="bouton-rafik" aria-label={ar ? "اسأل رفيق" : "Parler à Rafik"}
        title={ar ? "اسأل رفيق" : "Parler à Rafik"}
        className="rafik-halo group relative isolate rounded-full transition-transform duration-200 hover:scale-[1.07] active:scale-95">
        <RafikAvatar taille={64} anneau />
        {alertes > 0 && (
          <span className="absolute -top-1 -end-1 flex h-6 min-w-6 items-center justify-center rounded-full bg-stamp px-1.5 text-[12px] font-bold text-white ring-2 ring-white tnum">{alertes}</span>
        )}
        <span className="pointer-events-none absolute bottom-full end-0 mb-2 whitespace-nowrap rounded-lg bg-ink px-2.5 py-1 text-[12.5px] font-medium text-white opacity-0 shadow-lg transition-opacity group-hover:opacity-100">
          {ar ? "اسأل رفيق" : "Parler à Rafik"}
        </span>
      </button>
    </div>
  );
}
