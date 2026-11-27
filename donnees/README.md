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
git checkout p3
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
- Une correction faite dans un admin reste sur ce PC. Pour la partager : `partager_base.ps1 exporter`,
  puis commit de `donnees/base/dalila_base.dump`.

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

## OCR des cahiers des charges (23 PDF, ~870 pages scannées)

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

Le PC (8 Go, pas de GPU utile) mettait 60 s par page et ne pouvait pas charger PP-StructureV3.
Tout le calcul lourd a donc tourné sur Kaggle (dataset privé, GPU T4) :

```powershell
python donnees/ocr/kaggle/preparer_kaggle.py                      # PDF + code -> dataset privé dalila-ocr
# notebook donnees/ocr/kaggle/ocr_kaggle.ipynb (venv uv, PP-StructureV3) : 876 pages en ~30 min
powershell -ExecutionPolicy Bypass -File donnees\ocr\kaggle\finir_kaggle.ps1   # attend, télécharge, charge la base
python -m donnees.vecteurs_kaggle exporter                        # passages -> dataset privé dalila-passages
# notebook dalila-embed-gpu : vecteurs bge-m3 en 3 min
python -m donnees.vecteurs_kaggle importer donnees/sortie_ocr/kaggle/embed_output/vecteurs.npz
```

## Partager la base avec l'équipe (sans refaire OCR ni vecteurs)

```powershell
powershell -ExecutionPolicy Bypass -File donnees\partager_base.ps1 exporter            # -> donnees\sortie_ocr\dalila_base.dump (13 Mo)
# chez le coéquipier : docker compose up -d, puis
powershell -ExecutionPolicy Bypass -File donnees\partager_base.ps1 importer C:\...\dalila_base.dump
```
Le fichier ne contient que le schéma `dalila` (aucun promoteur) ; il s'envoie en privé, jamais dans Git.

## Règles par zone (B1)

`python -m donnees.regles` extrait des pages OCR les phrases exactes sur le COS, le CUF, la hauteur,
les retraits, les clôtures, la superficie minimale, les espaces verts, le stationnement et les
activités autorisées / interdites, avec la page et le contexte (sous-zone › article).
L'agent les lit avec `donnees.recherche.regles_zone(code_zone)` ; l'admin permet de les valider.

## Qualité

`python mesures/eval_recherche.py` : 12/12 questions test (fr, darija, arabe, anglais, allemand)
trouvent la bonne source, toutes en 1re position.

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
