"""Génère l'ontologie de Dalila (OWL/RDF, Turtle) : ontologie/dalila.ttl.

    python -m ontologie.generer            # depuis la base (zones, gouvernorats, commodités)
    python -m ontologie.generer --sans-base   # concepts seulement (tests, PC sans base)

Contenu :
- les classes du domaine (Zone, Gouvernorat, Commodite et ses sous-classes, Secteur, ServiceAFI,
  Demarche, Organisme...) ;
- chaque concept repéré par normaliser() (« Commodite:Port », « Secteur:Peche »...), relié à sa classe
  ou à son individu par dal:conceptP1 ;
- les formes du visiteur dans les 8 langues (langue/lexique.csv) en skos:altLabel, avec la langue
  et l'écriture (« 9at3a »@ar-Latn-TN, « قطعة »@ar-TN, « Grundstück »@de) ;
- les libellés officiels traduits (langue/choix.csv, langue/termes.csv) en skos:prefLabel ;
- les 8 services de l'AFI et leurs fiches de la FAQ (connaissances 12 à 25) ;
- les secteurs, l'organisme qui en est chargé et la page officielle qui le dit ;
- les zones visibles sur la carte : gouvernorat, prix, surface, distance à chaque commodité ;
- les cahiers des charges de ces zones (fichier, adresse officielle, statut OCR) et les fiches de la FAQ.

Correspondance avec PostgreSQL : chaque ressource tirée de la base a une URI construite sur sa clé
primaire et porte cette clé en propriété (dal:Zone_931009 → dal:codeZone 931009 = dalila.zones.code_zone ;
dal:Gouvernorat_9 → dal:idGouvernorat 9 ; dal:Document_63 → dal:idDocument 63 ;
dal:Fiche_14 → dal:idConnaissance 14). ontologie/verifier.py contrôle cette correspondance.

Version : VERSION ci-dessous (à augmenter quand les classes ou les propriétés changent) ;
date de génération : dcterms:modified de l'ontologie.

Les faits viennent des données ou d'une page officielle citée (dal:source) : rien n'est ajouté à la main
sans sa source.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from datetime import datetime, timezone

from rdflib import DCTERMS, OWL, RDF, RDFS, SKOS, XSD, BNode, Graph, Literal, Namespace, URIRef

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
FICHIER = ICI / "dalila.ttl"
DAL = Namespace("https://dalila.afi.tn/ontologie#")
ONTOLOGIE = URIRef(str(DAL).rstrip("#"))
VERSION = "1.1.0"   # 1.0.0 : concepts, zones, commodités ; 1.1.0 : clés PostgreSQL, documents, fiches FAQ

# Langue + écriture des formes du lexique (BCP 47)
ETIQUETTES = {("arabizi", "tn"): "ar-Latn-TN", ("arabizi", "dz"): "ar-Latn-DZ", ("arabizi", "ly"): "ar-Latn-LY",
              ("arabe", "tn"): "ar-TN", ("arabe", "dz"): "ar-DZ", ("arabe", "ly"): "ar-LY", ("arabe", "ar"): "ar",
              ("latin", "fr"): "fr", ("latin", "en"): "en", ("latin", "de"): "de", ("latin", "tr"): "tr"}

# Classes : nom → (classe mère, libellé français)
CLASSES = {
    "Concept": (None, "Concept du domaine"),
    "Zone": ("Concept", "Zone industrielle"), "Gouvernorat": ("Concept", "Gouvernorat"),
    "Lot": ("Concept", "Lot industriel"), "Lieu": ("Concept", "Lieu"),
    "Commodite": ("Concept", "Commodité ou service proche"),
    "Secteur": ("Concept", "Secteur d'activité"), "ServiceAFI": ("Concept", "Service de l'AFI"),
    "Demarche": ("Concept", "Démarche"), "Organisme": ("Concept", "Organisme"),
    "Incitation": ("Concept", "Incitation"), "Financement": ("Concept", "Financement"),
    "Prix": ("Concept", "Prix"), "Surface": ("Concept", "Surface"), "Projet": ("Concept", "Projet"),
    "Proximite": (None, "Distance d'une zone à une commodité"),
    "Document": ("Concept", "Document officiel"), "CahierDesCharges": ("Document", "Cahier des charges"),
    "FicheFAQ": ("Concept", "Fiche de la base de connaissances"),
}
# Commodités : nom de classe → (concept P1 ou None, type dans dalila.v_commodites, libellé de termes.csv)
COMMODITES = {
    "Port": ("Commodite:Port", "port", "Port"), "Aeroport": ("Commodite:Aeroport", "aeroport", "Aéroport"),
    "Gare": ("Commodite:Gare", "gare", "Gare"), "Electricite": ("Commodite:Electricite", "electricite", "Électricité"),
    "Eau": ("Commodite:Eau", "eau", "Eau potable"), "Gaz": ("Commodite:Gaz", "gaz", "Gaz naturel"),
    "Autoroute": (None, "autoroute", "Autoroute"), "RouteNationale": (None, "route", "Route nationale"),
    "Assainissement": (None, "assainissement", "Assainissement"), "Telephone": (None, "telephone", "Téléphone"),
}
# Services : individu → (libellé de choix.csv, mot-clé de service_afi, fiches de la FAQ, concepts P1)
SERVICES = {
    "AchatLot": ("Acheter un lot", "documents pour acheter un lot", [13, 14, 15, 16, 17, 12], ["Demarche:Acquisition"]),
    "Encheres": ("Vente aux enchères", "vente aux enchères", [24, 25], ["Demarche:Encheres"]),
    "SituationFonciere": ("Attestation de situation foncière", "situation foncière", [18], []),
    "Hypotheque": ("Attestation d'insertion d'hypothèque", "hypothèque", [19],
                   ["ServiceAFI:InsertionHypotheque", "Financement"]),
    "Mainlevee": ("Attestation de mainlevée", "mainlevée", [23], ["ServiceAFI:Mainlevee"]),
    "ActePrecision": ("Acte de précision", "acte de précision", [20], []),
    "AutorisationVente": ("Autorisation de vente", "autorisation de vente", [21], []),
    "CopieConforme": ("Copie conforme", "copie conforme", [22], ["ServiceAFI:CopieConforme"]),
}
ORGANISMES = {
    "AFI": "Agence Foncière Industrielle", "APII": "Agence de Promotion de l'Industrie et de l'Innovation",
    "APIA": "Agence de Promotion des Investissements Agricoles", "FIPA": "Foreign Investment Promotion Agency",
    "TIA": "Tunisia Investment Authority", "INS": "Institut National de la Statistique",
}
# Secteurs : individu → (concept P1, libellé, organismes, page officielle, question aux documents, commodité utile)
SECTEURS = {
    "Peche": ("Secteur:Peche", "Pêche et aquaculture", ["APIA"],
              "https://www.apia.com.tn/activites-couvertes-par-le-code.html",
              "Quelles activités de pêche, d'aquaculture et de conserves des produits de la pêche "
              "couvre le code de l'APIA ?", "Port"),
    "Agroalimentaire": ("Secteur:Agroalimentaire", "Industries agroalimentaires", ["APII", "APIA"],
                        "https://www.apia.com.tn/activites-couvertes-par-le-code.html",
                        "Quels sont les chiffres clés et les opportunités du secteur agroalimentaire en Tunisie ?",
                        None),
    "Textile": ("Secteur:Textile", "Textile et habillement", ["APII"], "https://www.tunisieindustrie.nat.tn/fr/",
                "Quels sont les chiffres clés et les opportunités du secteur textile et habillement en Tunisie ?",
                None),
}
DEMARCHES = {"Documents": "Demarche:Documents", "Procedure": "Demarche:Procedure",
             "Acquisition": "Demarche:Acquisition", "EncheresDemarche": "Demarche:Encheres"}
LIBELLES_DEMARCHES = {"Documents": "Documents à fournir", "Procedure": "Procédure",
                      "Acquisition": "Acquisition d'un lot", "EncheresDemarche": "Participation aux enchères"}


def _csv(nom: str) -> list[dict]:
    chemin = RACINE / "langue" / nom
    if not chemin.exists():
        return []
    with open(chemin, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _traductions(nom: str, cle: str) -> dict[str, str]:
    """{langue: libellé} d'une ligne de choix.csv ou termes.csv."""
    ligne = next((l for l in _csv(nom) if l.get("fr") == cle), None)
    return {l: ligne[l] for l in ("fr", "en", "ar", "de", "tr") if ligne and ligne.get(l)} if ligne else {"fr": cle}


