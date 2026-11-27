# Rassembler les branches avant la démo

Guide testé le 27/11 : les 5 branches ont été fusionnées à blanc dans une copie locale,
et **les 71 tests de toutes les branches passent ensemble** (P1 + P2 + P3).

## 1. L'ordre

On crée une branche `integration` depuis `main` et on y fusionne les branches dans l'ordre des
dépendances, en lançant les tests après chaque fusion. Quand la démo tourne de bout en bout,
`integration` part dans `main`.

```powershell
git fetch origin
git checkout -b integration origin/p2            # p2 = main + la base, la recherche et l'admin
git merge origin/p1-langue                       # aucun conflit
git merge origin/p3-agent                        # conflits : config.yaml, contracts.md
git checkout --ours config.yaml contracts.md ; git add config.yaml contracts.md ; git commit --no-edit
git merge origin/site                            # aucun conflit (contient déjà les commits de p3-agent)
git merge origin/p4-produit                      # conflit : .gitignore
git checkout --ours .gitignore ; git add .gitignore ; git commit --no-edit
python -m pytest                                 # 71 tests
git push -u origin integration
```

`--ours` garde la version de `p2`, déjà réconciliée avec les autres :

| Fichier | Ce que la version de p2 contient |
|---|---|
| `config.yaml` | `modele` et `api` de P3 inchangés ; `base` PostgreSQL au lieu de MySQL ; `lots.etats_disponibles` retiré (la disponibilité est calculée par la base) ; sections `ocr`, `recherche`, `signalements`, `admin` de P2 |
| `contracts.md` | le tableau d'équipe de P3, avec les lignes de P2 mises à jour (outils sur la base au lieu des CSV), les formats, les règles sur les données et les ports |
| `.gitignore` | l'union des deux, **sans** la ligne `donnees/ocr/` de p4-produit : ce dossier contient le code de l'OCR, il ne doit pas être ignoré |

## 2. Brancher l'agent sur la base (P3)

Vérifié dans la copie d'essai avec la boucle et les gabarits de P3 : zones de Jendouba, lots d'El Krib,
fiche d'El Krib, service d'hypothèque, et le mode dégradé quand Ollama est arrêté. Trois changements :

**`agent/agent.py`**

```python
# avant : from agent import outils
from donnees import outils_agent as outils           # mêmes noms, mêmes clés, sur la base

OUTILS = [ ... les 5 outils actuels ... ] + outils.OUTILS_OLLAMA   # + rechercher_documents, regles_zone
FONCTIONS = outils.OUTILS                             # le dictionnaire des 7 outils

# mode dégradé : supprimer _FAQ_FACTICE et la fonction rechercher(), puis
from donnees.recherche import rechercher              # vraie FAQ, cahiers et pages web
```

**`agent/api.py`**

```python
from donnees import outils_agent
from donnees.recherche import prechauffer

@app.on_event("startup")
def demarrage():
    prechauffer()                                     # sinon la 1re question attend ~80 s (BNF2 : 35 s)

# dans chatbot(), autour de agent.repondre(...) :
with outils_agent.contexte_question(demande.message, compris["question_fr"], lang,
                                    demande.contexte.get("session_id"),
                                    [h.model_dump() for h in demande.history]):
    resultat = agent.repondre(compris["question_fr"], [...])
```

**Tests de P3** (`tests/test_outils.py`, `tests/test_agent.py`) : ils lisent `tests/csv` à travers
`agent.outils`. Les garder tels quels pour l'ancien module, et ajouter un test sur la base
(exemples : `tests/test_donnees.py::test_outils_agent_compatibles_p3`).

Consignes à ajouter au prompt de l'agent :
- si `rechercher_documents` renvoie `verdict = "hors_sujet"`, ne rien inventer : dire que l'information
  manque et donner le contact de l'AFI (`contact_afi`) ; suivre le champ `consigne` ;
- si `rechercher_zones` renvoie 0 zone, proposer `plus_grand_lot_disponible` et rappeler `statut_inconnu`
  (lots dont l'étape n'est pas précisée : « à confirmer auprès de l'AFI ») ;
- citer les PDF avec `[[PDF:url_page:libellé]]`, qui ouvre le document à la bonne page.

## 3. Ports

| Service | Port |
|---|---|
| Agent + page carte (`uvicorn produit.site_local.serveur:app`) | 8000 |
| Admin des données (`uvicorn admin.app:app`) | 8001 |
| Voix STT / TTS (`uvicorn produit.api:app`) : **à déplacer**, `produit/api.py` appelle aujourd'hui le TTS sur 8001 | 8002 |
| PostgreSQL + pgvector (`docker compose up -d`) | 5432 |
| Ollama | 11434 |

## 4. Points à corriger par chaque piste

- **P1** : `tests/questions.jsonl`, question tn-01, attend « 23 lots libres » (hypothèse `ETAT=1`).
  La vraie réponse est 0 lot de 3 000 m² disponible dans les zones visibles de Sfax ; le plus grand fait
  2 909 m² à Menzel Chekir. Après la fusion, `python -m donnees.synonymes` charge le lexique dans la recherche.
- **P3** : la section 2 ; le `contexte` (zone affichée) est reçu par l'API mais pas encore utilisé.
- **P4** : le widget voix de `p4-produit` répond une phrase fixe ; le brancher sur `POST /carte/chatbot`,
  puis brancher les boutons micro et lecture de la page carte (`site`) sur `/stt` et `/tts`.
  La route `/chatbot/avis` de la page carte n'existe pas : elle peut appeler
  `donnees.signalements.signaler(question, type="avis_negatif", personne=session, details={"commentaire": ...})`.
