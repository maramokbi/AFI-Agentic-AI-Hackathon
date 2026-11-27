# Contrats de fichiers — Dalila (Hackathon Agentic AFI)

> **STATUT : BROUILLON.** Le PDF du plan d'équipe (section « Contrats de fichiers »)
> n'était pas disponible au moment de la rédaction. Ce fichier a été reconstruit à partir de :
> - **[CDC]** le cahier des charges officiel AFI (flux « POST /carte/chatbot », « Langues à couvrir ») ;
> - **[P3]** les consignes de la fiche P3 · Agent.
>
> Les lignes marquées **À CONFIRMER** ne viennent d'aucune source : elles doivent être
> validées par l'équipe avant que quelqu'un s'appuie dessus.

## 1. Dossiers du dépôt

| Dossier | Contenu | Responsable |
|---|---|---|
| `langue/` | Détection de langue, dialectes, voix | À CONFIRMER |
| `donnees/` | Données AFI : `csv/`, `ocr/`, `index/` (jamais dans Git) | À CONFIRMER |
| `agent/` | API et outils de l'agent | P3 |
| `produit/` | Widget et interface | À CONFIRMER |
| `apprentissage/` | Apprentissage automatique des questions | À CONFIRMER |
| `tests/` | Tests pytest | tous |
| `mesures/` | Tableau de mesures | À CONFIRMER |

## 2. API de conversation — `POST /carte/chatbot` [CDC]

Service : `agent/api.py`, lancé par `uvicorn agent.api:app --port 8000`.

### Demande (entrée)

| Champ | Type | Règle |
|---|---|---|
| `message` | texte | 500 caractères au plus |
| `history` | liste | 20 messages au plus, chacun `{ "role": ..., "content": ... }` |
| `lang` | texte | un des 8 codes de la section 4 |
| `contexte` | objet | page, zone et lot affichés, favoris |

### Réponse (sortie)

| Champ | Type | Contenu |
|---|---|---|
| `message` | texte | réponse, avec les balises de la section 3 |
| `log_id` | entier | numéro de journal |
| `source` | texte | origine de la réponse |
| `action` | objet ou vide | ouverture d'une zone |
| `lang` | texte | langue de la réponse [P3] |

### Autre route [P3]

- `GET /health` : état du service.
- CORS ouvert pour le widget de P4.

## 3. Balises dans `message` [CDC]

| Balise | Rôle |
|---|---|
| `[[ZONE:id:nom]]` | lien vers une zone |
| `[[LOT:id:nom]]` | lien vers un lot |
| `[[CHOIX:texte]]` | bouton de choix |
| `[[PDF:url:libellé]]` | lien vers un document |

Exemple : `Voici une zone adaptée : [[ZONE:931803:El Krib]]. [[CHOIX:Voir les pièces]]`

## 4. Langues [CDC]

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

## 5. Outils de l'agent — `agent/outils.py` [P3]

Chaque outil renvoie un dictionnaire. **Aucun outil ne renvoie le nom d'un promoteur.**

| Fonction | Paramètres |
|---|---|
| `rechercher_zones` | `gouvernorat, surface_min, prix_max, dev_regional, commodite` |
| `lister_lots` | `zone_id, surface_min, surface_max` |
| `details_zone` | `zone_id` |
| `service_afi` | `nom` |
| `contact_afi` | aucun |

## 6. Fichiers échangés entre membres

Les données ne passent plus par des CSV ni par FAISS : tout est dans **PostgreSQL + pgvector**
(`docker compose up -d`, détails dans `donnees/README.md`).

| Élément | Produit par | Lu par | Format |
|---|---|---|---|
| vue `dalila.v_zones` | P2 | P3 (`agent/outils.py`) | SQL : code_zone, nom_fr, nom_ar, gouvernorat, superficie, dev_regional, prix_m2, nb_lots, nb_lots_disponibles, cahier_charges_url |
| vue `dalila.v_lots` | P2 | P3 | SQL : lot_id, code_zone, numero, superficie_m2, etat, etape, disponible, statut_inconnu |
| tables `dalila.connaissances`, `dalila.commodites`, `dalila.services_proximite` | P2 | P3 | SQL |
| `donnees.recherche.rechercher_documents(question_fr, question_originale, code_zone)` | P2 | P3 | liste de passages `{texte, texte_fr, citation, url, origine, code_zone, page_debut, score}` |
| `donnees.recherche.regles_zone(code_zone, regles=None)` | P2 | P3 | règles du cahier des charges : `{regle, valeur (phrase exacte), extrait, page, valide, nom_original, url_publique}` ; regle ∈ cos, cuf, hauteur_max, retrait, superficie_min, espaces_verts, stationnement, activites_autorisees, activites_interdites |
| `question_fr` | P1 (normaliseur) | P2 (recherche) | question traduite en français, noms de zones, codes et chiffres gardés tels quels |
| `donnees/sortie_ocr/` (JSON par page) | P2 (PC GPU) | P2 (`ocr_pdf charger`) | voir `donnees/ocr/ocr_pdf.py` |
| `config.yaml` | P3 | tous | YAML |

Règles pour l'agent : aucun nom de promoteur n'existe dans le schéma `dalila`. Un lot n'est
« disponible » que si `disponible = true` (étape du lot = 1) ; si `statut_inconnu` (étape 0, « non précisé »),
répondre « à confirmer auprès de l'AFI ». Pour lister ou compter des zones, filtrer `visible_carte = true` :
les zones cachées (135) recoupent des zones visibles (ex. « Gabes III » est inclus dans « Gabes I & II & III »),
on compterait des lots deux fois. C'est ce que fait le chatbot actuel de l'AFI.
Les chiffres se citent depuis `texte` (l'original), jamais depuis `texte_fr`.

## 7. Règles communes

- Jamais de `afi.sql`, de PDF, de mot de passe ni de nom de promoteur dans Git.
- Les mots de passe vont dans `.env` (exclu par `.gitignore`).
- Tout chiffre, prix ou disponibilité vient des données de l'AFI : l'agent n'invente rien. [CDC]
