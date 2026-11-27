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
python -m rafik.ingest.charger --vecteurs    # décret, tableau AFI, référentiel, données simulées, vecteurs (~1 min)
cd ../frontend && npm install && npm run build
cd ../backend && uvicorn rafik.api:app --port 8010      # puis http://127.0.0.1:8010
```

Tests : `cd backend && python -m pytest` (37 tests). Mesure de la recherche : `python -m mesures.eval_recherche`.
Démonstration reproductible : `RAFIK_DATE_REFERENCE=2026-11-28`.

## Données

| Donnée | Origine | Statut |
|---|---|---|
| Décret 2014-1039 (FR + AR, consolidé) | legislation-securite.tn (base DCAF), contrôle sur lois.tn (JORT n° 22 du 18/03/2014) | Public, dans `data/corpus/` |
| Tableau de suivi des marchés | AFI (dossier Input du hackathon) | **Lu sur place, jamais copié dans le dépôt** (noms de sociétés, montants) |
| 2 marchés en exécution, 2 notes internes, 1 fiche piégée | Rafik | **SIMULÉS**, signalés partout |
| Jours fériés | Décret présidentiel 2021-223 ; fêtes religieuses = dates prévisionnelles | À confirmer chaque année |

Voir `LIMITES.md` (limites connues et travail restant) et `LICENCES.md` (modèles, bibliothèques, coûts).