def _ident(texte: str) -> str:
    return "".join(c for c in texte.title() if c.isalnum())


def concepts(g: Graph) -> dict[str, URIRef]:
    """Classes, individus et formes du lexique. Renvoie {concept P1: ressource}."""
    g.bind("dal", DAL)
    g.bind("skos", SKOS)
    g.bind("dcterms", DCTERMS)
    onto = ONTOLOGIE
    g.add((onto, RDF.type, OWL.Ontology))
    g.add((onto, RDFS.label, Literal("Ontologie de Dalila, l'assistante de l'AFI", lang="fr")))
    g.add((onto, RDFS.comment, Literal("Générée par ontologie/generer.py depuis le lexique et la base.", lang="fr")))
    g.add((onto, OWL.versionInfo, Literal(VERSION)))
    g.add((onto, OWL.versionIRI, URIRef(f"{onto}/{VERSION}")))
    g.add((onto, DCTERMS.modified, Literal(datetime.now(timezone.utc).replace(microsecond=0), datatype=XSD.dateTime)))

    for nom, (mere, libelle) in CLASSES.items():
        g.add((DAL[nom], RDF.type, OWL.Class))
        g.add((DAL[nom], SKOS.prefLabel, Literal(libelle, lang="fr")))
        if mere:
            g.add((DAL[nom], RDFS.subClassOf, DAL[mere]))
    par_concept: dict[str, URIRef] = {c: DAL[c] for c in ("Lot", "Lieu", "Incitation", "Financement", "Prix",
                                                          "Surface", "Projet")}

    for nom, (concept, _, libelle) in COMMODITES.items():
        g.add((DAL[nom], RDF.type, OWL.Class))
        g.add((DAL[nom], RDFS.subClassOf, DAL.Commodite))
        for langue, texte in _traductions("termes.csv", libelle).items():
            g.add((DAL[nom], SKOS.prefLabel, Literal(texte, lang=langue)))
        if concept:
            par_concept[concept] = DAL[nom]

    for nom, concept in DEMARCHES.items():
        g.add((DAL[nom], RDF.type, OWL.Class))
        g.add((DAL[nom], RDFS.subClassOf, DAL.Demarche))
        g.add((DAL[nom], SKOS.prefLabel, Literal(LIBELLES_DEMARCHES[nom], lang="fr")))
        par_concept[concept] = DAL[nom]

    for nom, libelle in ORGANISMES.items():
        g.add((DAL[nom], RDF.type, DAL.Organisme))
        g.add((DAL[nom], SKOS.prefLabel, Literal(libelle, lang="fr")))
        g.add((DAL[nom], SKOS.notation, Literal(nom)))
        par_concept[f"Organisme:{nom}"] = DAL[nom]

    for nom, (libelle, mot_cle, fiches, concepts_p1) in SERVICES.items():
        g.add((DAL[nom], RDF.type, DAL.ServiceAFI))
        g.add((DAL[nom], DAL.fourniPar, DAL.AFI))
        g.add((DAL[nom], DAL.motCle, Literal(mot_cle, lang="fr")))
        for langue, texte in _traductions("choix.csv", libelle).items():
            g.add((DAL[nom], SKOS.prefLabel, Literal(texte, lang=langue)))
        for rang, fiche in enumerate(fiches):
            g.add((DAL[nom], DAL.fiche if rang == 0 else DAL.ficheLiee, Literal(fiche, datatype=XSD.integer)))
        for concept in concepts_p1:
            g.add((DAL[nom], DAL.designePar, Literal(concept)))
            if concept.startswith("ServiceAFI:"):     # les formes du lexique s'attachent au service
                par_concept[concept] = DAL[nom]

    for nom, (concept, libelle, organismes, source, question, commodite) in SECTEURS.items():
        g.add((DAL[nom], RDF.type, DAL.Secteur))
        g.add((DAL[nom], SKOS.prefLabel, Literal(libelle, lang="fr")))
        for organisme in organismes:
            g.add((DAL[nom], DAL.relevDe, DAL[organisme]))
        g.add((DAL[nom], DAL.source, Literal(source, datatype=XSD.anyURI)))
        g.add((DAL[nom], DAL.questionDocuments, Literal(question, lang="fr")))
        if commodite:
            g.add((DAL[nom], DAL.commoditeUtile, DAL[commodite]))
        par_concept[concept] = DAL[nom]

    for concept, ressource in par_concept.items():
        g.add((ressource, DAL.conceptP1, Literal(concept)))

    # Formes du visiteur, dans sa langue et son écriture
    for ligne in _csv("lexique.csv"):
        ressource = par_concept.get(ligne.get("concept", ""))
        etiquette = ETIQUETTES.get((ligne.get("ecriture"), ligne.get("dialecte")))
        if ressource is not None and etiquette and ligne.get("forme"):
            g.add((ressource, SKOS.altLabel, Literal(ligne["forme"].strip(), lang=etiquette)))

    # Propriétés
    for nom, domaine, portee, genre in [
        ("dansGouvernorat", "Zone", "Gouvernorat", OWL.ObjectProperty),
        ("aProximite", "Zone", "Proximite", OWL.ObjectProperty),
        ("versCommodite", "Proximite", "Commodite", OWL.ObjectProperty),
        ("relevDe", "Secteur", "Organisme", OWL.ObjectProperty),
        ("commoditeUtile", "Secteur", "Commodite", OWL.ObjectProperty),
        ("fourniPar", "ServiceAFI", "Organisme", OWL.ObjectProperty),
        ("codeZone", "Zone", None, OWL.DatatypeProperty), ("prixM2", "Zone", None, OWL.DatatypeProperty),
        ("superficieM2", "Zone", None, OWL.DatatypeProperty), ("devRegional", "Zone", None, OWL.DatatypeProperty),
        ("lotsDisponibles", "Zone", None, OWL.DatatypeProperty),
        ("distanceKm", "Proximite", None, OWL.DatatypeProperty), ("etat", "Proximite", None, OWL.DatatypeProperty), ("nomLieu", "Proximite", None, OWL.DatatypeProperty),
        ("fiche", "ServiceAFI", None, OWL.DatatypeProperty), ("ficheLiee", "ServiceAFI", None, OWL.DatatypeProperty),
        ("motCle", "ServiceAFI", None, OWL.DatatypeProperty), ("designePar", "ServiceAFI", None, OWL.DatatypeProperty),
        ("conceptP1", None, None, OWL.DatatypeProperty), ("questionDocuments", "Secteur", None, OWL.DatatypeProperty),
        ("source", None, None, OWL.DatatypeProperty),
        ("idGouvernorat", "Gouvernorat", None, OWL.DatatypeProperty),
        ("aCahierDesCharges", "Zone", "CahierDesCharges", OWL.ObjectProperty),
        ("idDocument", "Document", None, OWL.DatatypeProperty), ("fichier", "Document", None, OWL.DatatypeProperty),
        ("statutOCR", "Document", None, OWL.DatatypeProperty), ("nbPages", "Document", None, OWL.DatatypeProperty),
        ("aFicheFAQ", "ServiceAFI", "FicheFAQ", OWL.ObjectProperty),
        ("idConnaissance", "FicheFAQ", None, OWL.DatatypeProperty),
    ]:
        g.add((DAL[nom], RDF.type, genre))
        if domaine:
            g.add((DAL[nom], RDFS.domain, DAL[domaine]))
        if portee:
            g.add((DAL[nom], RDFS.range, DAL[portee]))
    return par_concept


