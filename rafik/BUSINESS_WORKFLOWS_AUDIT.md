# Workflows métier

La base métier de chaque parcours est le cahier des besoins de novembre 2026 référencé dans [la matrice](FUNCTIONAL_COVERAGE.md). Les articles cités ci-dessous désignent le référentiel du dépôt. Les observations de l’implémentation et les preuves d’exécution sont détaillées dans [la recette](TEST_RESULTS.md).

## Programmation, publication et lancement — §3.1

1. L’Admin importe ou modifie un plan Excel/CSV. Le plan fournit objet, financement, coût prévisionnel et mois. Le suivi fournit référence, objet et dates.
2. plan.rapprocher compare le premier mot et les termes distinctifs, avec un seuil de 0,75 et une affectation gloutonne un-à-un. Vues et agent relisent la version active.
3. La vue rapproche 11 lignes et fournit une frise. Le lien est indicatif. Aucun parcours d’arbitrage durable ou de confirmation manuelle d’un rapprochement n’a été identifié. Une ligne non rapprochée peut avoir été lancée sous un intitulé différent.
4. Le moteur de seuil demande nature et estimation TTC. Sur suivi réel, la nature vient du libellé et le montant attribué peut servir d’indice. Les anomalies invitent à vérifier. Une mesure d’admissibilité requiert l’estimation initiale officielle et une catégorie confirmée. La publication TUNEPS est une date importée ou saisie.

## Ouverture, évaluation, contrôle, signature — §3.1

- La fiche présente lots, étapes, points à vérifier et échéances. L’agent propose une saisie ou prépare le PV. L’utilisateur confirme dans la carte ou saisit dans la fiche. L’API vérifie rôle, type, date parsable, confirmation et référence. L’événement et le journal sont persistés dans une transaction, puis la situation est recalculée.
- **P0-01.** excel.lire_grille reporte la date de soumission dans treize avis quand une observation existe. marches.statut peut utiliser cet événement pour avancer la phase. marches.echeances n’ajoute l’attente de complétude que lorsqu’il y a une soumission et aucun avis. Une date réelle inconnue doit rester inconnue et un avis textuel doit rester une observation jusqu’à confirmation. [Import](backend/rafik/ingest/excel.py#L163) · [Moteur](backend/rafik/moteur/marches.py#L140)
- **P1-02.** ajouter_evenement accepte un type du catalogue et la case de confirmation. La chaîne ne contrôle ni prérequis, ni cycle/tentative, ni doublon de saisie, ni preuve de l’acte déclaré. Une saisie d’une signature atteste une date déclarée. Le moteur fait ensuite remonter l’étape la plus avancée passée. La prochaine étape affichée vient des événements futurs déjà datés. Un enchaînement valide exige un dossier témoin et des exceptions arbitrées par l’AFI. [API](backend/rafik/api.py#L205) · [Statut](backend/rafik/moteur/marches.py#L95)
- La règle interne des 15 jours est inactive à l’origine. Le paramètre de 15 jours calendaires du tableau peut pourtant produire un point à vérifier. Ces deux notions doivent être explicites pour éviter d’assimiler un paramètre à un délai opposable. Les prorogations, absences de pièces, relances et dates limites doivent être testées par tentative. Les échéances utilisent les occurrences d’événement choisies par type et date, au niveau du marché.
- Aucun parcours d’évaluation contradictoire des offres, de validation d’un classement ou de gestion des pièces de commission n’a été identifié. La commission complète, vérifie et signe le procès-verbal en dehors de Rafik.

## Exécution et clôture — §3.2

Les événements du moteur couvrent des jalons d’exécution. Le référentiel embarqué utilise notamment les articles 101 à 104 et les déclencheurs d’exécution. Le test sur SIM-01 vérifie une échéance au 29 décembre 2026 et SIM-02 fournit un retard de constatation. Le suivi réel a zéro signature ou événement d’exécution dans la base observée. Un contrat, ses versions, ordres de service, suspensions, reprises, décomptes, garanties, pièces de paiement et réceptions doivent établir les faits et l’assiette de calcul. Les événements plats ne constituent pas à eux seuls un suivi contractuel. Aucune clôture administrative et financière réelle, aucun calcul de pénalités ni document d’exécution validé n’a été démontré. [Tests moteur](backend/tests/test_moteur.py#L73)

## Juridique et alertes — §§3.3–3.4

- Un administrateur juridique examine les notes et active ou désactive des règles. Le contrôle de conflit compare sujet, durée, unité et déclencheur. La note simulée contradictoire est bloquée avec les deux références, testé. Une règle « à vérifier » peut passer à « valide » avec justification textuelle. Une véritable mise en vigueur exige une pièce authentifiée, sa portée et son auteur. [Registre](backend/rafik/moteur/regles.py#L36)
- Les écrans recalculent échéances, retards et points. Le moteur attend la réception du dossier complet pour démarrer le délai de contrôle quand l’absence d’avis est correctement représentée. Les alertes sont calculées à la demande. La preuve d’une diffusion ou escalade proactive reste insuffisante. Les jours religieux sont à valider. [Limites](LIMITES.md)

## Import, correction, restauration — §4

L’Admin ouvre un aperçu, lit différences, dates illisibles et références de saisies menacées, puis confirme. La version et la reconstruction sont dans une transaction DB. La copie du fichier précède la transaction. Les événements saisis sont reportés par la seule référence. Une référence retirée ou modifiée peut perdre ses événements à la synchronisation. Restaurer crée une version à partir des lignes sources et ne reconstitue pas une saisie déjà perdue. La version vue à l’aperçu ne fait pas partie du contrôle d’application. Risques sur concurrence et nouvelle tentative. Le test existant couvre correction de cellule, propagation à une fiche et à l’outil, puis restauration. [Données](backend/rafik/donnees.py#L195) · [Test](backend/tests/test_donnees.py#L64)
