# Contrats de fichiers

Copie de la section « Contrats de fichiers » du document
« Plan de tâches — ce soir et jusqu'à la démo », mise à jour par P2 le 27/11 : les CSV sont
remplacés par la base PostgreSQL + pgvector (voir `donnees/README.md`).

Ces formats ne changent plus sans prévenir le groupe. Ce sont les seuls points de contact entre les pistes.

| Fichier ou fonction | Produit par | Utilisé par |
|---|---|---|
| `POST /carte/chatbot` (API, port 8000) | P3 | P4 (widget), tous pour les tests |
| `donnees/outils_agent.py` : `rechercher_zones`, `lister_lots`, `details_zone`, `service_afi`, `contact_afi` (mêmes noms et clés que les anciens outils CSV) + `rechercher_documents`, `regles_zone`, `OUTILS_OLLAMA`, `contexte_question` | P2 | P3 (outils de l'agent) |
| vues SQL `dalila.v_zones`, `dalila.v_lots` (base : `docker compose up -d`, puis `donnees/partager_base.ps1 importer`) | P2 | P3 (requête directe si besoin) |
| `rechercher(q, k)` → morceaux + source + `verdict` | P2 | P3 (FAQ, mode dégradé), P4 (apprentissage) |
| `donnees.signalements.signaler(...)` → « Questions à traiter » dans l'admin | P2 | P3 (avis, visiteur perdu), P4 (apprentissage) |
| `donnees.recherche.prechauffer()`, à appeler au démarrage de l'API | P2 | P3 |
| Admin : `uvicorn admin.app:app --port 8001` | P2 | agent de l'AFI |
| `langue/lexique.csv` | P1 | P2 (synonymes et ontologie : `python -m donnees.synonymes`), P4 (apprentissage) |
| `normaliser(texte)` | P1 | P3 (entrée de l'agent) |
| `rediger(message_fr, lang, ecriture)` | P1 | P3 (sortie de l'agent) |
| `tests/questions.jsonl` | P1 | Tous |
| `/stt` et `/tts` (API voix, port 8002) | P4 | P4 (widget), P3 (intégration) |

## Formats de référence

```
// POST /carte/chatbot
{"message": "n7eb 9at3a 3000 m2 f Sfax", "history": [], "lang": "tn",
"contexte": {"zone_id": null}}
→ {"message": "... [[ZONE:931803:El Krib]] ... [[CHOIX:Voir les pièces]]",
"log_id": 1, "source": "sql", "action": null}

// normaliser(texte)
{"lang": "tn", "ecriture": "arabizi", "question_fr": "Je veux un lot de 3000
m² à Sfax", "concepts": ["Lot", "Lieu:Sfax"]}

// tests/questions.jsonl (une ligne par question)
{"id": "tn-01", "lang": "tn", "question": "n7eb 9at3a f Sfax", "intention":
"chercher_lot", "attendu": {"gouvernorat": "Sfax"}}

// langue/lexique.csv
forme,ecriture,dialecte,concept
9at3a,arabizi,tn,Lot

// donnees.outils_agent.rechercher_zones(gouvernorat="Sfax", surface_min=3000)
{"ok": true, "nombre": 0, "zones": [],
 "plus_grand_lot_disponible": {"code_zone": 931011, "zone_libelle_francais": "MENZEL CHEKIR", "superficie_m2": 2909},
 "statut_inconnu": 15}

// donnees.outils_agent.rechercher_documents("hauteur maximale des constructions", code_zone=932119)
{"ok": true, "verdict": "pertinent", "confiance": 0.77,
 "passages": [{"texte": "...", "source": "CC-Ras-El-Marj-2022_compressed.pdf — Article 10 ... (p. 39)",
               "url_page": "https://www.afi.nat.tn/.../CC-Ras-El-Marj-2022_compressed.pdf#page=39", "page": 39,
               "origine": "cahier_charges", "code_zone": 932119}]}
// verdict hors_sujet → "consigne" : dire que l'information manque et donner le contact de l'AFI
```

## Règles sur les données (P2)

- Aucun nom de promoteur n'existe dans le schéma `dalila` (contrôlé par `mesures/audit_donnees.py`).
- Un lot est « disponible » seulement si son étape (`LOT_ETAPE`) vaut 1 : sens déduit des réponses du
  chatbot actuel de l'AFI et vérifié sur 13 zones. `LOT_ETAT` n'est pas la disponibilité. Étape 0
  (« non précisé ») : répondre « à confirmer auprès de l'AFI ».
- Lister ou compter des zones : seulement `visible_carte` (les zones cachées recoupent les visibles).
- Les chiffres se citent depuis `texte` (l'original), jamais depuis `texte_fr`. Lien PDF : `url_page`.
- `config.yaml` : sections `base`, `chemins`, `ocr`, `recherche`, `signalements`, `admin` tenues par P2 ;
  `modele` et `api` par P3.

## Ports

| Service | Commande | Port |
|---|---|---|
| Agent + page carte (P3, P4 `site`) | `uvicorn produit.site_local.serveur:app --port 8000` | 8000 |
| Admin des données (P2) | `uvicorn admin.app:app --port 8001` | 8001 |
| Voix STT / TTS (P4 `p4-produit`) | `uvicorn produit.api:app --port 8002` | 8002 |
| PostgreSQL + pgvector (Docker) | `docker compose up -d` | 5432 |
| Ollama (LLM) | `ollama serve` | 11434 |

## Annexe : API, balises et langues [cahier des charges]

### API de conversation — `POST /carte/chatbot` [CDC]

Service : `agent/api.py`, lancé par `uvicorn agent.api:app --port 8000`.

#### Demande (entrée)

| Champ | Type | Règle |
|---|---|---|
| `message` | texte | 500 caractères au plus |
| `history` | liste | 20 messages au plus, chacun `{ "role": ..., "content": ... }` |
| `lang` | texte | un des 8 codes de la section 4 |
| `contexte` | objet | page, zone et lot affichés, favoris |

#### Réponse (sortie)

| Champ | Type | Contenu |
|---|---|---|
| `message` | texte | réponse, avec les balises de la section 3 |
| `log_id` | entier | numéro de journal |
| `source` | texte | origine de la réponse |
| `action` | objet ou vide | ouverture d'une zone |
| `lang` | texte | langue de la réponse [P3] |

#### Autre route [P3]

- `GET /health` : état du service.
- CORS ouvert pour le widget de P4.

### Balises dans `message` [CDC]

| Balise | Rôle |
|---|---|
| `[[ZONE:id:nom]]` | lien vers une zone |
| `[[LOT:id:nom]]` | lien vers un lot |
| `[[CHOIX:texte]]` | bouton de choix |
| `[[PDF:url:libellé]]` | lien vers un document |

Exemple : `Voici une zone adaptée : [[ZONE:931803:El Krib]]. [[CHOIX:Voir les pièces]]`

### Langues [CDC]

| Langue | `lang` | Voix |
|---|---|---|
| Tunisien (prioritaire) | `tn` | ar-TN |
| Français | `fr` | fr-FR |
| Anglais | `en` | en-US |
| Arabe standard | `ar` | ar-SA |
| Algérien | `dz` | ar-DZ |
| Libyen | `ly` | ar-LY |
| Allemand | `de` | de-DE |
| Turc | `tr` | tr-TR |

### Outils de l'agent

Chaque outil renvoie un dictionnaire. **Aucun outil ne renvoie le nom d'un promoteur.**

| Fonction | Paramètres |
|---|---|
| `rechercher_zones` | `gouvernorat, surface_min, prix_max, dev_regional, commodite` |
| `lister_lots` | `zone_id, surface_min, surface_max` |
| `details_zone` | `zone_id` |
| `service_afi` | `nom` |
| `contact_afi` | aucun |

