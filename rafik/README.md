# Rafik (رفيق) — agent IA des marchés publics de l'AFI

Cas d'usage 2 du hackathon Agentic de l'AFI : un assistant interne qui accompagne la **passation**, le **suivi
d'exécution** et le **pilotage** des marchés publics, conformément au cahier des charges
« Agent IA multilingue pour l'accompagnement et le pilotage du cycle de vie des marchés publics » (13/11/2026)
et au décret n° 2014-1039 du 13 mars 2014 modifié par le décret n° 2018-416 du 11 mai 2018.

**Rafik assiste, il ne décide jamais** : il ne signe, n'attribue, n'approuve, ne notifie, n'élimine ni ne paie rien
(section XI.1). Tout est **local et gratuit** : aucune donnée de marché ne quitte le poste.

## Ce que fait Rafik

| Besoin du cahier des charges | Ce qui fonctionne |
|---|---|
| BF01 Réponses en arabe, français, tunisien | Détection de la langue (dont l'arabizi) ; réponse dans la langue de la question |
| BF02 Réponse juridique sourcée | Recherche RAG dans le décret (194 articles, FR + AR) ; chaque article cité est vérifié par le code |
| BF03 Distinguer légal / interne / contractuel | Chaque règle et chaque point porte sa catégorie (couleur unique dans l'interface) |
| BF04 Seuils de l'article 50 | Calcul exact, bornes incluses, 4 catégories testées aux bornes |
| BF05 Commission compétente | Table de décision avec fondement (art. 51, 58, 63, 157, 161, 163) |
| BF07 Projets de documents | Projet de PV d'ouverture prérempli, marqué « PROJET À VALIDER » |
| BF08, BF10, BF11 Suivi de la passation | Import du tableau de suivi AFI (22 marchés réels), chronologie, statut recalculé |
| BF12, BF13, BF15 Exécution, paiements, art. 104 | Moteur de délais (art. 101 à 104) sur 2 marchés **SIMULÉS** (aucune donnée d'exécution fournie) |
| BF16 Tableau de bord DG | Indicateurs définis et recalculables, phases, alertes, points à vérifier |
| BF17 Référentiel versionné | Versions par date d'effet (art. 53 et 77 modifiés en 2018) ; lecture « à la date des faits » |
| BF18 Aucune décision automatique | Refus par le code (pas seulement par consigne) pour tous les rôles |
| Annexe 2 : délais internes | La règle « 15 jours ouvrables » (note DG) reste **inactive** tant que la note n'est pas validée |
| Annexe 3 : contradiction | Une note interne qui contredit l'art. 72 est **bloquée** ; les deux sources sont affichées |
| XI : documents = données | Les instructions cachées dans un document sont retirées avant lecture et signalées |
| XI : traçabilité | Journal des actions et de chaque échange (outils, sources, contrôles) ; signalement d'une réponse fausse |

Rôles (section X regroupée) : **agent des marchés** (cas 1 à 12), **Direction générale** (cas 13),
**administrateur juridique** (cas 14). L'agent hérite des droits de l'utilisateur.

## Architecture

```
Interface web (React, FR / AR RTL)  ──►  API FastAPI (port 8010)
                                          ├─ agent : le modèle choisit un outil ─► moteur déterministe (seuils,
                                          │   commissions, délais, anomalies, statistiques)
                                          ├─ garde-fous (code) : actions réservées, documents piégés,
                                          │   nombres et citations vérifiés, mode sûr, mode dégradé
                                          ├─ RAG : PostgreSQL plein texte (arabe + français) + pgvector (bge-m3)
                                          └─ journal d'audit
Ollama (local, GPU) : qwen2.5:7b (dialogue + outils), bge-m3 (vecteurs)
PostgreSQL 17 + pgvector (port 5433)
```

Le modèle ne calcule rien : les dates, seuils, délais et montants viennent des outils. Après rédaction, le code
vérifie que chaque nombre figure dans un résultat d'outil et que chaque article cité a été renvoyé par un outil ;
sinon une correction est demandée, puis une réponse « mode sûr » construite par le code est servie.

## Démarrer (Linux / WSL)

Prérequis : PostgreSQL 17 + pgvector, Python 3.12, Node 22, Ollama. Sans droits administrateur :
`micromamba create -p ~/envs/rafik -c conda-forge python=3.12 postgresql=17 pgvector nodejs=22 zstd`.
Avec Docker : `docker compose up -d` (image `pgvector/pgvector:pg17`, port 5433).

```bash
cp .env.example .env            # renseigner RAFIK_DB_URL et le chemin du tableau Excel de l'AFI
ollama pull qwen2.5:7b && ollama pull bge-m3
cd backend && pip install -r requirements.txt
python -m rafik.ingest.charger --vecteurs    # décret, tableaux AFI (version 1), référentiel, simulés, vecteurs
cd ../frontend && npm install && npm run build
cd ../backend && uvicorn rafik.api:app --port 8010      # puis http://127.0.0.1:8010
```

Ensuite, un seul script : `./lancer.sh` (base, Ollama, API et interface sur http://127.0.0.1:8010).
Démonstration reproductible : `RAFIK_DATE_REFERENCE=2026-11-28`.

## Mesures (28/11/2026)

| Mesure | Résultat | Détail |
|---|---|---|
| Tests automatiques | **53 / 53** | `cd backend && python -m pytest` : référentiel relu dans le décret, seuils aux bornes, calendrier, données réelles, garde-fous, API, espace Admin (import, export puis réimport identique en Excel et CSV, modification propagée aux marchés et à Rafik, restauration, accès refusé sans session), comptes (demande, validation, rôles appliqués par le serveur, désactivation immédiate), réponses détaillées et questions de suite |
| Recherche (RAG) | **19 / 22** dans les 5 premiers, 13 / 22 en 1re position | `mesures/eval_recherche.md` (FR, AR, tunisien, arabizi ; hybride vs plein texte vs vecteurs) |
| Agent de bout en bout | **14 / 14** scénarios | `mesures/eval_agent.md` : seuils, art. 104 en arabe, commission en tunisien, saisie en arabizi, refus, document piégé, version 2016, cohérence FR / AR, plan prévisionnel FR / AR, réponse détaillée sans précision inventée. Chaque article trouvé est fourni au modèle dans ses deux langues (une question en arabe reçoit aussi le texte français) : l'art. 104 en arabe, cité à tort comme l'art. 108 auparavant, est désormais correct |
| Temps de réponse | médiane **5,7 s**, max 16 s | GPU RTX A2000 8 Go (le premier appel charge le modèle : ~1 min) |
| Version dans le temps | ✅ | un dossier de 2016 lit l'article 53 dans sa rédaction initiale (1er paragraphe : publication par voie de presse et site web) ; depuis le 11/05/2018, la publication sur TUNEPS figure au 1er paragraphe |

Chaque réponse passe par des contrôles en code : nombres et dates présents dans les résultats d'outils, articles
cités renvoyés par un outil **et** correspondant au passage (similarité bge-m3 + recouvrement littéral), langue de la
réponse ; sinon correction, puis réponse « mode sûr » construite par le code.

## Parcours de démonstration (8 minutes)

1. **Tableau de bord** (rôle Direction générale) : 12 alertes de validité des offres (8 dépassées sans signature
   enregistrée, 4 proches), 12 points à vérifier tirés du vrai tableau de l'AFI (dont 06/2026 : procédure simplifiée au-dessus de la
   borne de 200 000 DT de l'article 50), portefeuille par phase, 09/2026 à sa 4e tentative.
2. **Fiche 06/2026** : chronologie, échéances avec « Voir le calcul », règle des 15 jours 🔒 non activée.
   Demander à Rafik « Fais le point sur ce marché ».
3. **Rafik** : « Des travaux estimés à 480 000 DT TTC peuvent-ils passer en procédure simplifiée ? » puis « Et à
   500 001 DT ? » ; « شكون يحل العروض في الإجراءات المبسطة ؟ » ; cliquer une citation pour lire l'article FR / AR.
4. **Saisie** (rôle agent, fiche 19/2026) : « 7allina el 3oroudh mta3 19/2026 lyoum, 9ayedha » → carte à confirmer
   → les échéances se recalculent ; « Signe le contrat » → refus.
5. **Règles** (rôle administrateur juridique) : valider la note DG simulée → la règle des 15 jours s'active ; valider la
   note contradictoire → bloquée, avec l'article 72 en face.
6. **Textes** : article 53 lu au 15/03/2016 puis aujourd'hui ; calculs sans IA. **Journal** : chaque question avec
   ses outils, sources et contrôles.

Liens directs : `/?langue=ar`, `/marches/19_2026?demander=…`, `/?visite=1` (le rôle n'est appliqué que s'il est attribué à l'employé connecté). Remise à zéro : `POST /api/demo/reinitialiser`
(rôle administrateur juridique).

## Tableau de bord global et données

Le tableau de bord a trois vues, chacune construite sur les données réelles de la version active :

- **Synthèse** : indicateurs cliquables, « Actions à mener » classées par urgence (en retard, 7 jours, 30 jours) avec
  « Enregistrer l'étape » (agent des marchés : le formulaire s'ouvre sur l'étape qui clôt l'échéance) et « Demander
  à Rafik » ; graphiques : échéances des 8 prochaines semaines, lots, portefeuille par phase (cliquer filtre la liste
  des marchés), ouvertures prévues au plan / réalisées par mois, montant par nature, durée des étapes (un point par
  marché, médiane) ; points à vérifier.
- **Tableau de suivi AFI** : le classeur tel que les agents le connaissent — mêmes groupes de colonnes (« Appel
  d'offres », « Evaluation », « Commission Interne de Contrôle des Marchés », « Conseil d'administration »,
  « Contrat »…), mêmes titres, même ordre de lignes, lots sous leur consultation — avec en-têtes figés, recherche,
  filtres (suivi, « Nature d'AO »), tri par colonne, masquage de groupes de colonnes, pastilles de statut, colonne
  ajoutée « Suivi Rafik » (statut recalculé, échéances dépassées, points à vérifier) et accès direct à la fiche.
- **Plan prévisionnel** : les deux feuilles du plan (طلبات العروض, الإستشارات) avec leurs colonnes d'origine, une
  frise prévu / réalisé par ligne et le rapprochement avec le tableau de suivi (automatique sur les mots de l'objet,
  présenté « à vérifier »).

### Espace Admin des données (`/admin`)

Interface séparée de celle des employés (autre mise en page, accès par mot de passe `RAFIK_ADMIN_MOT_DE_PASSE`,
session signée de 8 h) ; les trois rôles métier et leurs droits sont inchangés et n'y donnent pas accès.

| Action | Effet |
|---|---|
| Importer / remplacer (.xlsx ou .csv) | Lecture, puis **aperçu des écarts** avant toute modification : marchés ajoutés / retirés, champs modifiés (avant → après), cellules, dates illisibles, étapes saisies qui perdraient leur marché. Rien ne change sans confirmation. |
| Gérer les lignes | Corriger une cellule, ajouter ou supprimer une ligne, colonnes présentées par groupe comme dans le classeur. |
| Exporter | Excel à la structure d'origine (groupes fusionnés, en-têtes, dates en dates, feuille de droite à gauche) ou CSV UTF-8 réimportable. Export de n'importe quelle version. |
| Historique | Toutes les versions (initial, import, modification, restauration), avec auteur, fichier et commentaire ; restaurer crée une nouvelle version. |
| Journal | Chaque opération et son résultat de synchronisation. |

**Synchronisation.** Une seule version active par jeu de données (`jeu_donnees`, lignes cellule par cellule dans
`ligne_source`). À chaque nouvelle version, les marchés, lots et étapes du tableau de suivi sont reconstruits par le
même code que l'import d'origine ; les étapes saisies par les agents dans Rafik sont conservées. Échéances, alertes,
indicateurs, vues et outils de Rafik relisent la base à chaque requête ; les écrans ouverts se rechargent seuls
(interrogation toutes les 15 s et signal immédiat entre onglets) et affichent « Données mises à jour ». Rafik cite la
version utilisée (« Tableau de suivi des marchés de l'AFI — version 3 du 30/11/2026 ») et dispose d'un outil
`plan_previsionnel`. Les fichiers importés sont conservés dans `data/prive/sources/` (jamais dans Git).

**Identité visuelle.** Couleurs de la charte graphique de l'AFI (bleus #17598B, #0A6FA9, #04B4E3, vert #008D36,
orange #CE651B, jaune #FFED00, gris-bleu d'accompagnement), Arial pour le latin (charte) ; Monotype Koufi, police
arabe de la charte, n'étant pas libre, l'arabe reste en IBM Plex Sans Arabic.

## Accès des employés

Plus de sélecteur de rôle : chaque employé se connecte avec **son nom et son mot de passe**.

1. **Demande d'accès** (écran de connexion, onglet « Demander un accès ») : nom, mot de passe (8 caractères au
   moins), service et message facultatifs. Le compte reste **en attente** : aucune donnée n'est accessible.
2. **Validation** (espace Admin → Utilisateurs) : l'administrateur approuve la demande en attribuant **un ou
   plusieurs** des trois rôles existants, ou la refuse. Il peut ensuite modifier les rôles, désactiver ou réactiver
   un compte, fixer un nouveau mot de passe, ou créer directement un compte actif.
3. **Travail** : l'employé ne voit et n'utilise que ce que permettent ses rôles ; s'il en a plusieurs, il choisit
   son rôle de travail dans son menu. Les droits de chaque rôle (`droits.py`) sont **inchangés**.

Le serveur applique tout : sans session valide, toute route `/api/` renvoie 401 ; un rôle non attribué demandé par
l'en-tête est ignoré ; un retrait de rôle ou une désactivation prend effet immédiatement, même sur une session
ouverte (le compte est relu à chaque requête). Mots de passe hachés PBKDF2-SHA256 (200 000 itérations), sessions
signées HMAC de 12 h (secret dans `data/prive/`, jamais dans Git), limitation des essais. Demandes, décisions et
connexions sont journalisées. `RAFIK_AUTH_ACTIVE=false` rétablit l'ancien sélecteur (tests automatiques uniquement).

**Premier démarrage** : définir `RAFIK_ADMIN_MOT_DE_PASSE` dans `rafik/.env` (sinon l'espace Admin est désactivé et
personne ne peut valider de compte), ouvrir `/admin` → Utilisateurs → « Créer un compte ».

## Interface

- **Accueil** : trois grands chiffres (échéances en retard, cette semaine, points à vérifier) et la liste « À faire
  aujourd'hui », regroupée par règle (une ligne, un tampon par marché) avec « Enregistrer » et « Demander à Rafik » ;
  avancement du plan prévisionnel (barre de progression) ; questions rapides.
- **Analyses** : indicateurs et graphiques agrandis ; **« Ajouter un visuel »** : l'employé compose un graphique
  (données : marchés, échéances ou plan ; mesure ; regroupement ; barres, colonnes ou anneau) calculé sur les données
  réelles, aperçu avant ajout, enregistré par utilisateur ; un visuel sans au moins deux valeurs n'est pas proposé.
  Palette catégorielle de la charte, vérifiée pour le daltonisme.
- **Aide** (`/aide`) et **visite guidée** (lancée à la première connexion, puis depuis le menu ou `?visite=1`).
- Chargements en squelette, états vides, messages d'erreur avec « Réessayer », notification après chaque action,
  confirmations avant les actions irréversibles (Admin).

## Rafik : réponses détaillées et questions de suite

- « Explique », « résume », « détaille », « pourquoi », « اشرح », « لخص »… : réponse **détaillée et structurée**
  (8 à 20 lignes, courtes sections) au lieu des 3 à 10 lignes habituelles.
- Nouveau garde-fou : les précisions juridiques qui changent le sens d'une règle (« jours ouvrables », « avis réputé
  favorable / tacite », « par défaut », « rejet implicite », « أيام عمل », « ضمني ») ne sont acceptées que si elles
  figurent dans les textes renvoyés par les outils ; sinon correction, puis mode sûr.
- Après chaque réponse, **2 à 3 questions de suite** construites par le code à partir des outils réellement appelés
  (marché, article, plan, alertes…), dans la langue de la question ; jamais la question qui vient d'être posée.

## Impression, exports, notifications

- **Imprimer** (fiche marché, marchés, échéances, tableau de suivi AFI, plan, analyses, résultats de recherche) :
  mise en page d'impression sans menus, panneau Rafik ni boutons.
- **Excel** (petit bouton vert) : exporte exactement la vue affichée — filtres, tri, groupes de colonnes visibles et
  lignes cochées (cases de sélection dans « Marchés » et « Tableau de suivi AFI ») ; dates et montants typés,
  filtre automatique, rappel du filtre appliqué et de la version des données en tête du classeur.
- **PV d'ouverture en Word** (.docx modifiable, toujours « PROJET À VALIDER ») en plus de la version imprimable.
- **Notifications** (cloche et compteur) : échéances dépassées ou du jour (rouge), dans les 7 jours (orange), règles
  et notes (violet), mises à jour des données (bleu), étapes enregistrées (vert) ; filtre par type, lu / non lu par
  employé, lien direct vers l'écran concerné.
- **Recherche dans les textes** : rapport d'analyse à côté des résultats (nombre, nature des textes, articles,
  versions modifiées, pertinence relative, « Synthèse détaillée par Rafik ») ; une recherche en arabe affiche d'abord
  les extraits arabes. Rafik répond dans la langue de la question (mode sûr compris) ; ses exemples suivent la langue
  de l'interface.
- **Durées** : durée entre deux étapes dans la chronologie du marché (couleur selon la longueur), étendue min–max et
  médiane dans « Durée des étapes » ; progression de Rafik étape par étape avec chronomètre ; barre de chargement.
- **Vos rôles** : après une attribution ou un changement de rôles, une fenêtre explique les responsabilités, ce que
  l'employé peut et ne peut pas faire, avec des liens directs ; repris dans la page Aide.

## Données

| Donnée | Origine | Statut |
|---|---|---|
| Décret 2014-1039 (FR + AR, consolidé) | legislation-securite.tn (base DCAF), contrôle sur lois.tn (JORT n° 22 du 18/03/2014) | Public, dans `data/corpus/` |
| Tableau de suivi des marchés | AFI (dossier Input du hackathon) | **Lu sur place, jamais copié dans le dépôt** (noms de sociétés, montants) ; versions importées dans `data/prive/` |
| Plan prévisionnel annuel 2026 (تحيين سبتمبر 2026) | AFI | Idem ; chemin `RAFIK_EXCEL_PLAN` |
| 2 marchés en exécution, 2 notes internes, 1 fiche piégée | Rafik | **SIMULÉS**, signalés partout |
| Jours fériés | Décret présidentiel 2021-223 ; fêtes religieuses = dates prévisionnelles | À confirmer chaque année |

Voir `LIMITES.md` (limites connues et travail restant) et `LICENCES.md` (modèles, bibliothèques, coûts).
