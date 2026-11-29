"""Requêtes SPARQL sur l'ontologie de Dalila (ontologie/dalila.ttl, chargée une fois en mémoire).

Utilisé par l'agent : service désigné par un concept, secteur → organisme et document officiel,
formes du visiteur → concept. Exposé aussi par l'API : GET /ontologie, POST /ontologie/sparql.

Si le fichier manque, les concepts sont générés en mémoire (sans les zones de la base).
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Optional

from ontologie.generer import DAL, FICHIER

PREFIXES = f"""PREFIX dal: <{DAL}>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""
LIGNES_MAX = 500


@lru_cache(maxsize=1)
def graphe():
    from rdflib import Graph

    g = Graph()
    if FICHIER.exists():
        g.parse(FICHIER, format="turtle")
    else:
        from ontologie.generer import concepts
        concepts(g)
    return g


def vider_cache() -> None:
    graphe.cache_clear()
    service_du_concept.cache_clear()
    secteur.cache_clear()


def _valeur(terme: Any) -> Any:
    if terme is None:
        return None
    try:
        return terme.toPython()
    except AttributeError:
        return str(terme)


def sparql(requete: str, **liaisons: Any) -> list[dict[str, Any]]:
    """Résultats d'une requête SELECT (ou ASK : [{"ask": bool}]). Les préfixes dal:, skos:... sont ajoutés.

    Seules les requêtes de lecture sont acceptées : l'ontologie ne se modifie que par ontologie/generer.py.
    """
    from rdflib import Literal

    corps = re.sub(r"(^|\s)#[^\n]*", " ", requete)          # commentaires (pas le « # » des IRI)
    corps = re.sub(r"<[^>\s]*>|\"[^\"]*\"|'[^']*'", " ", corps)  # IRI et textes
    mot = r"(?<![?$\w:])({})(?![\w:])"                        # mot-clé, pas une variable (?service)
    if not re.search(mot.format("SELECT|ASK"), corps, re.I) or re.search(
            mot.format("INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|SERVICE|CONSTRUCT|DESCRIBE"), corps, re.I):
        raise ValueError("Seules les requêtes SELECT ou ASK sont acceptées.")
    texte = requete if re.search(r"^\s*PREFIX\s+dal:", requete, re.I | re.M) else PREFIXES + requete
    resultat = graphe().query(texte, initBindings={k: Literal(v) if not hasattr(v, "n3") else v
                                                   for k, v in liaisons.items()})
    if resultat.type == "ASK":
        return [{"ask": bool(resultat.askAnswer)}]
    noms = [str(v) for v in resultat.vars]
    return [{n: _valeur(ligne[i]) for i, n in enumerate(noms)} for ligne in list(resultat)[:LIGNES_MAX]]


@lru_cache(maxsize=64)
def service_du_concept(concept: str) -> Optional[str]:
    """Mot-clé de la fiche de service désignée par un concept de normaliser() (« Financement » → « hypothèque »)."""
    lignes = sparql("""SELECT ?motCle WHERE { ?service a dal:ServiceAFI ; dal:designePar ?concept ;
                                                     dal:motCle ?motCle . }""", concept=concept)
    return lignes[0]["motCle"] if lignes else None


@lru_cache(maxsize=16)
def secteur(concept: str) -> Optional[dict]:
    """Secteur désigné par un concept (« Secteur:Peche ») : organismes, page officielle, question aux
    documents et commodité utile (en minuscules, comme les critères de recherche). None si inconnu."""
    lignes = sparql("""
        SELECT ?libelle ?question ?source ?sigle ?organisme ?commodite WHERE {
            ?s a dal:Secteur ; dal:conceptP1 ?concept ; skos:prefLabel ?libelle ;
               dal:questionDocuments ?question ; dal:source ?source ; dal:relevDe ?o .
            ?o skos:notation ?sigle ; skos:prefLabel ?organisme .
            OPTIONAL { ?s dal:commoditeUtile ?c . ?c skos:prefLabel ?commodite . FILTER(lang(?commodite) = "fr") }
            FILTER(lang(?libelle) = "fr" && lang(?organisme) = "fr")
        } ORDER BY ?sigle""", concept=concept)
    if not lignes:
        return None
    premiere = lignes[0]
    organismes = list(dict.fromkeys((l["sigle"], l["organisme"]) for l in lignes))
    return {"libelle": premiere["libelle"], "question": premiere["question"], "source": premiere["source"],
            "organismes": organismes,
            "commodite": premiere["commodite"].lower() if premiere.get("commodite") else None}


def concepts_de_la_forme(forme: str) -> list[str]:
    """Concepts dont une forme (toutes langues) est exactement ce mot : « 9at3a » → ['Lot']."""
    lignes = sparql("""SELECT DISTINCT ?concept WHERE { ?r dal:conceptP1 ?concept .
                         { ?r skos:altLabel ?f } UNION { ?r skos:prefLabel ?f }
                         FILTER(lcase(str(?f)) = lcase(?forme)) }""", forme=forme.strip())
    return sorted(l["concept"] for l in lignes)


def zones_proches(commodite: str, km_max: float, gouvernorat: Optional[str] = None) -> list[dict]:
    """Zones à moins de km_max d'une commodité (classe de l'ontologie : Port, Aeroport, Gare...)."""
    filtre_gouv = 'FILTER(lcase(str(?gouvernorat)) = lcase(?nomGouv))' if gouvernorat else ""
    requete = f"""
        SELECT ?code ?zone ?gouvernorat ?distance WHERE {{
            ?z a dal:Zone ; dal:codeZone ?code ; skos:prefLabel ?zone ; dal:aProximite ?p ;
               dal:dansGouvernorat ?g .
            ?g skos:prefLabel ?gouvernorat .
            ?p dal:versCommodite dal:{re.sub(r'[^A-Za-z]', '', commodite)} ; dal:distanceKm ?distance .
            FILTER(lang(?zone) = "fr" && lang(?gouvernorat) = "fr" && ?distance <= ?km)
            {filtre_gouv}
        }} ORDER BY ?distance ?code"""
    liaisons: dict[str, Any] = {"km": km_max}
    if gouvernorat:
        liaisons["nomGouv"] = gouvernorat
    return sparql(requete, **liaisons)
