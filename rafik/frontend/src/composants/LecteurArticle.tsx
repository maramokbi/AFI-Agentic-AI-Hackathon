import { X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useApp } from "../contexte";
import { dateCourte } from "../format";
import { Etat, Simule, Tampon, useDonnees } from "../ui";

interface ArticleLu {
  reference: string; libelle: string; section?: string; version: string; titre: string; titre_ar?: string;
  contenu_fr: string | null; contenu_ar: string | null; url?: string; simule: boolean; date_faits: string;
  en_vigueur_a_la_date: boolean; note_version?: string | null; rang: string; statut_validation: string;
  versions: { version: string; valide_du: string | null; valide_au: string | null; note?: string | null }[];
}

/** Tiroir de lecture d'un article : texte français et arabe côte à côte, version en vigueur à une date. */
export function LecteurArticle() {
  const { article, fermerArticle, t } = useApp();
  const [date, setDate] = useState<string>("");
  const panneau = useRef<HTMLDivElement>(null);
  useEffect(() => { setDate(article?.date ?? ""); }, [article]);
  useEffect(() => {
    if (!article) return;
    panneau.current?.focus();
    const esc = (e: KeyboardEvent) => e.key === "Escape" && fermerArticle();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [article, fermerArticle]);

  const chemin = article
    ? `/api/articles/${article.numero}?texte=${encodeURIComponent(article.texte ?? "D2014-1039")}${date ? `&date=${date}` : ""}`
    : null;
  const { donnees: a, erreur } = useDonnees<ArticleLu>(chemin);
  if (!article) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-ink/30" onClick={fermerArticle}>
      <div ref={panneau} tabIndex={-1} role="dialog" aria-modal="true" aria-label={a?.reference ?? "Article"}
        onClick={(e) => e.stopPropagation()}
        className="flex h-full w-full max-w-4xl flex-col overflow-hidden bg-panel shadow-[0_0_0_1px_var(--color-line)] outline-none">
        <header className="flex items-start gap-4 border-b border-line px-6 py-4">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <Tampon libelle={a?.libelle ?? `Art. ${article.numero}`} ton="steel" />
              {a?.simule && <Simule />}
              {a && a.version !== "initiale" && (
                <span className="rounded-sm bg-saffron-soft px-1.5 py-px text-[12px] font-medium text-saffron">
                  Version {a.version}
                </span>
              )}
            </div>
            <p className="mt-2 text-[14px] text-ink-2">{a?.titre}</p>
            {a?.section && <p className="text-[13px] text-ink-3">{a.section}</p>}
          </div>
          <label className="shrink-0 text-[13px] text-ink-2">
            <span className="block">{t("lire_a_la_date")}</span>
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)}
              className="mt-1 rounded border border-line-2 px-2 py-1 tnum" />
          </label>
          <button onClick={fermerArticle} className="rounded p-1 text-ink-3 hover:text-ink" aria-label={t("fermer")}>
            <X size={20} />
          </button>
        </header>

        {!a ? <div className="p-6"><Etat erreur={erreur} /></div> : (
          <div className="flex-1 overflow-y-auto px-6 py-5">
            {!a.en_vigueur_a_la_date && (
              <p className="mb-4 border-s-4 border-saffron bg-saffron-soft px-3 py-2 text-[14px] text-saffron">
                Aucune version de cet article n'était en vigueur au {dateCourte(a.date_faits)} : version la plus proche affichée.
              </p>
            )}
            <div className="grid gap-8 lg:grid-cols-2">
              <section lang="fr" dir="ltr">
                <h3 className="mb-2 text-[13px] font-medium text-ink-3">Texte français</h3>
                {a.contenu_fr
                  ? a.contenu_fr.split("\n").map((p, i) => <p key={i} className="loi mb-3 text-[16px] text-ink">{p}</p>)
                  : <p className="text-[14px] italic text-ink-3">Texte français de cette version non disponible dans le corpus.</p>}
              </section>
              <section lang="ar" dir="rtl">
                <h3 className="mb-2 text-[13px] font-medium text-ink-3">النص العربي</h3>
                {(a.contenu_ar || "").split("\n").map((p, i) => <p key={i} className="loi-ar mb-3 text-[17px] text-ink">{p}</p>)}
              </section>
            </div>
            <footer className="mt-6 border-t border-line pt-4 text-[13px] text-ink-2">
              <h3 className="mb-2 font-medium text-ink">Versions de l'article</h3>
              <ol className="space-y-1">
                {a.versions.map((v, i) => (
                  <li key={i} className="tnum">
                    <span className="font-medium">{v.version}</span> : du {dateCourte(v.valide_du)}
                    {v.valide_au ? ` au ${dateCourte(v.valide_au)} (exclu)` : " à aujourd'hui"}
                    {v.note && <span className="block text-ink-3">{v.note}</span>}
                  </li>
                ))}
              </ol>
              {a.url && (
                <p className="mt-3">
                  {t("source")} : <a href={a.url} target="_blank" rel="noreferrer" className="text-steel underline">copie consultée</a>.
                  {" "}En cas de divergence, le texte publié au JORT prévaut.
                </p>
              )}
            </footer>
          </div>
        )}
      </div>
    </div>
  );
}
