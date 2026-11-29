# Audit technique

## Architecture et parcours

React/Vite sert le client FR/AR, FastAPI expose JSON et SSE, SQLAlchemy persiste dans PostgreSQL 17 avec pgvector, Ollama fournit dialogue et vecteurs. Le build frontend existant est servi à la racine. /api/auth/etat déclare la connexion obligatoire. TypeScript passe sans émission. La suite API est exécutée en processus avec TestClient. Les contrôles navigateur, mobile, clavier et la correspondance du JS servi avec la totalité des changements locaux restent **NON VÉRIFIÉ — preuve insuffisante**.

| Chaîne observable dans le code | Persistance, états et limites |
|---|---|
| Marche.tsx → GET fiche / POST événement → M.situation → fiche | Persistance SQL et message d’erreur sur saisie. Confirmation booléenne sans pièce obligatoire ni règle de transition |
| Rafik.tsx → POST chat → SSE → garde et outils → réponse / carte → POST événement | Brouillon de conversation en mémoire React. Journal indépendant. Échecs d’écriture du journal silencieux. La carte confirme par la route d’événement |
| TableauAFI, Plan, Analyses, Echeances → vues et moteur → versions actives et étapes | Chargement/erreur/retry dans ui.tsx. Version sondée à intervalle dans contexte.tsx. Lecture par requête. Risque de valeurs issues d’instantanés différents en cours de reconstruction |
| Textes → recherche, articles, seuil et commission → résultats | Le texte est consultable. Les formulaires de plusieurs calculateurs attendent l’API sans traitement d’erreur local, contrairement au flux de recherche |
| AdminApp → analyser → appliquer / éditer / restaurer → donnees → tables sources et métiers | Aperçu volatil, version DB et fichier brut séparés, warnings d’orphelins. Pas de preuve UI de reprise après réouverture ni de gestion concurrente |
| Cadre / Cloche / Visuels → notifications ou données API → stockage navigateur | Marquage lu et configuration visuelle par navigateur. Risque de succès visuel malgré échec de localStorage pour les visuels |
| Connexion et Utilisateurs → auth/admin → comptes et rôles | Existence et désactivation testées. Les noms sont validés par l’Admin. La consultation par dossier n’est pas limitée à un périmètre d’affectation |

Routes sans parcours UI démontré par l’audit. Réinitialisation de démo et certains usages de l’API des textes. Une route inconnue publique /api/auth/session a renvoyé le HTML de la SPA avec 200. L’interface utilise /api/moi. Corriger le traitement des routes API inconnues évitera un faux succès d’intégration. Aucun bouton purement décoratif n’a été prouvé sur les actions principales inspectées. [API](backend/rafik/api.py#L626) · [UI](frontend/src/ui.tsx#L10)

## Données et intégrité

Marche est indexé par référence et possède des Lots et Evenements liés. Texte, Article et Passage structurent le corpus. JeuDonnees et LigneSource conservent versions et cellules. Pas de doublon de référence marché, de paire marché/lot, ni d’événement orphelin sur l’instantané SQL. La reconstruction fusionne par référence, prend les champs communs de la première ligne et attache les lots. Des références réutilisées, deux tentatives ou divergences entre lignes peuvent donc être masquées. Le plan et le suivi ont des relations heuristiques. Les deux fichiers de suivi à noms différents sont octet pour octet identiques. Aucune absence de doublon sémantique globale n’est établie. Les valeurs des formules Excel sont lues avec data_only. La fidélité d’export vérifiée porte sur les données de suivi, pas la conservation des formules.

Instantané local. Suivi v1, 51 lignes, 16 sans référence, 22 marchés et 35 lots réels. Les deux marchés simulés portent le total à 24 marchés et 37 lots. 130 événements Excel, 23 simulés et zéro saisie dans cet instantané. L’API de plan produit 31 lignes, 26 AO et 5 consultations. Statut de validation en base représente un statut applicatif. Il ne prouve pas une validation juridique AFI. [Modèles](backend/rafik/models.py#L82) · [Import](backend/rafik/ingest/excel.py#L106)

## Documents et exports

| Sortie | Provenance et format | Aptitude à l’usage |
|---|---|---|
| PV HTML | Données de situation, procédure, commission, date/heure d’ouverture, lots. documents.pv_ouverture, HTML imprimable | Projet marqué. Champs manquants remplacés ou laissés blancs. Pas de validation des offres ni de contrôle de complétude |
| PV Word | Exports.pv_ouverture_docx, python-docx, modèle construit en code | DOCX modifiable vérifié. Composition, offres et signatures à remplir. Vérifier cohérence HTML/Word, version du modèle et règles de la commission avec AFI |
| Export XLSX de vues | Outils.tsx transmet colonnes/lignes et filtres, export_xlsx sérialise | Instantané de la vue, éditable. Les valeurs sont fournies par le client. Aucun usage de preuve officielle prévu |
| Export de version Admin | donnees.exporter, lire/ecrire_xlsx et CSV, valeurs historiques | Excel/CSV réimportables au niveau des marchés selon le test. La correspondance cellule par cellule et la préservation des formules ne sont pas établies |
| Impression | Outils.tsx et impression du navigateur | Sortie locale. Pas de validation, signature ou archivage documentaire dans l’application |

Le PV est prérempli de manière déterministe. Les données imputées ou sélectionnées restent possibles en entrée. Il n’existe pas de cycle de brouillon, approbation et version figée. Le résultat reste un projet à compléter. Avis, lettres et rapports sont demandés au cahier des besoins mais aucun générateur dédié n’a été trouvé. [PV HTML](backend/rafik/documents.py#L13) · [Exports](backend/rafik/exports.py#L93)

## Sécurité, fiabilité et configuration

Observations statiques à recetter. Le middleware contrôle les salariés, les routes privées Admin appliquent une dépendance distincte, et les rôles sont relus. Les routes HTML/Word ne réutilisent pas le droit preparer_documents de l’agent. Le journal d’échange stocke essentiellement session/role, et la saisie stocke le libellé du rôle comme auteur/validateur. Le compte administrateur partagé limite l’imputabilité. Le client et le serveur supportent un jeton en paramètre d’URL. Le mode de démo sans authentification et la route de réinitialisation doivent être isolés. La configuration PostgreSQL Compose publie le port sur les interfaces de l’hôte. Aucun test intrusif n’a été réalisé. [Droits](backend/rafik/droits.py) · [API](backend/rafik/api.py#L44) · [Compose](docker-compose.yml)

Le .env est ignoré et son contenu n’a pas été lu pour ce rapport. Le dossier AFI DATA apparaît non suivi et n’est pas couvert par l’ignore racine constaté. Les fichiers métier sensibles doivent être classés avant commit. Pas de migrations versionnées, CI ou plan de reprise identifié dans Rafik. Le démarrage s’appuie sur create_all et des init idempotentes, sur un environnement local. Les versions de dépendances Python ont principalement des bornes minimales. Les tests signalent deux avertissements FastAPI sur la déclaration startup. Sauvegardes, restauration de service et charge GPU restent **NON VÉRIFIÉ — preuve insuffisante**.
