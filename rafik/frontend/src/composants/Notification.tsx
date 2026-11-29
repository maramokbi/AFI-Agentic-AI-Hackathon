import { CheckCircle2, Info, TriangleAlert, X } from "lucide-react";
import { useEffect } from "react";
import { useApp } from "../contexte";

/** Retour bref après une action : succès, information ou erreur (fermeture automatique). */
export function Notification() {
  const { notification, notifier } = useApp();
  useEffect(() => {
    if (!notification) return;
    const t = window.setTimeout(() => notifier("", "info"), 4500);
    return () => clearTimeout(t);
  }, [notification?.n]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!notification?.texte) return null;
  const ton = notification.ton;
  const I = ton === "erreur" ? TriangleAlert : ton === "info" ? Info : CheckCircle2;
  const c = ton === "erreur" ? "border-stamp/30 text-stamp" : ton === "info" ? "border-steel/30 text-steel" : "border-olive/30 text-olive";
  return (
    <div role="status" aria-live="polite" className={`apparaitre fixed bottom-5 start-1/2 z-[70] flex -translate-x-1/2 items-center gap-2.5 rounded-xl border bg-panel px-4 py-3 text-[14px] font-medium shadow-xl rtl:translate-x-1/2 ${c}`}>
      <I size={18} /> <span className="text-ink">{notification.texte}</span>
      <button type="button" onClick={() => notifier("", "info")} aria-label="Fermer" className="ms-2 text-ink-3 hover:text-ink"><X size={15} /></button>
    </div>
  );
}
