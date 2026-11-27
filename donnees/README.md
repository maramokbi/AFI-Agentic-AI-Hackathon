# P2 · Données

Tout ce que Dalila sait vient d'ici : les zones et les lots de l'AFI, la FAQ, les pages web
(TIA, SICAD…), et le texte OCR des cahiers des charges. Tout est dans **PostgreSQL + pgvector**.

```
afi.sql ──► schéma afi (copie brute) ──► schéma dalila (propre, sans promoteurs) ──► vues v_zones, v_lots   (SQL, P3)
PDF ──► OCR page par page ──► pages ──► passages (chunks) ──► traduction FR ──► vecteurs bge-m3 ──► rechercher_documents() (P3)
                                  ▲
                         admin : corriger, remplacer, refaire
```

## Démarrage rapide pour l'équipe (≈ 15 min, sans refaire l'OCR)

La base complète (zones, lots, pages OCR, passages + vecteurs, règles) est dans
`donnees/base/dalila_base.dump`, dans le dépôt (privé). Elle ne contient **aucun nom de promoteur**.

```powershell
git clone git@github.com:maramokbi/AFI-Agentic-AI-Hackathon.git ; cd AFI-Agentic-AI-Hackathon
git checkout p2
copy .env.example .env
docker compose up -d                                                   # Postgres + pgvector (Docker Desktop lancé)
powershell -ExecutionPolicy Bypass -File donnees\partager_base.ps1 importer   # charge la base
py -m venv .venv ; .venv\Scripts\Activate.ps1
pip install -r donnees/requirements.txt
pytest tests/test_donnees.py                                           # tout doit passer
python -m donnees.recherche "hauteur maximale des constructions" --zone 932119
```

- Le premier appel de recherche télécharge les modèles bge-m3 et bge-reranker-v2-m3 (≈ 4,5 Go, une fois).
- Admin : `uvicorn admin.app:app --port 8001` → http://localhost:8001/admin (identifiants dans `.env`).
  Pour voir les images des pages dans l'admin, récupérer les PDF publics (≈ 900 Mo, hors Git) :
  `python -m donnees.sources_pdf telecharger`.
- Le texte OCR brut (un JSON par page, 2 135 pages, 60 cahiers) est aussi dans `donnees/base/ocr_pages_json.zip` :
  il ne sert qu'à reconstruire la base sans refaire l'OCR (dézipper dans `donnees/sortie_ocr/json/`, puis
  `python -m donnees.ocr.ocr_pdf charger` et `python -m donnees.pipeline apres-ocr`). La base importée le contient déjà.
- Les PDF (870 Mo) ne vont pas dans Git : 58 se retéléchargent avec `python -m donnees.sources_pdf telecharger` ;
  Mghira 02 et 03 sont dans le dossier `cahier_charges` fourni par les organisateurs.
- Une correction faite dans un admin reste sur ce PC. Pour la partager : `partager_base.ps1 exporter`,
  puis commit de `donnees/base/dalila_base.dump`.

## La couche P2 en un coup d'œil (branche `p2`)

P2 est la **couche données** de Dalila. Elle ne parle jamais à l'utilisateur : elle garde ce que
Dalila sait et le rend à l'agent (P3) sous deux formes, des **vues SQL** pour les faits chiffrés
(zones, lots, prix) et des **fonctions Python** pour les textes (cahiers des charges, FAQ, pages web).

```
                 ENTRÉES                                   P2 (ce dépôt)                                SORTIES (lues par P3)
afi.sql (dump MySQL de l'AFI) ─┐                                                              ┌─ vues SQL dalila.v_zones, dalila.v_lots
61 cahiers des charges (PDF) ──┼─► Postgres 17 + pgvector (Docker) ─► schéma dalila ──────────┼─ rechercher_documents(question_fr, …)
corrections dans l'admin ──────┘    OCR · découpage · vecteurs bge-m3 · règles par zone       └─ regles_zone(code_zone, …)
```

### Ce qui tourne, et où

