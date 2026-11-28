"""Compréhension structurée d'une question (contrat Pydantic) et routage par l'intention.

Graphe de décision de Dalila (chaque étape ne passe la main que si elle n'a rien décidé) :

    question ─► normaliser (P1 : langue, écriture, concepts, lieux corrigés)
             ─► règles (agent.filets : service, contact, zone citée, critères, comparaison…)   ~0 s
             ─► sens   (intention bge-m3 : agent.intentions, puis route_par_intention)         ~0,2 s
             ─► LLM    (qwen2.5:7b avec outils, seulement si rien n'a décidé)                  10-30 s
             ─► mode dégradé (« je ne sais pas » + contact de l'AFI)
    puis ─► garde-fous (nombres, sources, langue) ─► rediger (langue du visiteur)

La Comprehension est l'objet que les étapes se passent : un contrat typé et validé (Pydantic), journalisé avec
chaque réponse. Elle ne dépend d'aucun LLM.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# Intention sémantique → nom du service cherché dans la FAQ (service_afi)
SERVICE_PAR_INTENTION = {
    "service_hypotheque": "hypothèque", "service_mainlevee": "mainlevée", "service_copie_conforme": "copie conforme",
    "service_situation_fonciere": "situation foncière", "service_acte_precision": "acte de précision",
    "service_leasing": "autorisation de vente leasing", "encheres": "vente aux enchères",
    "documents_achat": "documents pour acheter un lot",
}


class Lieu(BaseModel):
    type: Literal["zone", "gouvernorat"]
    nom: str
    code_zone: Optional[int] = None
    gouvernorat: Optional[str] = None
    forme_lue: str = ""
    score: float = Field(1.0, ge=0, le=1)


class Comprehension(BaseModel):
    """Ce que Dalila a compris d'une question, avant de choisir un outil."""
    message: str
    langue: str = "fr"
    ecriture: str = "latin"
    question_fr: str = ""
    concepts: list[str] = []
    lieux: list[Lieu] = []
    zones: list[int] = []
    gouvernorats: list[str] = []
    surface_min: Optional[float] = None
    commodite: Optional[str] = None
    intention: Optional[str] = None
    confiance: Optional[float] = None
    source_intention: Optional[Literal["regles", "sens", "llm"]] = None

    @property
    def concepts_du_domaine(self) -> list[str]:
        return [c for c in self.concepts if not c.startswith("Lieu:") and c not in ("Vouloir", "Chercher", "Ou", "Combien")]


def comprendre(message: str, concepts: Optional[list[str]] = None, compris: Optional[dict] = None) -> Comprehension:
    """Comprehension à partir des concepts de P1 et du résolveur de lieux (sans LLM, sans intention)."""
    from agent import agent

    compris = compris or {}
    lieux = [Lieu(**{k: l.get(k) for k in Lieu.model_fields if k in l}) for l in agent._lieux(message)]
    indices = agent.indices_de_recherche(concepts)
    return Comprehension(
        message=message, langue=compris.get("lang") or "fr", ecriture=compris.get("ecriture") or "latin",
        question_fr=compris.get("question_fr") or message, concepts=list(concepts or []), lieux=lieux,
        zones=[l.code_zone for l in lieux if l.type == "zone" and l.code_zone is not None],
        gouvernorats=list(dict.fromkeys(g for g in indices["lieux"] if g in agent._NOMS_GOUVERNORATS)),
        surface_min=indices.get("surface_min"), commodite=indices.get("commodite"),
    )


def route_par_intention(comp: Comprehension) -> Optional[list[tuple[str, dict]] | dict]:
    """Outils à lancer pour l'intention reconnue par le sens, ou réponse fixe (dict), ou None.

    Appelé seulement quand les règles n'ont rien décidé.
    """
    from agent import agent, intentions

    intention = intentions.classer(comp.message)
    if intention is None:
        return None
    comp.intention, comp.confiance, comp.source_intention = intention.nom, intention.score, "sens"
    nom, zone = intention.nom, (comp.zones[0] if comp.zones else None)
    criteres: dict[str, Any] = {c: v for c, v in (("surface_min", comp.surface_min), ("commodite", comp.commodite)) if v}

    if nom in SERVICE_PAR_INTENTION:
        return [("service_afi", agent.executer_outil("service_afi", {"nom": SERVICE_PAR_INTENTION[nom]}))]
    if nom == "contact":
        return [("contact_afi", agent.executer_outil("contact_afi", {}))]
    if nom in ("incitations", "obligations_delais"):
        return agent._documents(comp.message, zone) or None
    if nom == "regles_construction":
        if zone is not None and "regles_zone" in agent.FONCTIONS:
            return [("regles_zone", agent.executer_outil("regles_zone", {"code_zone": zone}))]
        return agent._documents(comp.message, zone) or None
    if nom == "prix" and zone is not None:
        return [("details_zone", agent.executer_outil("details_zone", {"zone_id": zone}))]
    if nom in ("prix", "recherche_zones"):
        if zone is not None:
            return [("details_zone", agent.executer_outil("details_zone", {"zone_id": zone}))]
        cibles = comp.gouvernorats or [None]
        return [("rechercher_zones", agent.executer_outil("rechercher_zones", criteres | ({"gouvernorat": g} if g else {})))
                for g in cibles[:4]]
    if nom == "salutation":
        return agent.reponse_fixe(agent.MESSAGE_ACCUEIL)
    if nom == "hors_sujet" and not comp.concepts_du_domaine and not comp.lieux:
        return agent.reponse_fixe(agent.MESSAGE_HORS_SUJET, avec_contact=True)
    return None