def donnees_de_la_base(g: Graph) -> int:
    """Gouvernorats, zones visibles et distances aux commodités. Renvoie le nombre de zones."""
    from donnees.reglages import connexion_lecture

    cur = connexion_lecture().cursor()
    cur.execute("SELECT id, nom_fr, nom_ar FROM dalila.gouvernorats")
    gouvernorats = {}
    for ident, nom_fr, nom_ar in cur.fetchall():
        ressource = DAL[f"Gouvernorat_{ident}"]          # URI = clé primaire de dalila.gouvernorats
        gouvernorats[ident] = ressource
        g.add((ressource, RDF.type, DAL.Gouvernorat))
        g.add((ressource, DAL.idGouvernorat, Literal(int(ident), datatype=XSD.integer)))
        g.add((ressource, SKOS.prefLabel, Literal(nom_fr, lang="fr")))
        if nom_ar:
            g.add((ressource, SKOS.prefLabel, Literal(nom_ar, lang="ar")))
    cur.execute("""SELECT code_zone, nom_fr, nom_ar, gouv_id, prix_m2, superficie_totale_m2, dev_regional,
                          nb_lots_disponibles FROM dalila.v_zones WHERE visible_carte""")
    zones = cur.fetchall()
    for code, nom_fr, nom_ar, gouv, prix, surface, dev, dispo in zones:
        z = DAL[f"Zone_{code}"]
        g.add((z, RDF.type, DAL.Zone))
        g.add((z, DAL.codeZone, Literal(int(code), datatype=XSD.integer)))
        g.add((z, SKOS.prefLabel, Literal(nom_fr, lang="fr")))
        if nom_ar:
            g.add((z, SKOS.prefLabel, Literal(nom_ar, lang="ar")))
        if gouv in gouvernorats:
            g.add((z, DAL.dansGouvernorat, gouvernorats[gouv]))
        if prix is not None:
            g.add((z, DAL.prixM2, Literal(prix, datatype=XSD.decimal)))
        if surface is not None:
            g.add((z, DAL.superficieM2, Literal(surface, datatype=XSD.decimal)))
        g.add((z, DAL.devRegional, Literal(bool(dev))))
        g.add((z, DAL.lotsDisponibles, Literal(int(dispo or 0), datatype=XSD.integer)))
    par_type = {type_: nom for nom, (_, type_, _) in COMMODITES.items()}
    # distance (port, gare...) ou état / capacité (eau : « 40 m³/jour/ha », assainissement...)
    cur.execute("""SELECT c.code_zone, c.type, c.lieu, c.distance_km, c.valeur FROM dalila.v_commodites c
                   JOIN dalila.v_zones z USING (code_zone)
                   WHERE z.visible_carte AND (c.distance_km IS NOT NULL OR c.valeur IS NOT NULL)""")
    for code, type_, lieu, distance, valeur in cur.fetchall():
        if type_ not in par_type:
            continue
        p = BNode()
        g.add((DAL[f"Zone_{code}"], DAL.aProximite, p))
        g.add((p, RDF.type, DAL.Proximite))
        g.add((p, DAL.versCommodite, DAL[par_type[type_]]))
        if distance is not None:
            g.add((p, DAL.distanceKm, Literal(distance, datatype=XSD.decimal)))
        if valeur:
            g.add((p, DAL.etat, Literal(valeur, lang="fr")))
        if lieu:
            g.add((p, DAL.nomLieu, Literal(lieu)))

    # Cahiers des charges des zones visibles (seulement ceux dont le fichier existe)
    cur.execute("""SELECT d.id, d.code_zone, coalesce(d.nom_original, d.fichier), d.url_publique, d.statut, d.nb_pages
                   FROM dalila.documents d JOIN dalila.zones z USING (code_zone)
                   WHERE z.visible_carte AND d.actif AND d.type = 'cahier_charges'
                     AND d.statut NOT IN ('fichier_absent', 'nouveau')""")
    for ident, code, fichier, url, statut, pages in cur.fetchall():
        d = DAL[f"Document_{ident}"]
        g.add((d, RDF.type, DAL.CahierDesCharges))
        g.add((d, DAL.idDocument, Literal(int(ident), datatype=XSD.integer)))
        g.add((d, SKOS.prefLabel, Literal(fichier, lang="fr")))
        g.add((d, DAL.fichier, Literal(fichier)))
        g.add((d, DAL.statutOCR, Literal(statut)))
        if pages:
            g.add((d, DAL.nbPages, Literal(int(pages), datatype=XSD.integer)))
        if url and url.startswith(("http://", "https://")):
            g.add((d, DAL.source, Literal(url, datatype=XSD.anyURI)))
        g.add((DAL[f"Zone_{code}"], DAL.aCahierDesCharges, d))

    # Fiches de la FAQ citées par les services
    fiches = sorted({f for _, _, liste, _ in SERVICES.values() for f in liste})
    cur.execute("SELECT id, question FROM dalila.connaissances WHERE actif AND id = ANY(%s)", (fiches,))
    for ident, question in cur.fetchall():
        f = DAL[f"Fiche_{ident}"]
        g.add((f, RDF.type, DAL.FicheFAQ))
        g.add((f, DAL.idConnaissance, Literal(int(ident), datatype=XSD.integer)))
        g.add((f, SKOS.prefLabel, Literal(question.strip(), lang="fr")))
        for nom, (_, _, liste, _) in SERVICES.items():
            if ident in liste:
                g.add((DAL[nom], DAL.aFicheFAQ, f))
    return len(zones)


def generer(avec_base: bool = True, fichier: Path = FICHIER) -> Graph:
    g = Graph()
    concepts(g)
    if avec_base:
        donnees_de_la_base(g)
    g.serialize(fichier, format="turtle", encoding="utf-8")
    return g


if __name__ == "__main__":
    graphe = generer(avec_base="--sans-base" not in sys.argv)
    print(f"{FICHIER.relative_to(RACINE)} : {len(graphe)} triplets")
