"""Ontologie OWL/RDF de Dalila (ontologie/) : contenu, requêtes SPARQL, garde-fous."""
import pytest
from rdflib import OWL, RDF, Graph

from ontologie import generer, requetes as R


@pytest.fixture(scope="module")
def concepts_seuls():
    g = Graph()
    par_concept = generer.concepts(g)
    return g, par_concept


def test_chaque_concept_du_lexique_est_dans_l_ontologie(concepts_seuls):
    """Les concepts du domaine repérés par normaliser() ont tous leur ressource (sauf les mots outils et les lieux)."""
    _, par_concept = concepts_seuls
    lexique = {l["concept"] for l in generer._csv("lexique.csv")}
    outils = {"Vouloir", "Chercher", "Combien", "Ou"}
    manquants = {c for c in lexique - outils if not c.startswith("Lieu")} - set(par_concept)
    assert not manquants, manquants


def test_formes_dans_les_huit_langues(concepts_seuls):
    g, _ = concepts_seuls
    langues = {o.language for _, _, o in g.triples((generer.DAL.Lot, None, None)) if getattr(o, "language", None)}
    assert {"fr", "en", "ar", "de", "tr", "ar-TN", "ar-Latn-TN"} <= langues


def test_classes_owl(concepts_seuls):
    g, _ = concepts_seuls
    assert (generer.DAL.Port, RDF.type, OWL.Class) in g
    assert (generer.DAL.Port, generer.RDFS.subClassOf, generer.DAL.Commodite) in g


def test_requetes_sparql():
    assert R.service_du_concept("Financement") == "hypothèque"
    assert R.service_du_concept("Lot") is None
    peche = R.secteur("Secteur:Peche")
    assert peche["organismes"] == [("APIA", "Agence de Promotion des Investissements Agricoles")]
    assert peche["commodite"] == "port" and peche["source"].startswith("https://www.apia.com.tn/")
    assert R.concepts_de_la_forme("9at3a") == ["Lot"] and R.concepts_de_la_forme("Hafen") == ["Commodite:Port"]
    assert R.sparql("ASK { dal:Peche dal:relevDe dal:APIA }") == [{"ask": True}]


@pytest.mark.parametrize("requete", ["DELETE WHERE { ?s ?p ?o }", "INSERT DATA { dal:a dal:b dal:c }",
                                     "SELECT * WHERE { SERVICE <http://exemple.tn/> { ?s ?p ?o } }",
                                     "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }"])
def test_seulement_la_lecture(requete):
    with pytest.raises(ValueError):
        R.sparql(requete)


def test_zones_de_la_base_si_presentes():
    """Avec le fichier généré depuis la base : chaque zone a son gouvernorat ; les distances se filtrent."""
    if not R.sparql("ASK { ?z a dal:Zone }")[0]["ask"]:
        pytest.skip("ontologie générée sans la base")
    assert R.sparql("ASK { ?z a dal:Zone . FILTER NOT EXISTS { ?z dal:dansGouvernorat ?g } }") == [{"ask": False}]
    proches = R.zones_proches("Port", 5)
    assert proches and all(float(z["distance"]) <= 5 for z in proches)


def test_api_de_l_ontologie():
    from fastapi.testclient import TestClient

    from agent import api
    client = TestClient(api.app)
    r = client.post("/ontologie/sparql", json={"requete": "SELECT ?o WHERE { dal:Peche dal:relevDe ?o }"})
    assert r.status_code == 200 and r.json()["resultats"] == [{"o": str(generer.DAL.APIA)}]
    assert client.post("/ontologie/sparql", json={"requete": "DELETE WHERE { ?s ?p ?o }"}).status_code == 400
    assert client.post("/ontologie/sparql", json={"requete": "SELECT ?x WHERE {"}).status_code == 400
    if generer.FICHIER.exists():
        assert client.get("/ontologie").headers["content-type"].startswith("text/turtle")
