// Gestion des accès (espace Admin) : demandes en attente, rôles attribués, désactivation, mot de passe.
// Les trois rôles et leurs droits sont ceux de Rafik, inchangés ; l'administrateur choisit seulement qui les reçoit.
import { Check, KeyRound, Search, UserPlus, Users, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { apiAdmin } from "../api";

interface U { id: number; nom: string; service: string | null; motif: string | null; statut: string; roles: string[];
  cree_le: string; decide_par: string | null; decide_le: string | null; derniere_connexion: string | null }
type Roles = Record<string, { libelle: string; libelle_ar: string; description: string }>;

const STATUT: Record<string, [string, string]> = {
  en_attente: ["En attente", "bg-saffron-soft text-saffron"], approuve: ["Actif", "bg-olive-soft text-olive"],
  desactive: ["Désactivé", "bg-paper text-ink-3"], refuse: ["Refusé", "bg-stamp-soft text-stamp"],
};
const date = (d?: string | null) => d ? new Date(d).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";

function ChoixRoles({ roles, valeur, onChange }: { roles: Roles; valeur: string[]; onChange: (r: string[]) => void }) {
  return (
    <div className="flex flex-wrap gap-2">
      {Object.entries(roles).map(([k, r]) => {
        const on = valeur.includes(k);
        return (
          <button key={k} type="button" aria-pressed={on} title={r.description}
            onClick={() => onChange(on ? valeur.filter((x) => x !== k) : [...valeur, k])}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[13px] ${on ? "border-afi-2 bg-steel-soft font-medium text-afi" : "border-line-2 text-ink-2 hover:border-ink"}`}>
            {on && <Check size={13} />}{r.libelle}
          </button>
        );
      })}
    </div>
  );
}

export function Utilisateurs({ apres }: { apres?: () => void }) {
  const [d, setD] = useState<{ utilisateurs: U[]; roles: Roles } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [choix, setChoix] = useState<Record<number, string[]>>({});
  const [edition, setEdition] = useState<number | null>(null);
  const [confirmer, setConfirmer] = useState<string | null>(null);
  const [mdp, setMdp] = useState<{ id: number; valeur: string } | null>(null);
  const [q, setQ] = useState("");
  const [creation, setCreation] = useState(false);
  const charger = () => apiAdmin.get<{ utilisateurs: U[]; roles: Roles }>("/api/admin/utilisateurs").then(setD).catch((e) => setErr(e.message));
  useEffect(() => { charger(); }, []);
  const attente = useMemo(() => (d?.utilisateurs ?? []).filter((u) => u.statut === "en_attente"), [d]);
  const comptes = useMemo(() => (d?.utilisateurs ?? []).filter((u) => u.statut !== "en_attente"
    && (!q || u.nom.toLowerCase().includes(q.toLowerCase()) || (u.service ?? "").toLowerCase().includes(q.toLowerCase()))), [d, q]);
  if (err) return <p role="alert" className="text-stamp">{err}</p>;
  if (!d) return <p className="text-ink-3">Chargement…</p>;

  async function agir(u: U, action: string, corps: object = {}, texte = "") {
    setMsg(null);
    try {
      await apiAdmin.post(`/api/admin/utilisateurs/${u.id}/${action}`, corps);
      setMsg(texte); setEdition(null); setConfirmer(null); setMdp(null); await charger(); apres?.();
    } catch (e: any) { setMsg(`Erreur : ${e.message}`); }
  }
  const lib = (r: string) => d.roles[r]?.libelle ?? r;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-[24px] font-bold text-ink"><Users size={22} /> Utilisateurs et accès</h1>
          <p className="mt-1 text-[14px] text-ink-2">Validez les demandes et attribuez un ou plusieurs rôles. Un changement prend effet immédiatement, y compris sur une session ouverte.</p>
        </div>
        <button type="button" onClick={() => setCreation(!creation)} className="inline-flex items-center gap-1.5 rounded-md bg-afi px-3 py-1.5 text-[13.5px] font-medium text-white hover:bg-ink">
          <UserPlus size={15} /> Créer un compte
        </button>
      </div>
      {msg && <p role="status" className={`rounded-md px-3 py-2 text-[13.5px] ${msg.startsWith("Erreur") ? "bg-stamp-soft text-stamp" : "bg-olive-soft text-olive"}`}>{msg}</p>}
      {creation && <Creation roles={d.roles} fermer={() => setCreation(false)} apres={(nom) => { setCreation(false); setMsg(`Compte « ${nom} » créé et actif.`); charger(); }} />}

      <section className="carte overflow-hidden">
        <div className="flex items-center gap-2 border-b border-line bg-saffron-soft/40 px-4 py-3">
          <h2 className="font-semibold text-ink">Demandes en attente</h2>
          <span className="rounded-full bg-saffron px-2 text-[12px] font-semibold text-white tnum">{attente.length}</span>
        </div>
        {attente.length === 0 ? <p className="p-4 text-[13.5px] text-ink-3">Aucune demande en attente.</p> : (
          <ul className="divide-y divide-line">
            {attente.map((u) => (
              <li key={u.id} className="grid gap-3 p-4 lg:grid-cols-[1fr_auto]">
                <div>
                  <p className="font-semibold text-ink" dir="auto">{u.nom}</p>
                  <p className="text-[13px] text-ink-3">{u.service ? `${u.service} · ` : ""}demande du {date(u.cree_le)}</p>
                  {u.motif && <p className="mt-1 text-[13.5px] text-ink-2" dir="auto">« {u.motif} »</p>}
                  <div className="mt-3"><ChoixRoles roles={d.roles} valeur={choix[u.id] ?? []} onChange={(r) => setChoix({ ...choix, [u.id]: r })} /></div>
                </div>
                <div className="flex items-start gap-2">
                  <button type="button" disabled={!(choix[u.id] ?? []).length}
                    title={(choix[u.id] ?? []).length ? undefined : "Choisissez au moins un rôle"}
                    onClick={() => agir(u, "approuver", { roles: choix[u.id] }, `Accès de « ${u.nom} » approuvé : ${(choix[u.id] ?? []).map(lib).join(", ")}.`)}
                    className="inline-flex items-center gap-1.5 rounded-md bg-olive px-3 py-1.5 text-[13.5px] font-medium text-white hover:bg-ink disabled:opacity-40">
                    <Check size={15} /> Approuver
                  </button>
                  {confirmer === `refus-${u.id}` ? (
                    <span className="flex items-center gap-1.5 text-[13px]">Refuser ?
                      <button type="button" onClick={() => agir(u, "refuser", {}, `Demande de « ${u.nom} » refusée.`)} className="rounded-md border border-stamp px-2 py-1 text-stamp">Oui</button>
                      <button type="button" onClick={() => setConfirmer(null)} className="px-1 text-ink-3">Non</button></span>
                  ) : (
                    <button type="button" onClick={() => setConfirmer(`refus-${u.id}`)} className="inline-flex items-center gap-1.5 rounded-md border border-line-2 px-3 py-1.5 text-[13.5px] hover:border-stamp hover:text-stamp"><X size={15} /> Refuser</button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="carte overflow-hidden">
        <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
          <h2 className="font-semibold text-ink">Comptes <span className="font-normal text-ink-3 tnum">({comptes.length})</span></h2>
          <label className="ms-auto flex items-center gap-2 rounded-md border border-line-2 px-2.5 py-1"><Search size={14} className="text-ink-3" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nom ou service" aria-label="Chercher un compte" className="bg-transparent text-[13.5px] outline-none" /></label>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-[13.5px]">
            <thead className="bg-paper text-[12px] text-ink-2"><tr>
              {["Nom", "Statut", "Rôles", "Dernière connexion", ""].map((h) => <th key={h} className="px-4 py-2 text-start font-medium">{h}</th>)}
            </tr></thead>
            <tbody>
              {comptes.map((u) => (
                <tr key={u.id} className="border-t border-line align-top">
                  <td className="px-4 py-3"><p className="font-medium text-ink" dir="auto">{u.nom}</p>{u.service && <p className="text-[12.5px] text-ink-3">{u.service}</p>}</td>
                  <td className="px-4 py-3"><span className={`rounded-full px-2 py-0.5 text-[12px] font-medium ${STATUT[u.statut]?.[1]}`}>{STATUT[u.statut]?.[0] ?? u.statut}</span></td>
                  <td className="px-4 py-3">
                    {edition === u.id ? (
                      <div className="space-y-2">
                        <ChoixRoles roles={d.roles} valeur={choix[u.id] ?? u.roles} onChange={(r) => setChoix({ ...choix, [u.id]: r })} />
                        <div className="flex gap-2">
                          <button type="button" disabled={!(choix[u.id] ?? u.roles).length}
                            onClick={() => agir(u, u.statut === "approuve" ? "roles" : "approuver", { roles: choix[u.id] ?? u.roles }, `Rôles de « ${u.nom} » mis à jour.`)}
                            className="rounded-md bg-afi px-2.5 py-1 text-[13px] text-white disabled:opacity-40">Enregistrer</button>
                          <button type="button" onClick={() => setEdition(null)} className="text-[13px] text-ink-3">Annuler</button>
                        </div>
                      </div>
                    ) : (
                      <div className="flex flex-wrap gap-1.5">{u.roles.length ? u.roles.map((r) => <span key={r} className="rounded-full bg-steel-soft px-2 py-0.5 text-[12.5px] text-afi">{lib(r)}</span>) : <span className="text-ink-3">—</span>}</div>
                    )}
                  </td>
                  <td className="px-4 py-3 text-ink-3 tnum">{date(u.derniere_connexion)}</td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap justify-end gap-1.5">
                      {edition !== u.id && u.statut !== "refuse" && <button type="button" onClick={() => { setEdition(u.id); setChoix({ ...choix, [u.id]: u.roles }); }} className="rounded-md border border-line-2 px-2.5 py-1 text-[13px] hover:border-ink">Rôles</button>}
                      {u.statut === "refuse" && <button type="button" onClick={() => { setEdition(u.id); setChoix({ ...choix, [u.id]: [] }); }} className="rounded-md border border-line-2 px-2.5 py-1 text-[13px] hover:border-ink">Approuver</button>}
                      {u.statut === "approuve" && (confirmer === `desac-${u.id}`
                        ? <span className="flex items-center gap-1 text-[13px]">Désactiver ? <button type="button" onClick={() => agir(u, "desactiver", {}, `Compte « ${u.nom} » désactivé.`)} className="rounded-md border border-stamp px-2 py-0.5 text-stamp">Oui</button><button type="button" onClick={() => setConfirmer(null)} className="px-1 text-ink-3">Non</button></span>
                        : <button type="button" onClick={() => setConfirmer(`desac-${u.id}`)} className="rounded-md border border-line-2 px-2.5 py-1 text-[13px] hover:border-stamp hover:text-stamp">Désactiver</button>)}
                      {u.statut === "desactive" && <button type="button" onClick={() => agir(u, "reactiver", {}, `Compte « ${u.nom} » réactivé.`)} className="rounded-md border border-line-2 px-2.5 py-1 text-[13px] hover:border-olive hover:text-olive">Réactiver</button>}
                      {u.statut !== "refuse" && <button type="button" onClick={() => setMdp({ id: u.id, valeur: "" })} title="Nouveau mot de passe" aria-label={`Nouveau mot de passe pour ${u.nom}`} className="rounded-md border border-line-2 p-1.5 hover:border-ink"><KeyRound size={14} /></button>}
                    </div>
                    {mdp?.id === u.id && (
                      <form onSubmit={(e) => { e.preventDefault(); agir(u, "mot_de_passe", { mot_de_passe: mdp.valeur }, `Nouveau mot de passe fixé pour « ${u.nom} » : communiquez-le lui en personne.`); }}
                        className="mt-2 flex justify-end gap-1.5">
                        <input id={`mdp-${u.id}`} type="text" value={mdp.valeur} onChange={(e) => setMdp({ id: u.id, valeur: e.target.value })} minLength={8} required placeholder="8 caractères au moins"
                          className="w-44 rounded-md border border-line-2 px-2 py-1 text-[13px]" />
                        <button type="submit" className="rounded-md bg-afi px-2.5 py-1 text-[13px] text-white">Fixer</button>
                        <button type="button" onClick={() => setMdp(null)} className="text-[13px] text-ink-3">Annuler</button>
                      </form>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {comptes.length === 0 && <p className="p-4 text-[13.5px] text-ink-3">Aucun compte.</p>}
        </div>
      </section>
    </div>
  );
}

function Creation({ roles, fermer, apres }: { roles: Roles; fermer: () => void; apres: (nom: string) => void }) {
  const [nom, setNom] = useState("");
  const [mdp, setMdp] = useState("");
  const [service, setService] = useState("");
  const [r, setR] = useState<string[]>([]);
  const [err, setErr] = useState<string | null>(null);
  async function creer() {
    try { await apiAdmin.post("/api/admin/utilisateurs", { nom, mot_de_passe: mdp, service: service || null, roles: r }); apres(nom); }
    catch (e: any) { setErr(e.message); }
  }
  return (
    <form onSubmit={(e) => { e.preventDefault(); creer(); }} className="carte space-y-3 p-4">
      <h2 className="font-semibold text-ink">Nouveau compte (actif immédiatement)</h2>
      <div className="grid gap-3 md:grid-cols-3">
        <label className="text-[13px] text-ink-2">Nom et prénom<input id="nouveau-nom" value={nom} onChange={(e) => setNom(e.target.value)} required dir="auto" className="mt-1 w-full rounded-md border border-line-2 px-2.5 py-1.5" /></label>
        <label className="text-[13px] text-ink-2">Mot de passe initial<input id="nouveau-mdp" value={mdp} onChange={(e) => setMdp(e.target.value)} required minLength={8} className="mt-1 w-full rounded-md border border-line-2 px-2.5 py-1.5" /></label>
        <label className="text-[13px] text-ink-2">Service (facultatif)<input id="nouveau-service" value={service} onChange={(e) => setService(e.target.value)} dir="auto" className="mt-1 w-full rounded-md border border-line-2 px-2.5 py-1.5" /></label>
      </div>
      <ChoixRoles roles={roles} valeur={r} onChange={setR} />
      {err && <p role="alert" className="text-[13px] text-stamp">{err}</p>}
      <div className="flex gap-2">
        <button type="submit" disabled={!r.length} className="rounded-md bg-afi px-3 py-1.5 text-[13.5px] font-medium text-white disabled:opacity-40">Créer</button>
        <button type="button" onClick={fermer} className="rounded-md border border-line-2 px-3 py-1.5 text-[13.5px]">Annuler</button>
      </div>
    </form>
  );
}
