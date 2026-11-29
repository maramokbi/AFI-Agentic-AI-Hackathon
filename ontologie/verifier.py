"""Contrôle de l'ontologie (ontologie/dalila.ttl) et de sa correspondance avec PostgreSQL.

    python -m ontologie.verifier              # contrôle complet → mesures/ontologie_verification.md
    python -m ontologie.verifier --sans-base  # seulement la structure (pas de PostgreSQL)

Contrôles :
  1. version et date de génération présentes ; ontologie plus ancienne que la dernière
     modification des données (zones, documents, FAQ) → à régénérer ;
  2. classes et propriétés : tout ce qui est utilisé est déclaré, domaines et portées respectés,
     propriété d'objet → ressource, propriété de donnée → littéral ;
  3. doublons : URI qui ne diffèrent que par la casse, concept de normaliser() rattaché à deux
     ressources, même libellé français pour deux individus d'une même classe, même forme du
     visiteur rattachée à deux concepts, même clé PostgreSQL pour deux ressources ;
  4. correspondance PostgreSQL ↔ URI : chaque zone visible, gouvernorat, cahier des charges lu et
     fiche citée existe des deux côtés, avec la même clé et le même libellé ;
  5. relations : zone → gouvernorat, zone → cahier des charges, secteur → organisme,
     service → fiche FAQ ; ce que les données ne permettent pas de relier est signalé, pas inventé.

Code de sortie 1 si une erreur est trouvée (les avertissements ne bloquent pas).
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from rdflib import DCTERMS, OWL, RDF, RDFS, SKOS, BNode, Graph, Literal, URIRef

from ontologie.generer import DAL, FICHIER, ONTOLOGIE, RACINE

# Classes et propriétés des vocabulaires standard, utilisables sans déclaration dans dal:
STANDARD = {str(OWL), str(RDF), str(RDFS), str(SKOS), str(DCTERMS)}
TYPES_STANDARD = {OWL.Class, OWL.Ontology, OWL.ObjectProperty, OWL.DatatypeProperty}


def _court(r) -> str:
    return str(r).replace(str(DAL), "dal:")


class Rapport:
    def __init__(self) -> None:
        self.sections: list[tuple[str, list[tuple[str, str]]]] = []

    def section(self, titre: str) -> list[tuple[str, str]]:
        lignes: list[tuple[str, str]] = []
        self.sections.append((titre, lignes))
        return lignes

    @property
    def erreurs(self) -> int:
        return sum(1 for _, ls in self.sections for niveau, _ in ls if niveau == "ERREUR")

    @property
    def avertissements(self) -> int:
        return sum(1 for _, ls in self.sections for niveau, _ in ls if niveau == "AVERTISSEMENT")

    def markdown(self) -> str:
        sortie = ["# Vérification de l'ontologie", "",
                  f"{self.erreurs} erreur(s), {self.avertissements} avertissement(s).", ""]
        for titre, lignes in self.sections:
            sortie += [f"## {titre}", ""]
            sortie += [f"- **{n}** {t}" if n != "OK" else f"- OK — {t}" for n, t in lignes] or ["- (rien)"]
            sortie.append("")
        return "\n".join(sortie)


def classes_declarees(g: Graph) -> set:
    return set(g.subjects(RDF.type, OWL.Class))


def proprietes_declarees(g: Graph) -> dict:
    return {p: genre for genre in (OWL.ObjectProperty, OWL.DatatypeProperty) for p in g.subjects(RDF.type, genre)}


def _types(g: Graph, r) -> set:
    """Types de r, avec leurs classes mères (rdfs:subClassOf transitif)."""
    types = set(g.objects(r, RDF.type))
    a_voir = list(types)
    while a_voir:
        for mere in g.objects(a_voir.pop(), RDFS.subClassOf):
            if mere not in types:
                types.add(mere)
                a_voir.append(mere)
    return types


def _est_classe_ou_sous_classe(g: Graph, r, classe) -> bool:
    """r est la classe elle-même ou une de ses sous-classes (dal:commoditeUtile dal:Port : Port ⊂ Commodite)."""
    vues, a_voir = set(), [r]
    while a_voir:
        c = a_voir.pop()
        if c == classe:
            return True
        vues.add(c)
        a_voir += [m for m in g.objects(c, RDFS.subClassOf) if m not in vues]
    return False


def verifier_version(g: Graph, rapport: Rapport, derniere_maj_base: datetime | None = None) -> None:
    s = rapport.section("Version et date de génération")
    version = g.value(ONTOLOGIE, OWL.versionInfo)
    date = g.value(ONTOLOGIE, DCTERMS.modified)
    s.append(("OK", f"version {version}") if version else ("ERREUR", "owl:versionInfo absent"))
    if g.value(ONTOLOGIE, OWL.versionIRI) is None:
        s.append(("AVERTISSEMENT", "owl:versionIRI absent"))
    if date is None:
        s.append(("ERREUR", "dcterms:modified (date de génération) absent"))
        return
    genere = date.toPython()
    s.append(("OK", f"générée le {genere.isoformat()}"))
    if derniere_maj_base and genere < derniere_maj_base:
        s.append(("AVERTISSEMENT", f"les données ont changé après la génération ({derniere_maj_base.isoformat()}) : "
                                   "relancer python -m donnees.pipeline ontologie"))


def verifier_structure(g: Graph, rapport: Rapport) -> None:
    s = rapport.section("Classes et propriétés")
    classes = classes_declarees(g)
    props = proprietes_declarees(g)
    s.append(("OK", f"{len(classes)} classes, {len(props)} propriétés déclarées"))
    for c in classes:
        for mere in g.objects(c, RDFS.subClassOf):
            if mere not in classes:
                s.append(("ERREUR", f"{_court(c)} sous-classe de {_court(mere)}, classe non déclarée"))
        if g.value(c, SKOS.prefLabel) is None:
            s.append(("AVERTISSEMENT", f"classe {_court(c)} sans libellé"))
    for p, genre in props.items():
        for borne in (*g.objects(p, RDFS.domain), *g.objects(p, RDFS.range)):
            if borne not in classes:
                s.append(("ERREUR", f"{_court(p)} : domaine ou portée {_court(borne)} non déclaré"))

    utilisees, non_declarees = defaultdict(int), set()
    for sujet, pred, obj in g:
        if pred == RDF.type:
            if obj not in classes and obj not in TYPES_STANDARD:
                non_declarees.add(("type", obj))
            continue
        if str(pred).startswith(str(DAL)):
            utilisees[pred] += 1
            genre = props.get(pred)
            if genre is None:
                non_declarees.add(("propriété", pred))
                continue
            if genre == OWL.ObjectProperty and isinstance(obj, Literal):
                s.append(("ERREUR", f"{_court(pred)} est une propriété d'objet mais vaut un littéral sur {_court(sujet)}"))
            if genre == OWL.DatatypeProperty and not isinstance(obj, Literal):
                s.append(("ERREUR", f"{_court(pred)} est une propriété de donnée mais vaut {_court(obj)} sur {_court(sujet)}"))
            domaine = g.value(pred, RDFS.domain)
            if domaine is not None and domaine not in _types(g, sujet) and not (
                    sujet in classes and _est_classe_ou_sous_classe(g, sujet, domaine)):
                s.append(("ERREUR", f"{_court(sujet)} utilise {_court(pred)} hors de son domaine {_court(domaine)}"))
            portee = g.value(pred, RDFS.range)
            if portee is not None and not isinstance(obj, Literal) and portee not in _types(g, obj) and not (
                    obj in classes and _est_classe_ou_sous_classe(g, obj, portee)):
                s.append(("ERREUR", f"{_court(sujet)} {_court(pred)} {_court(obj)} : portée attendue {_court(portee)}"))
        elif not any(str(pred).startswith(ns) for ns in STANDARD):
            non_declarees.add(("vocabulaire inconnu", pred))
    for genre, r in sorted(non_declarees, key=str):
        s.append(("ERREUR", f"{genre} utilisé sans déclaration : {_court(r)}"))
    for p in props:
        if not utilisees.get(p):
            s.append(("AVERTISSEMENT", f"propriété déclarée jamais utilisée : {_court(p)}"))
    individus = {x for x in g.subjects(RDF.type, None) if isinstance(x, URIRef) and x not in classes
                 and x not in props and x != ONTOLOGIE}
    sans_libelle = [x for x in individus if g.value(x, SKOS.prefLabel) is None]
    s.append(("OK", f"{len(individus)} individus nommés") if not sans_libelle else
             ("AVERTISSEMENT", f"{len(sans_libelle)} individus sans skos:prefLabel : "
                               + ", ".join(sorted(_court(x) for x in sans_libelle)[:10])))


def verifier_doublons(g: Graph, rapport: Rapport) -> None:
    s = rapport.section("Doublons de concepts")
    n_avant = len(s)
    par_casse = defaultdict(set)
    for r in set(g.subjects()) | set(o for o in g.objects() if isinstance(o, URIRef)):
        if isinstance(r, URIRef) and str(r).startswith(str(DAL)):
            par_casse[str(r).lower()].add(r)
    for groupe in par_casse.values():
        if len(groupe) > 1:
            s.append(("ERREUR", "URI qui ne diffèrent que par la casse : " + ", ".join(sorted(map(_court, groupe)))))

    par_concept = defaultdict(set)
    for r, c in g.subject_objects(DAL.conceptP1):
        par_concept[str(c)].add(r)
    for concept, rs in par_concept.items():
        if len(rs) > 1:
            s.append(("ERREUR", f"concept « {concept} » rattaché à {len(rs)} ressources : "
                                + ", ".join(sorted(map(_court, rs)))))

    par_libelle = defaultdict(set)
    for r, lib in g.subject_objects(SKOS.prefLabel):
        if isinstance(lib, Literal) and lib.language == "fr":
            for t in g.objects(r, RDF.type):
                par_libelle[(t, str(lib).strip().lower())].add(r)
    for (t, lib), rs in par_libelle.items():
        if len(rs) > 1:
            s.append(("AVERTISSEMENT", f"même libellé « {lib} » pour {len(rs)} {_court(t)} : "
                                       + ", ".join(sorted(map(_court, rs)))))

    par_forme = defaultdict(set)
    for r, forme in g.subject_objects(SKOS.altLabel):
        par_forme[(str(forme).strip().lower(), forme.language)].add(r)
    ambigues = {k: rs for k, rs in par_forme.items() if len(rs) > 1}
    for (forme, langue), rs in sorted(ambigues.items()):
        s.append(("AVERTISSEMENT", f"forme « {forme} »@{langue} rattachée à plusieurs concepts : "
                                   + ", ".join(sorted(map(_court, rs)))))

    for cle in (DAL.codeZone, DAL.idGouvernorat, DAL.idDocument, DAL.idConnaissance):
        par_valeur = defaultdict(set)
        for r, v in g.subject_objects(cle):
            par_valeur[v.toPython()].add(r)
        for v, rs in par_valeur.items():
            if len(rs) > 1:
                s.append(("ERREUR", f"{_court(cle)} {v} porté par {len(rs)} ressources"))
    if len(s) == n_avant:
        s.append(("OK", "aucun doublon"))


def _cles(g: Graph, classe, cle) -> dict:
    return {g.value(r, cle).toPython(): r for r in g.subjects(RDF.type, classe) if g.value(r, cle) is not None}


def verifier_base(g: Graph, rapport: Rapport) -> None:
    """Correspondance clés PostgreSQL ↔ URI, dans les deux sens."""
    from donnees.reglages import connexion_lecture

    s = rapport.section("Correspondance PostgreSQL ↔ URI RDF")
    cur = connexion_lecture().cursor()
    controles = [
        ("zones visibles (dalila.zones.code_zone)", DAL.Zone, DAL.codeZone, "Zone_{}",
         "SELECT code_zone, nom_fr FROM dalila.zones WHERE visible_carte"),
        ("gouvernorats (dalila.gouvernorats.id)", DAL.Gouvernorat, DAL.idGouvernorat, "Gouvernorat_{}",
         "SELECT id, nom_fr FROM dalila.gouvernorats"),
        ("cahiers des charges lus (dalila.documents.id)", DAL.CahierDesCharges, DAL.idDocument, "Document_{}",
         """SELECT d.id, coalesce(d.nom_original, d.fichier) FROM dalila.documents d JOIN dalila.zones z USING (code_zone)
            WHERE z.visible_carte AND d.actif AND d.type = 'cahier_charges' AND d.statut NOT IN ('fichier_absent', 'nouveau')"""),
        ("fiches FAQ citées (dalila.connaissances.id)", DAL.FicheFAQ, DAL.idConnaissance, "Fiche_{}",
         "SELECT id, question FROM dalila.connaissances WHERE actif AND id = ANY(%s)"),
    ]
    fiches_citees = sorted({int(f.toPython()) for p in (DAL.fiche, DAL.ficheLiee) for f in g.objects(None, p)})
    for nom, classe, cle, modele, requete in controles:
        cur.execute(requete, (fiches_citees,) if "%s" in requete else None)
        base = {int(k): (lib or "").strip() for k, lib in cur.fetchall()}
        rdf = _cles(g, classe, cle)
        manquants = sorted(set(base) - set(rdf))
        en_trop = sorted(set(rdf) - set(base))
        mauvaise_uri = [k for k, r in rdf.items() if r != DAL[modele.format(k)]]
        libelle_different = [k for k, r in rdf.items() if k in base and base[k].lower() not in
                             {str(l).strip().lower() for l in g.objects(r, SKOS.prefLabel)}]
        niveau_ok = not (manquants or en_trop or mauvaise_uri or libelle_different)
        s.append(("OK" if niveau_ok else "ERREUR",
                  f"{nom} : {len(base)} en base, {len(rdf)} dans l'ontologie"
                  + (f" ; absentes de l'ontologie : {manquants[:10]}" if manquants else "")
                  + (f" ; absentes de la base : {en_trop[:10]}" if en_trop else "")
                  + (f" ; URI ≠ clé : {mauvaise_uri[:10]}" if mauvaise_uri else "")
                  + (f" ; libellé différent : {libelle_different[:10]}" if libelle_different else "")))
    absentes = [f for f in fiches_citees if f not in _cles(g, DAL.FicheFAQ, DAL.idConnaissance)]
    if absentes:
        s.append(("ERREUR", f"fiches citées par un service mais absentes ou inactives en base : {absentes}"))


def verifier_relations(g: Graph, rapport: Rapport, avec_base: bool) -> None:
    s = rapport.section("Relations zones, secteurs, activités, organismes")
    zones = set(g.subjects(RDF.type, DAL.Zone))
    secteurs = set(g.subjects(RDF.type, DAL.Secteur))
    services = set(g.subjects(RDF.type, DAL.ServiceAFI))
    if avec_base:
        sans_gouv = [z for z in zones if g.value(z, DAL.dansGouvernorat) is None]
        s.append(("OK", f"{len(zones)} zones, toutes dans un gouvernorat") if not sans_gouv else
                 ("ERREUR", f"{len(sans_gouv)} zones sans gouvernorat : {sorted(map(_court, sans_gouv))[:10]}"))
        avec_cc = {z for z in zones if g.value(z, DAL.aCahierDesCharges) is not None}
        s.append(("OK" if avec_cc else "AVERTISSEMENT",
                  f"zone → cahier des charges : {len(avec_cc)} zones sur {len(zones)} "
                  f"({len(zones) - len(avec_cc)} sans cahier des charges lu)"))
        sans_prox = [z for z in zones if g.value(z, DAL.aProximite) is None]
        if sans_prox:
            s.append(("AVERTISSEMENT", f"{len(sans_prox)} zone(s) sans aucune distance aux commodités : "
                                       + ", ".join(f"{_court(z)} ({g.value(z, SKOS.prefLabel)})" for z in sans_prox[:10])))
    for sect in secteurs:
        organismes = list(g.objects(sect, DAL.relevDe))
        if not organismes:
            s.append(("ERREUR", f"secteur {_court(sect)} sans organisme (dal:relevDe)"))
        for o in organismes:
            if DAL.Organisme not in _types(g, o):
                s.append(("ERREUR", f"secteur {_court(sect)} relève de {_court(o)}, qui n'est pas un Organisme"))
        if g.value(sect, DAL.source) is None:
            s.append(("ERREUR", f"secteur {_court(sect)} sans page officielle (dal:source)"))
    s.append(("OK", f"secteur → organisme : {len(secteurs)} secteurs reliés, chacun avec sa source"))
    for serv in services:
        if g.value(serv, DAL.fourniPar) is None:
            s.append(("ERREUR", f"service {_court(serv)} sans organisme (dal:fourniPar)"))
        if avec_base and g.value(serv, DAL.aFicheFAQ) is None:
            s.append(("ERREUR", f"service {_court(serv)} relié à aucune fiche FAQ existante"))
    s.append(("OK", f"service → organisme / fiche FAQ : {len(services)} services"))
    # Ce que les données ne permettent pas encore de relier : signalé, jamais inventé.
    s.append(("AVERTISSEMENT", "zone → secteur : aucune relation. Les données de l'AFI ne disent pas quels secteurs "
                               "une zone accueille ; le lien passe par la commodité utile (Pêche → Port → zones "
                               "proches d'un port)."))
    s.append(("AVERTISSEMENT", "zone → activités autorisées : aucune classe Activite. Les « activites_autorisees » "
                               "extraites des cahiers des charges (dalila.regles_zone) sont des titres d'articles, "
                               "pas des listes d'activités : à relire avant de les mettre dans l'ontologie."))


def derniere_maj_base() -> datetime | None:
    from donnees.reglages import connexion_lecture

    return connexion_lecture().execute(
        """SELECT greatest((SELECT max(maj) FROM dalila.zones), (SELECT max(maj) FROM dalila.documents),
                           (SELECT max(maj) FROM dalila.connaissances))""").fetchone()[0]


def verifier(g: Graph | None = None, avec_base: bool = True) -> Rapport:
    if g is None:
        g = Graph().parse(FICHIER, format="turtle")
    rapport = Rapport()
    verifier_version(g, rapport, derniere_maj_base() if avec_base else None)
    verifier_structure(g, rapport)
    verifier_doublons(g, rapport)
    if avec_base:
        verifier_base(g, rapport)
    verifier_relations(g, rapport, avec_base)
    return rapport


if __name__ == "__main__":
    avec_base = "--sans-base" not in sys.argv
    r = verifier(avec_base=avec_base)
    sortie = RACINE / "mesures" / "ontologie_verification.md"
    sortie.write_text(r.markdown(), encoding="utf8")
    print(f"{r.erreurs} erreur(s), {r.avertissements} avertissement(s) → {sortie.relative_to(RACINE)}")
    sys.exit(1 if r.erreurs else 0)
