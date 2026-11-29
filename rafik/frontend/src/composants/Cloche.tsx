// Notifications : événements importants, une couleur par type, compteur des non lues (mémorisées par employé).
import { Bell, CheckCheck, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useApp } from "../contexte";
import { useDonnees } from "../ui";

interface Notif { id: string; type: string; ton: "rouge" | "orange" | "bleu" | "vert" | "violet"; titre: string; titre_ar?: string; detail: string; lien: string; date: string }

export const TONS: Record<Notif["ton"], { point: string; fond: string; fr: string; ar: string }> = {
  rouge: { point: "bg-stamp", fond: "bg-stamp-soft text-stamp", fr: "Urgent", ar: "عاجل" },
  orange: { point: "bg-orange", fond: "bg-saffron-soft text-saffron", fr: "Bientôt", ar: "قريبا" },
  violet: { point: "bg-violet", fond: "bg-violet-soft text-violet", fr: "Règles", ar: "القواعد" },
  bleu: { point: "bg-afi-2", fond: "bg-steel-soft text-steel", fr: "Données", ar: "المعطيات" },
  vert: { point: "bg-olive", fond: "bg-olive-soft text-olive", fr: "Étapes", ar: "المراحل" },
};

export function Cloche() {
  const { session, langue } = useApp();
  const ar = langue === "ar";
  const { donnees } = useDonnees<Notif[]>("/api/notifications");
  const cle = `rafik.notifs_lues.${session?.utilisateur.id ?? "x"}`;
  const [lues, setLues] = useState<Set<string>>(() => { try { return new Set(JSON.parse(localStorage.getItem(cle) || "[]")); } catch { return new Set(); } });
  const [ouvert, setOuvert] = useState(false);
  const [filtre, setFiltre] = useState<string | null>(null);
  const boite = useRef<HTMLDivElement>(null);
  const nav = useNavigate();
  useEffect(() => {
    const f = (e: MouseEvent) => { if (!boite.current?.contains(e.target as Node)) setOuvert(false); };
    document.addEventListener("mousedown", f);
    return () => document.removeEventListener("mousedown", f);
  }, []);
  const notifs = donnees ?? [];
  const nonLues = notifs.filter((n) => !lues.has(n.id));
  const urgentes = nonLues.filter((n) => n.ton === "rouge").length;
  const parTon = useMemo(() => Object.fromEntries(Object.keys(TONS).map((t) => [t, nonLues.filter((n) => n.ton === t).length])), [nonLues]);
  const memoriser = (s: Set<string>) => { setLues(s); try { localStorage.setItem(cle, JSON.stringify([...s].slice(-500))); } catch { /* indisponible */ } };
  const visibles = notifs.filter((n) => !filtre || n.ton === filtre);

  return (
    <div ref={boite} className="relative" data-visite="notifications">
      <button type="button" onClick={() => setOuvert(!ouvert)} aria-expanded={ouvert}
        aria-label={`${ar ? "الإشعارات" : "Notifications"} : ${nonLues.length} ${ar ? "غير مقروءة" : "non lues"}`}
        className="relative flex h-9 w-9 items-center justify-center rounded-full border border-line-2 bg-panel text-ink-2 hover:border-ink hover:text-ink">
        <Bell size={17} />
        {nonLues.length > 0 && (
          <span className={`absolute -end-1.5 -top-1.5 min-w-5 rounded-full px-1 text-center text-[11px] font-bold leading-5 text-white tnum ${urgentes ? "bg-stamp" : "bg-orange"}`}>
            {nonLues.length > 99 ? "99+" : nonLues.length}
          </span>
        )}
      </button>
      {ouvert && (
        <div className="apparaitre absolute end-0 z-50 mt-2 w-[380px] max-w-[92vw] overflow-hidden rounded-xl border border-line bg-panel shadow-xl">
          <div className="flex items-center justify-between border-b border-line px-4 py-3">
            <p className="font-semibold text-ink">{ar ? "الإشعارات" : "Notifications"} <span className="font-normal text-ink-3 tnum">({nonLues.length} {ar ? "غير مقروءة" : "non lues"})</span></p>
            <button type="button" onClick={() => memoriser(new Set([...lues, ...notifs.map((n) => n.id)]))} disabled={!nonLues.length}
              className="inline-flex items-center gap-1 text-[12.5px] text-steel hover:underline disabled:opacity-40"><CheckCheck size={14} /> {ar ? "قراءة الكل" : "Tout lire"}</button>
          </div>
          <div className="flex flex-wrap gap-1.5 border-b border-line px-4 py-2">
            {(Object.keys(TONS) as Notif["ton"][]).filter((t) => notifs.some((n) => n.ton === t)).map((t) => (
              <button key={t} type="button" onClick={() => setFiltre(filtre === t ? null : t)} aria-pressed={filtre === t}
                className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[12px] font-medium ${filtre === t ? TONS[t].fond + " ring-1 ring-current" : "bg-paper text-ink-2"}`}>
                <span className={`h-2 w-2 rounded-full ${TONS[t].point}`} />{TONS[t][ar ? "ar" : "fr"]}
                {parTon[t] > 0 && <span className="tnum">{parTon[t]}</span>}
              </button>
            ))}
          </div>
          <ul className="max-h-[60vh] divide-y divide-line overflow-y-auto">
            {visibles.length === 0 && <li className="px-4 py-6 text-center text-[13.5px] text-ink-3">{ar ? "لا إشعارات." : "Aucune notification."}</li>}
            {visibles.map((n) => {
              const lu = lues.has(n.id);
              return (
                <li key={n.id} className={`flex gap-3 px-4 py-3 ${lu ? "opacity-60" : ""}`}>
                  <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${TONS[n.ton].point}`} aria-hidden />
                  <button type="button" onClick={() => { memoriser(new Set([...lues, n.id])); setOuvert(false); nav(n.lien); }} className="min-w-0 flex-1 text-start">
                    <span className={`block text-[13.5px] leading-snug ${lu ? "text-ink-2" : "font-medium text-ink"}`} dir="auto">{ar && n.titre_ar ? n.titre_ar : n.titre}</span>
                    <span className="block text-[12px] text-ink-3">{n.detail}</span>
                  </button>
                  {!lu && <button type="button" onClick={() => memoriser(new Set([...lues, n.id]))} aria-label={ar ? "تمت القراءة" : "Marquer comme lue"}
                    className="self-start rounded p-1 text-ink-3 hover:bg-paper hover:text-ink"><X size={14} /></button>}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