| Élément | Où | Rôle |
|---|---|---|
| PostgreSQL 17 + pgvector | conteneur Docker `dalila-postgres`, port 5432 | toutes les données, y compris les vecteurs (1 024 dimensions, index HNSW) |
| Code Python `donnees/` | sur le PC (pas dans Docker) | import, OCR, découpage, vecteurs, recherche |
| Admin `admin/` (FastAPI + SQLAdmin) | sur le PC, port 8001 | corriger les données et les pages OCR, gérer les PDF |
| Modèles bge-m3 et bge-reranker-v2-m3 | dossier `HF_HOME`, téléchargés au premier appel | transforment la question en vecteur et reclassent les résultats |

Connexion à la base (valeurs de `.env`) : `postgresql://dalila:dalila@127.0.0.1:5432/dalila`, schéma `dalila`.
En Python : `from donnees.reglages import connexion` (psycopg 3, pgvector déjà enregistré).

### Contenu de la base (schéma `dalila`)

| Table / vue | Lignes | Contenu |
|---|---|---|
| `v_zones` | 185 | zone, gouvernorat, superficies, prix/m², `visible_carte`, `nb_lots`, `nb_lots_disponibles`, `plus_grand_lot_disponible_m2`, `cahier_charges_url` |
| `v_lots` | 6 579 | lot, zone, superficie, étape, `disponible`, `statut_inconnu` |
| `gouvernorats` | 24 | noms français et arabes (déduits des zones, `a_verifier`) |
| `commodites`, `services_proximite` | — | ports, aéroports, services autour de chaque zone, avec distance |
| `connaissances` | 85 | FAQ de l'AFI |
| `chunks` | 5 709 | passages indexés : 60 cahiers des charges, FAQ, 150 pages web, 185 fiches de zone |
| `regles_zone` | 2 714 (60 zones) | COS, CUF, hauteur, retraits, clôtures, superficie minimale, espaces verts, stationnement, activités autorisées / interdites : **phrase exacte + page** |
| `documents`, `pages` | 106 / 2 135 | PDF et texte OCR page par page (avec la confiance) |

Aucune colonne ne contient de nom de promoteur (le test `test_aucun_promoteur_dans_dalila` le vérifie).

### Entrées et sorties de chaque fonction

**`rechercher_documents`** : les passages qui répondent à une question.

