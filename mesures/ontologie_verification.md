# Vérification de l'ontologie

0 erreur(s), 3 avertissement(s).

## Version et date de génération

- OK — version 1.1.0
- OK — générée le 2026-11-29T03:08:50+00:00

## Classes et propriétés

- OK — 33 classes, 29 propriétés déclarées
- OK — 141 individus nommés

## Doublons de concepts

- OK — aucun doublon

## Correspondance PostgreSQL ↔ URI RDF

- OK — zones visibles (dalila.zones.code_zone) : 50 en base, 50 dans l'ontologie
- OK — gouvernorats (dalila.gouvernorats.id) : 24 en base, 24 dans l'ontologie
- OK — cahiers des charges lus (dalila.documents.id) : 36 en base, 36 dans l'ontologie
- OK — fiches FAQ citées (dalila.connaissances.id) : 14 en base, 14 dans l'ontologie

## Relations zones, secteurs, activités, organismes

- OK — 50 zones, toutes dans un gouvernorat
- OK — zone → cahier des charges : 36 zones sur 50 (14 sans cahier des charges lu)
- **AVERTISSEMENT** 1 zone(s) sans aucune distance aux commodités : dal:Zone_9302051 (BIR EL KASSAA 2)
- OK — secteur → organisme : 3 secteurs reliés, chacun avec sa source
- OK — service → organisme / fiche FAQ : 8 services
- **AVERTISSEMENT** zone → secteur : aucune relation. Les données de l'AFI ne disent pas quels secteurs une zone accueille ; le lien passe par la commodité utile (Pêche → Port → zones proches d'un port).
- **AVERTISSEMENT** zone → activités autorisées : aucune classe Activite. Les « activites_autorisees » extraites des cahiers des charges (dalila.regles_zone) sont des titres d'articles, pas des listes d'activités : à relire avant de les mettre dans l'ontologie.
