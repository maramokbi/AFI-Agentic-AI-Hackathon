# Contrats de fichiers

Copie de la section « Contrats de fichiers » du document
« Plan de tâches — ce soir et jusqu'à la démo ».

Ces formats sont fixés ce soir dans `contracts.md` (tâche T0) et ne changent plus sans
prévenir le groupe. Ce sont les seuls points de contact entre les pistes.

| Fichier ou fonction | Produit par | Utilisé par |
|---|---|---|
| `POST /carte/chatbot` (API) | P3 | P4 (widget), tous pour les tests |
| `donnees/csv/*.csv` | P2 | P3 (outils SQL) |
| `rechercher(q, k)` → morceaux + source | P2 | P3 (FAQ, mode dégradé), P4 (apprentissage) |
| `langue/lexique.csv` | P1 | P2 (ontologie), P4 (apprentissage) |
| `normaliser(texte)` | P1 | P3 (entrée de l'agent) |
| `rediger(message_fr, lang, ecriture)` | P1 | P3 (sortie de l'agent) |
| `tests/questions.jsonl` | P1 | Tous |
| `/stt` et `/tts` | P4 | P4 (widget), P3 (intégration) |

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
```
