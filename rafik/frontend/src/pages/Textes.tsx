import { Search } from "lucide-react";
import { useState } from "react";
import { api } from "../api";
import { useApp } from "../contexte";
import { dateCourte, montant } from "../format";
import { Bouton, Etat, Simule, Tampon, Titre, useDonnees } from "../ui";

const RANGS: Record<string, string> = { reglementaire: "Texte réglementaire", doctrine: "Doctrine / guide", interne: "Document interne AFI", contractuel: "Document contractuel" };

export function Textes() {
  const { t, langue, ouvrirArticle } = useApp();
  const { donnees: textes, erreur } = useDonnees<any[]>("/api/textes");
  const [date, setDate] = useState("");
  const { donnees: sommaire } = useDonnees<any>(`/api/textes/D2014-1039/articles${date ? `?date=${date}` : ""}`);
  const [q, setQ] = useState("");
  const [res, setRes] = useState<any[] | null>(null);
  const [filtre, setFiltre] = useState("");

  async function chercher(e: React.FormEvent) {
    e.preventDefault();
    if (q.trim().length < 2) return;
    setRes(null);
    setRes(await api.get(`/api/recherche?q=${encodeURIComponent(q)}${date ? `&date=${date}` : ""}`));
  }
  if (!textes) return <Etat erreur={erreur} />;
  const arts = (sommaire?.articles ?? []).filter((a: any) => !filtre || `${a.numero} ${a.section ?? ""} ${a.apercu}`.toLowerCase().includes(filtre.toLowerCase()));

  return (
    <div className="space-y-10">
      <div>
        <h1 className="text-[24px] font-semibold">{langue === "ar" ? "النصوص" : "Textes de référence"}</h1>
        <p className="mt-1 max-w-3xl text-[14px] text-ink-2">
          Le décret 2014-1039 article par article, en français et en arabe, avec ses versions. Rafik ne répond qu'à partir
          de ces textes ; les notes internes ne sont appliquées qu'après validation par l'administrateur juridique.
        </p>
      </div>

      <section>
        <Titre>{t("recherche_textes")}</Titre>
        <form onSubmit={chercher} className="flex flex-wrap gap-2">
          <label className="flex min-w-72 flex-1 items-center gap-2 rounded-md border border-line-2 bg-panel px-3 py-1.5 focus-within:border-steel">
            <Search size={16} className="text-ink-3" />
            <input value={q} onChange={(e) => setQ(e.target.value)} dir="auto" placeholder="ex. délai d'avis de la commission de contrôle, لجنة الشراءات…"
              className="w-full bg-transparent text-[14px] outline-none" />
          </label>
          <label className="flex items-center gap-2 text-[13px] text-ink-2">{t("lire_a_la_date")}
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="rounded border border-line-2 px-2 py-1 tnum" />
          </label>
          <Bouton type="submit">Chercher</Bouton>
        </form>
        {res && (
          <ol className="mt-4 space-y-3">
            {res.length === 0 && <p className="text-ink-3">{t("aucun_resultat")}</p>}
            {res.map((r, i) => (
              <li key={i} className={`rounded-md border border-line bg-panel p-3 ${r.simule ? "simule-hachures" : ""}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <Tampon libelle={r.reference} numero={r.texte === "D2014-1039" ? r.article : undefined} date={date || undefined} />
                  {r.version !== "initiale" && <span className="text-[12px] text-saffron">version {r.version}</span>}
                  {r.simule && <Simule />}
                  <span className="text-[12px] text-ink-3">{RANGS[r.rang] ?? r.rang}</span>
                </div>
                {r.extraits.fr && <p className="loi mt-2 line-clamp-4 text-[14.5px]">{r.extraits.fr}</p>}
                {r.extraits.ar && <p dir="rtl" lang="ar" className="loi-ar mt-1 line-clamp-3 text-[15px] text-ink-2">{r.extraits.ar}</p>}
              </li>
            ))}
          </ol>
        )}
      </section>

      <div className="grid gap-10 lg:grid-cols-[1fr_1.2fr]">
        <section>
          <Titre>Registre des textes</Titre>
          <ul className="space-y-3">
            {textes.map((x) => (
              <li key={x.code} className={`border-s-2 ps-3 ${x.rang === "reglementaire" ? "border-steel" : "border-olive"} ${x.simule ? "simule-hachures" : ""}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[12.5px] font-medium text-ink-3">{RANGS[x.rang] ?? x.rang}</span>
                  {x.simule && <Simule />}
                  {x.statut_validation !== "valide" && <span className="rounded-sm bg-saffron-soft px-1.5 text-[12px] text-saffron">En attente de validation</span>}
                </div>
                <p className="font-medium">{x.titre}</p>
                {x.titre_ar && <p dir="rtl" lang="ar" className="ar text-[14px] text-ink-2">{x.titre_ar}</p>}
                <p className="text-[12.5px] text-ink-3 tnum">{x.organisme}{x.date_publication ? `, ${dateCourte(x.date_publication)}` : ""}
                  {x.articles ? `, ${x.articles} article(s)` : ""}</p>
                {x.reference_source && <p className="mt-0.5 text-[12.5px] text-ink-3">{x.reference_source}</p>}
              </li>
            ))}
          </ul>
        </section>

        <section>
          <Titre aside={<input value={filtre} onChange={(e) => setFiltre(e.target.value)} placeholder="Filtrer (n°, mot)"
            className="w-40 rounded border border-line-2 px-2 py-1 text-[13px]" />}>
            Décret 2014-1039 : {t("articles").toLowerCase()} {date ? `en vigueur le ${dateCourte(date)}` : "en vigueur"}
          </Titre>
          <ul className="max-h-[34rem] divide-y divide-line overflow-y-auto rounded-md border border-line bg-panel">
            {arts.map((a: any) => (
              <li key={a.numero}>
                <button onClick={() => ouvrirArticle(a.numero, date || undefined)} className="block w-full px-3 py-2 text-start hover:bg-paper">
                  <span className="font-medium tnum">{a.libelle}</span>
                  {a.modifie && <span className="ms-2 text-[12px] text-saffron">modifié en 2018</span>}
                  {a.section && <span className="ms-2 text-[12px] text-ink-3">{a.section}</span>}
                  <span className="mt-0.5 block truncate text-[13px] text-ink-2" dir="auto">{a.apercu}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      </div>
      <Calculateurs />
    </div>
  );
}

/** Outils déterministes accessibles sans l'IA : seuil de l'article 50, commission compétente, calcul de délai. */
function Calculateurs() {
  const [nature, setNature] = useState("travaux");
  const [mt, setMt] = useState("480000");
  const [seuil, setSeuil] = useState<any>(null);
  const [proc, setProc] = useState("simplifiee");
  const [etape, setEtape] = useState("ouverture");
  const [com, setCom] = useState<any>(null);
  const [dep, setDep] = useState("2026-09-30");
  const [duree, setDuree] = useState("90");
  const [unite, setUnite] = useState("jours");
  const [delai, setDelai] = useState<any>(null);
  return (
    <section>
      <Titre>Calculs sans IA</Titre>
      <div className="grid gap-6 md:grid-cols-3">
        <form className="space-y-2" onSubmit={async (e) => { e.preventDefault(); setSeuil(await api.post("/api/outils/seuil", { nature, montant_ttc: Number(mt.replace(/\s/g, "").replace(",", ".")) })); }}>
          <p className="font-medium">Procédure simplifiée ? (art. 50)</p>
          <select value={nature} onChange={(e) => setNature(e.target.value)} className="w-full rounded border border-line-2 px-2 py-1.5 text-[14px]">
            <option value="travaux">Travaux</option><option value="informatique">Études et fournitures informatiques</option>
            <option value="fournitures">Fournitures, autres secteurs</option><option value="etudes">Études, autres secteurs</option>
          </select>
          <input value={mt} onChange={(e) => setMt(e.target.value)} inputMode="decimal" className="w-full rounded border border-line-2 px-2 py-1.5 tnum" aria-label="Valeur estimée TTC (DT)" />
          <Bouton type="submit" ton="contour">Vérifier</Bouton>
          {seuil?.ok && <p className={`text-[13.5px] ${seuil.eligible ? "text-olive" : "text-stamp"}`}>{seuil.conclusion}
            <span className="block text-ink-3">Bornes : {montant(seuil.borne_min)} à {montant(seuil.borne_max)}. <Tampon libelle="Art. 50" numero={50} /></span></p>}
        </form>
        <form className="space-y-2" onSubmit={async (e) => { e.preventDefault(); setCom(await api.get(`/api/outils/commission?procedure=${proc}&etape=${etape}`)); }}>
          <p className="font-medium">Quelle commission ?</p>
          <select value={proc} onChange={(e) => setProc(e.target.value)} className="w-full rounded border border-line-2 px-2 py-1.5 text-[14px]">
            <option value="ordinaire">Procédure ordinaire</option><option value="simplifiee">Procédure simplifiée</option>
          </select>
          <select value={etape} onChange={(e) => setEtape(e.target.value)} className="w-full rounded border border-line-2 px-2 py-1.5 text-[14px]">
            <option value="ouverture">Ouverture des offres</option><option value="evaluation">Évaluation</option>
            <option value="controle">Contrôle</option><option value="avenant">Avenants</option><option value="decision">Décision après avis</option>
          </select>
          <Bouton type="submit" ton="contour">Identifier</Bouton>
          {com?.commissions?.map((c: any) => <p key={c.code} className="text-[13.5px]"><span className="font-medium">{c.nom}</span>
            <span className="block text-ink-3">{c.fondement}</span></p>)}
          {com?.remarque && <p className="text-[12.5px] text-ink-3">{com.remarque}</p>}
        </form>
        <form className="space-y-2" onSubmit={async (e) => { e.preventDefault(); setDelai(await api.get(`/api/outils/delai?depart=${dep}&duree=${duree}&unite=${unite}`)); }}>
          <p className="font-medium">Calculer une échéance</p>
          <input type="date" value={dep} onChange={(e) => setDep(e.target.value)} className="w-full rounded border border-line-2 px-2 py-1.5 tnum" aria-label="Date de départ" />
          <div className="flex gap-2">
            <input value={duree} onChange={(e) => setDuree(e.target.value)} inputMode="numeric" className="w-20 rounded border border-line-2 px-2 py-1.5 tnum" aria-label="Durée" />
            <select value={unite} onChange={(e) => setUnite(e.target.value)} className="flex-1 rounded border border-line-2 px-2 py-1.5 text-[14px]">
              <option value="jours">jours</option><option value="ouvrables">jours ouvrables</option>
            </select>
          </div>
          <Bouton type="submit" ton="contour">Calculer</Bouton>
          {delai && <div className="text-[13.5px]"><p className="font-medium tnum">Échéance : {dateCourte(delai.echeance)}</p>
            {delai.calcul.map((l: string, i: number) => <p key={i} className="text-ink-3">{l}</p>)}</div>}
        </form>
      </div>
    </section>
  );
}
