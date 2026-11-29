"""Accès à l'espace Admin des données : mot de passe (fichier .env) et jeton de session signé (HMAC).

Indépendant des trois rôles métier (agent des marchés, Direction générale, administrateur juridique), qui restent
inchangés : l'Admin des données gère les fichiers de l'AFI, il ne décide rien sur les marchés.
Le secret de signature est tiré au démarrage : redémarrer l'API ferme toutes les sessions Admin.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time

from fastapi import Header, HTTPException

from .config import reglages

_SECRET = secrets.token_bytes(32)
_ECHECS: dict[str, list[float]] = {}


def actif() -> bool:
    return bool(reglages().admin_mot_de_passe)


def connecter(mot_de_passe: str, nom: str, client: str = "local") -> dict:
    if not actif():
        raise HTTPException(503, "Espace Admin désactivé : définir RAFIK_ADMIN_MOT_DE_PASSE dans rafik/.env.")
    maintenant = time.time()
    essais = [t for t in _ECHECS.get(client, []) if maintenant - t < 300]
    if len(essais) >= 5:
        raise HTTPException(429, "Trop d'essais : réessayez dans 5 minutes.")
    if not hmac.compare_digest(mot_de_passe.encode(), reglages().admin_mot_de_passe.encode()):
        _ECHECS[client] = essais + [maintenant]
        raise HTTPException(401, "Mot de passe incorrect.")
    _ECHECS.pop(client, None)
    nom = (nom or "Admin des données").strip()[:40]
    fin = int(maintenant + reglages().admin_duree_session_h * 3600)
    charge = base64.urlsafe_b64encode(f"{fin}|{nom}".encode()).decode()
    sig = hmac.new(_SECRET, charge.encode(), hashlib.sha256).hexdigest()
    return {"jeton": f"{charge}.{sig}", "expire": fin, "nom": nom}


def admin(x_rafik_admin: str | None = Header(default=None)) -> str:
    """Dépendance FastAPI : renvoie le nom de l'administrateur connecté, sinon 401."""
    if not x_rafik_admin or "." not in x_rafik_admin:
        raise HTTPException(401, "Connexion à l'espace Admin requise.")
    charge, sig = x_rafik_admin.rsplit(".", 1)
    if not hmac.compare_digest(sig, hmac.new(_SECRET, charge.encode(), hashlib.sha256).hexdigest()):
        raise HTTPException(401, "Session Admin invalide : reconnectez-vous.")
    fin, nom = base64.urlsafe_b64decode(charge.encode()).decode().split("|", 1)
    if int(fin) < time.time():
        raise HTTPException(401, "Session Admin expirée : reconnectez-vous.")
    return nom