```python
from donnees.recherche import rechercher_documents
rechercher_documents(
    question_fr="hauteur maximale des constructions",   # ENTRÉE : question en français (fournie par P1)
    question_originale="chnowa el 3olou el maximum",    # optionnel : message d'origine (rattrape une mauvaise traduction)
    code_zone=931101,                                   # optionnel : priorité aux passages de cette zone
    k=5,                                                # nombre de résultats (défaut config : 5)
    reranker=None)                                      # None = config (auto : seulement si GPU), True, False
```
Sortie : une liste triée du meilleur au moins bon.
```json
[{"texte": "## Article 11 : Hauteur maximale des constructions\nLa hauteur des constructions … ne pourra excéder 15 mètres …",
  "texte_fr": "… (traduction si le passage n'est pas en français)",
  "citation": "CC-Gabes-2005.pdf — Article 11 : Hauteur maximale des constructions (p. 34)",
  "url": "https://www.afi.nat.tn/wp-content/uploads/2023/12/CC-Gabes-2005.pdf",
  "origine": "cahier_charges", "code_zone": 931101, "page_debut": 34, "page_fin": 34, "score": 0.08}]
```
`origine` vaut `cahier_charges`, `connaissance` (FAQ), `source_web` ou `fiche_zone`. Les chiffres se citent
depuis `texte` (l'original), jamais depuis `texte_fr`.

Chaque résultat a aussi `url_page` : le lien qui ouvre le PDF **à la page du passage**
(`…pdf#page=34`), à mettre dans la balise `[[PDF:url_page:libellé]]`. Les cahiers sont des scans
sans couche texte : on ne peut pas surligner la phrase dans le PDF ; ouvrir la bonne page et citer
la phrase exacte est la version fiable.

**`rechercher(q, k)`** : la même recherche au format qu'attend déjà l'agent P3
(`agent.agent.rechercher`, mode dégradé). Il suffit de remplacer la FAQ factice par
`from donnees.recherche import rechercher`.
```json
[{"texte": "…", "source": "CC-Gabes-2005.pdf — Article 11 : Hauteur maximale des constructions (p. 34)",
  "url": "https://…/CC-Gabes-2005.pdf", "url_page": "https://…/CC-Gabes-2005.pdf#page=34",
  "page": 34, "origine": "cahier_charges", "code_zone": 931101, "score": 0.08}]
```

**`regles_zone`** : les règles d'urbanisme d'une zone, sans recherche.

```python
from donnees.recherche import regles_zone
regles_zone(931101, regles=["hauteur_max", "cos"])   # regles=None : toutes
```
```json
[{"regle": "hauteur_max", "page": 34, "valide": false,
  "valeur": "La hauteur des constructions édifiées sur une propriété ne pourra excéder 15 mètres …",
  "extrait": "[CHAPITRE II REGLEMENT D'URBANISME APPLICABLE A LA ZONE A › Article 11 : Hauteur maximale …] …",
  "nom_original": "CC-Gabes-2005.pdf", "url_publique": "https://www.afi.nat.tn/…/CC-Gabes-2005.pdf"}]
```
Une zone peut avoir plusieurs sous-zones avec des valeurs différentes : l'agent cite la phrase et sa
sous-zone (`extrait`), il ne la résume pas en un seul chiffre. `valide = true` quand un humain l'a validée dans l'admin.

**Vues SQL** : les faits chiffrés.

```sql
-- zones visibles d'un gouvernorat, avec leurs lots disponibles
SELECT code_zone, nom_fr, prix_m2, nb_lots_disponibles, plus_grand_lot_disponible_m2, cahier_charges_url
FROM dalila.v_zones WHERE visible_carte AND gouvernorat = 'Sfax' ORDER BY prix_m2;

-- lots disponibles d'au moins 2 000 m² dans une zone
SELECT numero, superficie_m2 FROM dalila.v_lots
WHERE code_zone = 931500 AND disponible AND superficie_m2 >= 2000 ORDER BY superficie_m2;
```

### Outils prêts pour l'agent : `donnees/outils_agent.py`

Les 5 outils de P3 (`rechercher_zones`, `lister_lots`, `details_zone`, `service_afi`, `contact_afi`)
avec **les mêmes noms, paramètres et clés de résultat** que `agent/outils.py` (les gabarits de P3 marchent
sans changement), mais lus dans la base, avec les règles de P2 déjà appliquées (disponibilité = étape 1,
zones visibles seulement, aucun promoteur). Deux outils de plus : `rechercher_documents` (avec verdict)
et `regles_zone`. Leur description pour Ollama : `OUTILS_OLLAMA`. Branchement : voir `FUSION.md`.

| Situation | Ce que renvoie l'outil |
|---|---|
| « lot de 3 000 m² près d'un port, le moins cher » | `rechercher_zones(surface_min=3000, commodite="port")` : zones à moins de 30 km d'un port (`rayon_km`), triées par distance puis prix, avec `proximite` |
| aucune zone ne répond | `nombre: 0`, `plus_grand_lot_disponible` (piste pour le visiteur), `statut_inconnu` (lots « à confirmer ») |
| question de texte sans source sûre | `verdict: "hors_sujet"` ou `"incertain"` et une `consigne` pour l'agent |
| règles d'une zone sans cahier des charges | `document_manquant: true` |

Commodités : `com_id` d'afi.sql donne leur type (vue `dalila.v_commodites`) : aéroport, port, gare,
autoroute, route nationale en **km** ; électricité (kVA/ha), eau (m³/jour/ha), gaz (bar), téléphone
(paires) ; état du GMG et de l'assainissement.

### Quand Dalila ne sait pas : `donnees/signalements.py` et l'admin « Questions à traiter »

Les outils signalent eux-mêmes ce qu'ils ne trouvent pas, avec la question du visiteur
(anonymisée : noms, téléphones, CIN, RNE et e-mails retirés) si P3 entoure sa réponse de
`outils_agent.contexte_question(message, question_fr, lang, session, history)`.

| Type | Quand | Ce que fait l'agent de l'AFI |
|---|---|---|
| `information_absente` | question sur l'AFI sans passage assez proche | ajoute une connaissance ou un synonyme |
| `document_manquant` | règles d'une zone dont on n'a pas le PDF | ajoute le cahier des charges |
| `demande_non_satisfaite` | la donnée existe mais la réponse est « aucun » | rien à corriger : besoin à remonter à l'AFI |
| `incompris` | « ma fhemtch », question reposée presque à l'identique | réponse plus claire, synonyme |
| `avis_negatif` | avis « pas utile » (à appeler par P3 / P4) | relit la réponse |
| `hors_perimetre` | maths, météo, football… | rien : compté à part, jamais en alerte |

Les questions proches (même type, même zone, similarité ≥ 0,80) forment un **groupe**. Un groupe passe en
**alerte** quand 2 visiteurs distincts l'ont posé (`signalements.seuil_personnes`). Dans l'admin :
carte « Questions à traiter » au Pilotage, puis pour chaque groupe : ajouter une connaissance
(réindexée seule), ajouter un synonyme, ouvrir la page du PDF à corriger, **rejouer les questions**,
marquer résolu (les questions deviennent des tests de non-régression, `dalila.tests_regression`).
Option : `signalements.webhook` (URL Teams, Discord ou Slack) prévenue à chaque alerte.

Le verdict vient de la similarité du meilleur passage : mesuré sur la base, les questions AFI sont
au-dessus de 0,566 et les questions hors sujet en dessous de 0,532 ; seuils `seuil_pertinent: 0.57`,
`seuil_hors_sujet: 0.50`, à régler avec les questions de P1 et du jury.

### Vitesse

`donnees.recherche.prechauffer()` au démarrage de l'API charge le modèle et ouvre la connexion :
sans lui, la 1re question attend environ 80 s ; ensuite une recherche prend 0,2 s (connexion réutilisée,
`connexion_lecture()`). Le reranker reste en mode `auto` (GPU seulement).

### Brancher les autres couches

**P1 (langue)** → P2 : P1 transforme le message (darija, arabizi, arabe, anglais…) en `question_fr`,
en gardant tels quels les noms de zones, les codes et les chiffres. P3 passe `question_fr` **et** le
message d'origine à `rechercher_documents`.

**P3 (agent)** → P2 : sur la branche `p3-agent`, `agent/outils.py` lit encore des CSV (`donnees/csv/*.csv`).
Pour passer sur la base, chaque outil devient une requête sur les vues :

| Outil P3 | À lire dans P2 |
|---|---|
| `rechercher_zones(gouvernorat, surface_min, prix_max, dev_regional, commodite)` | `v_zones` (`WHERE visible_carte`), `commodites`, `services_proximite` ; `surface_min` : `plus_grand_lot_disponible_m2 >= …` |
| `lister_lots(zone_id, …)` | `v_lots WHERE code_zone = … AND disponible` |
| `details_zone(zone_id)` | `v_zones`, `commodites`, `services_proximite`, `regles_zone(code_zone)` |
| `service_afi(nom)`, `contact_afi()` | `connaissances`, ou `rechercher_documents(…, origines=["connaissance"])` |
| *(nouveau)* questions sur les règles, les démarches, les avantages | `rechercher_documents(question_fr, question_originale, code_zone)` |

Trois points à corriger côté P3, sinon l'agent se trompe :
1. **Disponibilité.** `lots.etats_disponibles` (filtre sur `LOT_ETAT`) est faux : `LOT_ETAT` n'est pas la
   disponibilité, et une liste vide laisse passer tous les lots. Utiliser `v_lots.disponible`
   (= `LOT_ETAPE` 1, vérifié lot par lot sur 13 zones avec les réponses du chatbot AFI). Si
   `statut_inconnu`, répondre « à confirmer auprès de l'AFI ».
2. **Zones cachées.** Filtrer `visible_carte = true` pour lister ou compter : les 135 zones cachées
   recoupent les visibles (« Gabes III » est dans « Gabes I & II & III »).
3. **Gouvernorats.** La table `dalila.gouvernorats` remplace le dictionnaire écrit dans `outils.py`.

`config.yaml` : la branche `p3-agent` a encore `base` en MySQL (port 3306) et `chemins.ocr: donnees/ocr`.
Au moment de fusionner, garder les sections `base`, `chemins`, `ocr`, `recherche` et `admin` de `p2`.

**P4 (widget)** : rien à lire directement. Les liens `[[PDF:url:libellé]]` que l'agent envoie viennent de
`url` / `url_publique` / `cahier_charges_url` : ce sont les adresses publiques de www.afi.nat.tn, qui s'ouvrent.

### Utiliser l'admin

`uvicorn admin.app:app --port 8001`, puis http://localhost:8001/admin (identifiants `ADMIN_USER` / `ADMIN_PASSWORD` de `.env`).

| Menu | Ce qu'on y fait |
|---|---|
| Pilotage | chiffres clés (pages à vérifier, passages sans vecteur…), actions (réimporter afi.sql, refaire l'index), tâches en cours |
| Recherche | poser une question comme l'agent et voir les passages renvoyés |
| PDF & OCR | ajouter ou remplacer un PDF ; ouvrir une page : image à gauche, texte à droite ; corriger, valider, refaire l'OCR |
| Zones, Lots, Codes, Commodités, Services | modifier les données AFI ; une ligne modifiée est **verrouillée** (un nouvel import d'afi.sql ne l'écrase pas) |
| FAQ, Pages web, Règles, Passages | relire et corriger les textes ; valider les règles d'une zone |
| Journal | qui a changé quoi (avant / après) |

Toute modification relance seule la mise à jour de l'index (seuls les passages changés sont recalculés).
L'OCR lancé depuis l'admin tourne sur le PC (environ 1 à 2 min par page) : pratique pour quelques pages ;
pour un gros lot, passer par Kaggle (voir plus bas).

## Reconstruire tout depuis zéro (une fois)

```powershell
# 0. Docker Desktop lancé, puis à la racine du dépôt :
copy .env.example .env
docker compose up -d                         # Postgres + pgvector sur le port 5432

# 1. Python (3.11 conseillé ; 3.12+ marche pour tout sauf l'OCR)
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r donnees/requirements.txt

# 2. Données sources (jamais dans Git)
mkdir donnees\source, donnees\pdf\cahier_charges
copy <chemin>\afi.sql donnees\source\
copy <chemin>\cahier_charges\*.pdf donnees\pdf\cahier_charges\

# 3. Tout construire (sauf l'OCR)
python -m donnees.pipeline tout
```

Fini quand `python -m donnees.pipeline verifier` montre 185 zones, 6579 lots, 0 colonne promoteur,
et `pytest tests/test_donnees.py` passe.

## OCR des cahiers des charges (60 PDF, 2 135 pages scannées)

Moteur : **PaddleOCR 3 / PP-StructureV3** (mise en page + tableaux en Markdown, français et arabe).

```powershell
# Sur le PC GPU (Python 3.11) : voir donnees/requirements-ocr.txt pour installer PaddlePaddle
pip install -r donnees/requirements-ocr.txt

# A. D'abord le test sur 10 pages (~30 min) → mesures/ocr_benchmark.md
python -m donnees.ocr.ocr_pdf benchmark --pages 10
#    lire mesures/ocr_benchmark/<moteur>/*.md à côté des pages, puis choisir ocr.moteur dans config.yaml

# B1. Si le PC GPU a accès à la base :
python -m donnees.ocr.ocr_pdf base --tous
# B2. Sinon : OCR du dossier, copier donnees/sortie_ocr/ sur le PC de la base, puis y charger
python -m donnees.ocr.ocr_pdf dossier donnees/pdf
python -m donnees.ocr.ocr_pdf charger

# C. Ensuite, sur le PC de la base :
python -m donnees.pipeline apres-ocr
```

On peut couper et relancer à tout moment : une page déjà faite n'est pas refaite (cache JSON par page,
identifié par l'empreinte du PDF, donc valable d'un PC à l'autre).

Une page avec une confiance < `ocr.seuil_confiance` (0,85) passe en **à vérifier** : l'admin l'affiche
à côté de son image pour la corriger.

## OCR et vecteurs sur le GPU de Kaggle (ce qui a été fait le 27/11)

Deux passages : les 23 PDF fournis (876 pages, ~30 min), puis les 37 cahiers récupérés sur
www.afi.nat.tn (1 259 pages, confiance moyenne 0,939) avec `preparer_kaggle.py --nouveaux`.
Le compte Kaggle utilisé vient de `KAGGLE_USERNAME` (`.env`).

Le PC (8 Go, pas de GPU utile) mettait 60 s par page et ne pouvait pas charger PP-StructureV3.
Tout le calcul lourd a donc tourné sur Kaggle (dataset privé, GPU T4) :

```powershell
python donnees/ocr/kaggle/preparer_kaggle.py --nouveaux          # PDF sans OCR + code -> dataset privé dalila-ocr
# notebook donnees/ocr/kaggle/ocr_kaggle.ipynb (venv uv, PP-StructureV3) : 876 pages en ~30 min
powershell -ExecutionPolicy Bypass -File donnees\ocr\kaggle\finir_kaggle.ps1   # attend, télécharge, charge la base
python -m donnees.vecteurs_kaggle exporter                        # passages -> dataset privé dalila-passages
# notebook donnees/ocr/kaggle/embed_kaggle.ipynb (dalila-embed-gpu) : vecteurs bge-m3 en 3 min
python -m donnees.vecteurs_kaggle importer donnees/sortie_ocr/kaggle/embed_output/vecteurs.npz
```

## Partager la base avec l'équipe (sans refaire OCR ni vecteurs)

```powershell
powershell -ExecutionPolicy Bypass -File donnees\partager_base.ps1 exporter   # -> donnees\base\dalila_base.dump (28 Mo)
git add donnees/base/dalila_base.dump ; git commit -m "base : …" ; git push   # dépôt privé
# chez le coéquipier : git pull, docker compose up -d, puis
powershell -ExecutionPolicy Bypass -File donnees\partager_base.ps1 importer
```
Le fichier ne contient que le schéma `dalila` (aucun nom de promoteur). Il va dans le dépôt
**privé** ; ne jamais le publier ailleurs (données de l'AFI).

## Audit des données

`python mesures/audit_donnees.py` → `mesures/audit_donnees.md` : 23 contrôles contre `afi.sql`
(nombres et valeurs des zones et des lots identiques, aucun nom de promoteur ni colonne promoteur,
disponibilités = chiffres du chatbot AFI, toutes les pages en base, vecteurs valides, aucune balise
HTML ni passage vide, chaque règle retrouvée mot pour mot dans sa page, chaque lien PDF qui s'ouvre).
À relancer après tout import ou grosse correction.

## Règles par zone (B1)

`python -m donnees.regles` extrait des pages OCR les phrases exactes sur le COS, le CUF, la hauteur,
les retraits, les clôtures, la superficie minimale, les espaces verts, le stationnement et les
activités autorisées / interdites, avec la page et le contexte (sous-zone › article).
L'agent les lit avec `donnees.recherche.regles_zone(code_zone)` ; l'admin permet de les valider.

## Qualité

`python mesures/eval_recherche.py` → `mesures/eval_recherche.md` : 20 questions (fr, darija, arabe,
anglais, allemand ; 8 reformulées sans les mots du document), avec et sans reranker.

| Mode | Bonne source dans les 5 premiers | En 1re position | MRR | Temps sur un PC sans GPU |
|---|---|---|---|---|
| Fusion RRF seule | 19/20 | 17/20 | 0,870 | < 1 s |
| RRF + bge-reranker-v2-m3 | 20/20 | 19/20 | 0,975 | 11-19 s (moins d'1 s sur GPU) |

D'où `recherche.reranker_actif: auto` dans `config.yaml` : le reranker s'active seul s'il y a un GPU.

PP-StructureV3 écrit les tableaux en HTML (`<table><tr><td>…`) et laisse des balises d'images :
`decoupage.html_vers_markdown` les convertit en tableaux Markdown avant le découpage (aucune balise
ne reste dans les passages ni dans les règles). `python -m donnees.pipeline verifier` résume l'état
de la base dans `mesures/donnees_etat.md`.

## Pour P3 (agent)

```python
from donnees.recherche import rechercher_documents

passages = rechercher_documents(
    question_fr="activités autorisées dans la zone El Krib",   # fournie par P1 (normaliseur)
    question_originale="chnowa najem na3mel fi el krib",       # message d'origine
    code_zone=931803,                                          # optionnel
)
# → [{"texte": original (fait foi pour les chiffres), "texte_fr", "citation": "… (p. 4)",
#     "url", "origine", "code_zone", "page_debut", "score"}, …]
```

En SQL, l'agent lit **seulement** les vues :

| Vue | Contenu |
|---|---|
| `dalila.v_zones` | zone, gouvernorat, superficie, prix/m², nb de lots, nb de lots disponibles, lien du cahier des charges |
| `dalila.v_lots` | lot, zone, superficie, état, étape, `disponible`, `statut_inconnu` |

`disponible` est vrai quand l'**étape** du lot (`LOT_ETAPE`) est un code confirmé disponible dans
`dalila.codes` (admin → Codes). Sens des étapes : 0 non précisé, 1 disponible, 2 réservé, 3 attribué,
4 mis aux enchères, 5 non disponible. Ce sens a été **déduit des réponses du chatbot actuel de l'AFI**
(`afi.chatbot_logs`, ex. « Lots cessibles : 53 (26 attribué, 5 réservé, 19 disponible, 1 non disponible,
2 non précisé) » pour Jendouba) et vérifié au lot près sur 13 zones (test `test_disponibles_comme_le_chatbot_afi`).
`LOT_ETAT` n'est pas la disponibilité ; un nom de promoteur non plus (des lots disponibles en ont un).
Pour lister des zones, filtrer `visible_carte` : les zones cachées recoupent les visibles.

## Choix qui rendent Dalila fiable

- **Aucun nom de promoteur** dans le schéma `dalila` : la colonne n'est jamais copiée (le test le vérifie).
- **L'original fait foi** : la traduction française sert à chercher, mais les chiffres et les citations
  viennent du texte d'origine. Si les nombres diffèrent entre l'original et la traduction, le passage est signalé.
- **Recherche hybride** : vecteurs (question FR) + mots-clés Postgres (codes, noms propres) + vecteurs de la question
  d'origine (rattrape une traduction ratée), fusionnés par RRF.
- **Ré-indexation incrémentale** : seul un passage dont le texte change perd son vecteur.
- **Modifications manuelles protégées** : une ligne modifiée dans l'admin est verrouillée ; réimporter afi.sql ne l'écrase plus.

## Questions ouvertes (à poser aux organisateurs)

1. ~~Sens de `LOT_ETAPE`~~ : déduit (voir plus haut). Reste à confirmer l'étape 4 : « mis aux enchères » pour
   la zone 930303, mais comptée « non disponible » pour la zone 930301. Le sens de `LOT_ETAT` reste inconnu (inutile pour l'agent).
2. Sens de `zone_type` (0, 1, 2) : aménagée / en cours / programmée ?
3. Les gouvernorats (`gouv_id` 1–24) sont déduits des noms des zones : à confirmer
   (ex. la zone « Metlaoui » est rangée sous le n° 22, Tataouine).
4. ~~URL publique des PDF~~ : réglé. Les cahiers des charges sont publiés sur www.afi.nat.tn (rubrique
   Documents) ; `donnees/sql/sources_pdf.csv` donne l'adresse de 58 d'entre eux, mise dans
   `documents.url_publique` et `chunks.url` (`donnees/sources_pdf.py`).
5. Documents manquants : 3 cahiers (Mghira 02, Mghira 03, Oum Laadham : la page du site renvoie vers
   le PDF de Sidi Ali Elhattab) et les 45 plans de lotissement ne sont pas publiés. Ils restent
   « PDF non fourni » dans l'admin, qui permet de les ajouter.
