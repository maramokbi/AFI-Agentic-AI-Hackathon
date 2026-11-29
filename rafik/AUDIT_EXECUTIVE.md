# Rafik — verdict de l’audit

**FOUNDATION READY.** Rafik répond à une partie du besoin de suivi de la passation. Il faut encore corriger la représentation des faits et valider le parcours avec l’AFI avant de l’utiliser pour piloter des marchés. Le périmètre audité est l’arbre de travail de la branche RAFIK au 29 novembre 2026, avec ses changements locaux, sur la base du commit 5e050eb. L’instance locale sert aux observations HTTP et PostgreSQL. Les tests qui écrivent ont tourné sur une copie isolée.

## Besoin et valeur

Le [cahier des besoins de novembre 2026](../AFI%20DATA/CAHIER%20DES%20BESOINS%20FONCTIONNEL1%20%20final.docx), §§1–5, demande un assistant unique pour quatre fonctions partagées. Les agents des marchés préparent et suivent la passation, les services concernés suivent l’exécution technique et financière, les responsables pilotent, et les responsables compétents arbitrent les règles et les documents. Le produit implémente trois rôles métier et un accès Admin données distinct. Il peut automatiser les calculs et les rapprochements indicatifs, assister la lecture juridique et préparer des projets. Sélection ou élimination définitive, attribution, validation, signature, notification et paiement restent sous responsabilité humaine. Le gain plausible est de réduire les recherches, les recopies et la surveillance manuelle des dates. Le temps réellement économisé en service est **NON VÉRIFIÉ — preuve insuffisante**.

- **Tâches vérifiées sur le jeu local.** Consulter les vues produites par l’API, retrouver une référence exacte, calculer les bornes et certains délais, lire les versions disponibles, produire un PV Word marqué comme projet, exporter le suivi et restaurer une version sur la copie d’audit. Les 53 tests passent. La base contient 22 dossiers réels importés, 35 lots réels et 2 dossiers d’exécution simulés. [Résultats](TEST_RESULTS.md)
- **Tâches partiellement assistées.** Prioriser des points à vérifier, rapprocher plan et suivi, préparer l’ouverture, rechercher un article et rédiger une synthèse. La fiabilité dépend des dates réelles, du lien de rapprochement et de la source juridique. Un historique d’évaluation a compté 31 appels d’offres alors que l’API courante en compte 26, plus 5 consultations. [Agent](RAFIK_AGENT_AUDIT.md)
- **Parcours non disponibles.** Dossier complet avec pièces, vérification des offres, exécution contractuelle réelle jusqu’à clôture, pénalités propres à un contrat, autres modèles administratifs, OCR, veille et consultation directe de TUNEPS. [Couverture](FUNCTIONAL_COVERAGE.md)
- **Risque déterminant.** Treize dates d’avis de contrôle sont des dates de soumission reprises. La même chaîne peut avancer visuellement la phase et masquer l’absence de preuve de l’avis. Le problème principal relève des données, des règles métier et de leur implémentation. L’IA amplifie le risque quand elle reformule ces sorties. [Workflows](BUSINESS_WORKFLOWS_AUDIT.md)

## Notation sur 100

Barème de maturité sur preuves, par domaine. 25 correspond à un prototype fragmentaire, 50 à un parcours partiel testé, 75 à un parcours représentatif prouvé avec garde-fous et 90 à une validation métier et technique en conditions représentatives. Les notes sont des appréciations d’audit, sans moyenne de certification.

| Domaine | Note | Preuve et limite | Pour atteindre 90 |
|---|---:|---|---|
| Couverture du besoin | 44 | T01–T04, suivi de passation et règles, cycle incomplet | Valider les quatre modules sur dossiers représentatifs |
| Fonctionnalités opérationnelles | 49 | T01–T03, noyau API prouvé, usage navigateur authentifié non vérifié | Parcours signés en navigateur, reprise et contrôle métier |
| Intelligence métier | 40 | T08–T11, outils spécialisés, contexte client et synthèse variable | Résolution fiable des dossiers, ambiguïtés et escalades |
| Sources et retrieval | 43 | T07–T08, 444 passages vectorisés, article attendu manqué en arabizi | Référentiel approuvé, couvrant les pièces, rappel et versions évalués |
| Fiabilité des réponses | 35 | T07–T11, cas probants et raccourci de formulation sur la complétude | Vérifier faits, liens et abstention sur jeu aveugle |
| Workflows | 36 | T03, T05, T12, suivi par étapes, transitions peu contrôlées | États, pièces, transitions, exceptions et reprise validés |
| Production documentaire | 31 | T01, deux formats d’un PV, champs métier à compléter | Modèles AFI, complétude, versions et approbation traçables |
| Qualité des données | 37 | T04–T06, données réelles mais événements déduits et champs absents | Identité stable, provenance par champ, qualité mesurée |
| UX et facilité | **NON VÉRIFIÉ — preuve insuffisante** | T02, code FR/AR et typecheck, aucune recette utilisateurs | Recette FR/AR, mobile, clavier et erreurs sur parcours complets |
| Sécurité et contrôle humain | 37 | T01–T02 et T11, contrôles de rôle et refus, cloisonnement dossier absent du modèle | Habilitations, audit nominatif, sécurité des sessions et recette dédiée |
| Tests et stabilité | 55 | T01, 53/53, mais peu de cas métier négatifs et résilience non mesurée | CI isolée, tests navigateur et incidents reproductibles |
| Valeur opérationnelle | 38 | T03–T04, lecture structurée utile, décisions encore à reconstituer | Mesurer temps gagné et erreurs sur un échantillon réel vérifié |

## Cinq corrections à faire maintenant

1. Remplacer les dates d’avis imputées par un état explicite et recalculer les dossiers concernés.
2. Verrouiller les transitions, attestations et droits par dossier, puis attribuer chaque changement à un acteur nommé.
3. Stabiliser les identifiants consultation, tentative, lot et contrat. Bloquer les imports qui effacent des saisies sans arbitrage.
4. Faire valider le référentiel et exiger une preuve pour chaque fait disputé ou décisif de Rafik.
5. Recetter un dossier réel de la programmation à la signature avec sources, alertes, confirmation et PV Word, puis recharger le dossier et vérifier le journal.

Reporter les nouveaux graphiques, modèles documentaires, intégrations et calculs de pénalités à la validation de leurs données et règles. Le prochain objectif est une recette de passation sur une copie d’un dossier réel, signée par un agent des marchés et un référent juridique, avec un cas qui doit rester en attente. [Roadmap](PRIORITIZED_ROADMAP.md)
