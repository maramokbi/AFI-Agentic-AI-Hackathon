"""Comptes des employés : demande d'accès, validation par l'administrateur, rôles attribués, sessions.

- Un employé crée son compte (nom + mot de passe) : le compte reste « en attente » ; aucune donnée n'est accessible.
- L'administrateur (espace Admin) approuve la demande et attribue un ou plusieurs des trois rôles existants
  (agent des marchés, Direction générale, administrateur juridique), ou la refuse ; il peut ensuite modifier les rôles,
  désactiver le compte ou fixer un nouveau mot de passe.
- Une fois connecté, l'employé travaille avec un de SES rôles à la fois (choix possible s'il en a plusieurs) ; les
  droits de chaque rôle sont ceux de droits.py, inchangés. Le serveur refuse tout rôle non attribué.

Mots de passe : PBKDF2-SHA256 (200 000 itérations, sel aléatoire). Sessions : jeton signé HMAC, 12 heures ; le secret
est conservé dans data/prive/ (jamais dans Git) pour que les sessions survivent à un redémarrage.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import secrets
import time

from sqlalchemy import func, select

from .config import reglages
from .db import session
from .droits import ROLES
from .models import Journal, Utilisateur

ITERATIONS = 200_000
DUREE_SESSION_S = 12 * 3600
_ECHECS: dict[str, list[float]] = {}


class ErreurCompte(ValueError):
    def __init__(self, message: str, code: int = 422):
        super().__init__(message)
        self.code = code


def _secret() -> bytes:
    f = reglages().dossier_sources.parent / "secret_sessions.key"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(secrets.token_bytes(32))
    return f.read_bytes()


def hacher(mdp: str, sel: bytes | None = None) -> str:
    sel = sel or secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", mdp.encode(), sel, ITERATIONS)
    return f"pbkdf2${ITERATIONS}${sel.hex()}${h.hex()}"


def verifier_mdp(mdp: str, hache: str) -> bool:
    try:
        _, it, sel, h = hache.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", mdp.encode(), bytes.fromhex(sel), int(it))
        return hmac.compare_digest(calc.hex(), h)
    except (ValueError, AttributeError):
        return False


def _nom_normal(nom: str) -> str:
    return " ".join((nom or "").split())


def _valider_mdp(mdp: str) -> None:
    if len(mdp or "") < 8:
        raise ErreurCompte("Le mot de passe doit contenir au moins 8 caractères.")


def decrire(u: Utilisateur) -> dict:
    return {"id": u.id, "nom": u.nom, "service": u.service, "motif": u.motif, "statut": u.statut,
            "roles": [r for r in (u.roles or []) if r in ROLES], "cree_le": u.cree_le, "decide_par": u.decide_par,
            "decide_le": u.decide_le, "derniere_connexion": u.derniere_connexion, "note_admin": u.note_admin}


# --------------------------------------------------------------------------- employé
def demander_acces(nom: str, mdp: str, service: str | None = None, motif: str | None = None) -> dict:
    nom = _nom_normal(nom)
    if len(nom) < 3:
        raise ErreurCompte("Indiquez votre nom complet (au moins 3 caractères).")
    _valider_mdp(mdp)
    with session() as s:
        if s.execute(select(Utilisateur).where(func.lower(Utilisateur.nom) == nom.lower())).scalar_one_or_none():
            raise ErreurCompte("Ce nom est déjà utilisé : connectez-vous, ou ajoutez un prénom ou un service pour le distinguer.", 409)
        u = Utilisateur(nom=nom, mot_de_passe=hacher(mdp), statut="en_attente", roles=[],
                        service=(service or "").strip()[:120] or None, motif=(motif or "").strip()[:300] or None)
        s.add(u)
        s.flush()
        s.add(Journal(role="systeme", action="acces_demande", objet=nom, details={"service": u.service}))
        return decrire(u)


def connecter(nom: str, mdp: str, client: str = "local") -> dict:
    maintenant = time.time()
    cle = f"{client}|{_nom_normal(nom).lower()}"
    essais = [t for t in _ECHECS.get(cle, []) if maintenant - t < 300]
    if len(essais) >= 6:
        raise ErreurCompte("Trop d'essais : réessayez dans 5 minutes.", 429)
    with session() as s:
        u = s.execute(select(Utilisateur).where(func.lower(Utilisateur.nom) == _nom_normal(nom).lower())).scalar_one_or_none()
        if not u or not verifier_mdp(mdp, u.mot_de_passe):
            _ECHECS[cle] = essais + [maintenant]
            raise ErreurCompte("Nom ou mot de passe incorrect.", 401)
        if u.statut == "en_attente":
            raise ErreurCompte("Votre demande d'accès est en attente de validation par l'administrateur.", 403)
        if u.statut == "refuse":
            raise ErreurCompte("Votre demande d'accès a été refusée. Contactez l'administrateur.", 403)
        if u.statut == "desactive" or not [r for r in (u.roles or []) if r in ROLES]:
            raise ErreurCompte("Votre compte est désactivé ou sans rôle attribué. Contactez l'administrateur.", 403)
        _ECHECS.pop(cle, None)
        u.derniere_connexion = dt.datetime.now()
        s.add(Journal(role="systeme", action="connexion", objet=u.nom))
        fin = int(maintenant + DUREE_SESSION_S)
        charge = base64.urlsafe_b64encode(f"{u.id}|{fin}|{secrets.token_hex(4)}".encode()).decode()
        sig = hmac.new(_secret(), charge.encode(), hashlib.sha256).hexdigest()
        return {"jeton": f"{charge}.{sig}", "expire": fin, "utilisateur": decrire(u)}


def lire_jeton(jeton: str | None) -> dict | None:
    """Utilisateur approuvé correspondant au jeton (relu en base : un rôle retiré prend effet immédiatement)."""
    if not jeton or "." not in jeton:
        return None
    charge, sig = jeton.rsplit(".", 1)
    if not hmac.compare_digest(sig, hmac.new(_secret(), charge.encode(), hashlib.sha256).hexdigest()):
        return None
    try:
        uid, fin, _ = base64.urlsafe_b64decode(charge.encode()).decode().split("|")
    except (ValueError, UnicodeDecodeError):
        return None
    if int(fin) < time.time():
        return None
    with session() as s:
        u = s.get(Utilisateur, int(uid))
        if not u or u.statut != "approuve":
            return None
        d = decrire(u)
    return d if d["roles"] else None


def changer_mdp(uid: int, ancien: str, nouveau: str) -> None:
    _valider_mdp(nouveau)
    with session() as s:
        u = s.get(Utilisateur, uid)
        if not u or not verifier_mdp(ancien, u.mot_de_passe):
            raise ErreurCompte("Mot de passe actuel incorrect.", 401)
        u.mot_de_passe = hacher(nouveau)
        s.add(Journal(role="systeme", action="mot_de_passe_change", objet=u.nom))


# --------------------------------------------------------------------------- administrateur
def lister() -> list[dict]:
    with session() as s:
        ordre = {"en_attente": 0, "approuve": 1, "desactive": 2, "refuse": 3}
        us = s.execute(select(Utilisateur)).scalars().all()
        return [decrire(u) for u in sorted(us, key=lambda u: (ordre.get(u.statut, 9), u.nom.lower()))]


def _roles_valides(roles: list[str]) -> list[str]:
    r = [x for x in dict.fromkeys(roles or []) if x in ROLES]
    if not r:
        raise ErreurCompte("Attribuez au moins un rôle.")
    return r


def decider(uid: int, action: str, par: str, roles: list[str] | None = None, note: str | None = None,
            mot_de_passe: str | None = None) -> dict:
    with session() as s:
        u = s.get(Utilisateur, uid)
        if not u:
            raise ErreurCompte("Compte introuvable.", 404)
        avant = {"statut": u.statut, "roles": list(u.roles or [])}
        if action == "approuver":
            u.roles, u.statut = _roles_valides(roles or []), "approuve"
        elif action == "roles":
            if u.statut != "approuve":
                raise ErreurCompte("Approuvez d'abord la demande.")
            u.roles = _roles_valides(roles or [])
        elif action == "refuser":
            u.statut, u.roles = "refuse", []
        elif action == "desactiver":
            u.statut = "desactive"
        elif action == "reactiver":
            if not u.roles:
                raise ErreurCompte("Ce compte n'a aucun rôle : approuvez-le avec au moins un rôle.")
            u.statut = "approuve"
        elif action == "mot_de_passe":
            _valider_mdp(mot_de_passe or "")
            u.mot_de_passe = hacher(mot_de_passe or "")
        else:
            raise ErreurCompte(f"Action inconnue : {action}")
        if note is not None:
            u.note_admin = note.strip()[:300] or None
        u.decide_par, u.decide_le = par, dt.datetime.now()
        s.add(Journal(role="admin_donnees", action=f"acces_{action}", objet=u.nom,
                      details={"par": par, "avant": avant, "apres": {"statut": u.statut, "roles": u.roles}}))
        return decrire(u)


def creer_par_admin(nom: str, mdp: str, roles: list[str], par: str, service: str | None = None) -> dict:
    d = demander_acces(nom, mdp, service, "Compte créé par l'administrateur")
    return decider(d["id"], "approuver", par, roles)
