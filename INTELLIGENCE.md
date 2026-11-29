# Branche `dalila-intelligence` : comprendre mieux, répondre plus juste, sans changer de modèle

Partie de `integration` (b97e75f). Références : `origin/dalila-ameliorations` (idées de routage des questions de
texte, reprises) et `origin/RAFIK` (garde-fous, glossaire tunisien, liste de mots arabizi, recherche hybride).
Le LLM (qwen2.5:7b), PostgreSQL et pgvector ne changent pas ; aucune étape ajoutée n'appelle le LLM.

## Graphe de décision

```
question ─► normaliser (P1)  langue, écriture, concepts, lieux corrigés (donnees/entites.py)
         ─► règles           service, contact, zone citée, critères, comparaison…     ~0 s   (agent.filets)
         ─► sens             intention bge-m3 sur 138 exemples en 8 langues           ~0,2 s (agent/intentions.py)
         ─► LLM              qwen2.5:7b + outils, seulement si rien n'a décidé         10 à 30 s
         ─► mode dégradé     « je ne sais pas » + contact de l'AFI
puis     ─► garde-fous (agent/garde.py) ─► rediger : tableaux de phrases dans la langue du visiteur
```

`agent/comprehension.py` : contrat **Pydantic** `Comprehension` (langue, lieux, zones, gouvernorats, surface,
commodité, intention, confiance, source de la décision) passé d'une étape à l'autre.

## Mesures (sans Qwen, PC sans carte graphique)

| Mesure | Avant | Après |
|---|---|---|
| 40 questions difficiles : langue de la réponse | 34 / 40 | **38 / 40** |
| 40 questions difficiles : bon outil, bons critères, aucun nombre sans source | 37 / 40 | **40 / 40** |
| 40 questions standard : langue / critères | 39 / 40 · 40 / 40 | 39 / 40 · **40 / 40** (nombres sans source contrôlés en plus) |
| Recherche, 28 questions (dont 8 en dialecte) : trouvées top 5 / 1re position / MRR | 23 · 18 · 0,696 | **25 · 22 · 0,820** |
| Temps de recherche | 0,31 s | 0,33 s |
| Routeur sémantique | | 0,1 à 0,2 s par question |

Détails : `mesures/eval_questions_difficiles.md` (et `_avant.md`), `mesures/eval_reponses.md`, `mesures/eval_recherche.md`.
Aucune question d'évaluation n'est recopiée dans les exemples du routeur (contrôlé).

## Ce qui a été fait, par recommandation

| Recommandation | Choix | Pourquoi |
|---|---|---|
| BGE-M3 pour le sens | **fait** : recherche (déjà là) + routeur d'intentions | bge-m3 est déjà chargé : aucun coût de plus |
| CODA-TUN | **non** : glossaire (`donnees/glossaire.py`), lexique et mots arabizi de RAFIK | modèle non vérifié ici et très lourd pour 16 Go ; à essayer sur une machine avec GPU |
| DSPy + Pydantic | **Pydantic oui, DSPy non** | DSPy optimise des appels au LLM : ici le LLM n'est pas sur le chemin rapide (+10 à 30 s) |
| LangGraph | **graphe de décision en code** (ci-dessus), sans la bibliothèque | un graphe linéaire de 4 étages ; LangGraph ajoute une dépendance sans rien apporter de plus |
| Recherche hybride + RRF | **déjà là** (pgvector + plein texte + RRF) ; ajouts : glossaire, reclassement léger | reranker CrossEncoder : 30 à 50 s sans GPU (mesuré) ; remplacé par un reclassement de 1 ms |
| DSPy sur les consignes | **non** | mêmes raisons ; les consignes ont été raccourcies à la place |
| DeepEval | **non** : `mesures/eval_reponses.py` mesure langue, outil, zone et fidélité | DeepEval juge par un LLM : lent et peu fiable avec qwen2.5:7b ; ici, des contrôles en code |

## Recherche et réponses inspirées de RAFIK (29/11/2026)

Comparaison faite avant de changer quoi que ce soit : commit précédent (fad9ef2) contre version courante, même base,
mêmes 80 questions (`mesures/eval_reponses.py`). La version courante n'était pas moins juste ; ses défauts réels
étaient la traduction des extraits par le modèle (10 à 42 s, puis rejetée) et des extraits mal choisis.

| 80 questions (40 standard + 40 difficiles) | fad9ef2 | avant ce travail | **maintenant** |
|---|---|---|---|
| Standard : langue / critères | 39 · 40 | 37 · 40 | 37 · **40** |
| Difficiles : langue / critères | 38 · 39 | 38 · 35 (dont 4 faux écarts du contrôleur en arabizi) | **39 · 40** |
| Réponses au-delà de 35 s (BNF2) | 3 | 1 | **0** |
| Plus lente, hors 1re question à froid | 42,5 s | 42,4 s | **13,7 s** |
| Recherche, 31 questions : top 5 / 1re / MRR | | 26 · 24 · 0,882 (28 q.) | **29 · 27 · 0,894** |

Repris de RAFIK, avec la mesure :
- **fusion RRF pondérée** (`recherche.poids_rrf`). RAFIK pèse son plein texte à 0,1 ; chez Dalila la mesure dit
  l'inverse (MRR 0,882 à 1,0 ; 0,762 à 0,1) : documents français + glossaire → le plein texte reste à poids plein ;
- **article cité par son numéro** (« article 12 », « الفصل ١٢ ») : liste de plus, bonus 2 ;
- **un résultat par article** : les morceaux d'un même article ne prennent plus plusieurs places ;
- **une seule passe du modèle de vecteurs** pour la question française et la question d'origine ;
- **recherche avant rédaction** : si les règles et le routeur n'ont rien décidé, un passage « pertinent » répond
  sans le LLM ; le LLM n'est appelé qu'ensuite, avec un **budget de 35 s** (aucun tour lancé s'il dépasserait).

Propre à Dalila :
- **le nom de la zone sort du texte comparé** quand la zone filtre déjà (« revendre mon terrain a el krib »
  ressemblait d'abord à la présentation d'El Krib) ;
- **extrait pertinent** : la ligne qui répond, avec le titre de l'article, au lieu des 600 premiers caractères ;
- **sommaires écartés** (96 tables des matières) et **liens passage ↔ zone** (`dalila.chunk_zones`) ;
- **extraits longs non traduits par le modèle** (`redaction.traduire_extraits: false`) : texte original annoncé
  par une phrase dans la langue du visiteur, en 0,1 s au lieu de 15 à 42 s pour rien ; les phrases courtes
  restent traduites (cache) ; à activer sur une machine avec carte graphique ;
- fiche de service trouvée par ses mots-clés (« atestation de main levée ») ; « a » n'est plus un marqueur anglais.

LangGraph : **non**, pour la même raison qu'avant — 1 question sur 80 seulement atteint le LLM ; le routage est
déjà un graphe déterministe en code, la bibliothèque n'enlèverait aucune inférence.

## Fichiers ajoutés ou modifiés

- `donnees/entites.py` : résolveur de lieux (fautes, arabizi, arabe). `donnees/glossaire.py` : glossaire du domaine.
- `agent/intentions.py` : routeur sémantique. `agent/comprehension.py` : contrat et routage. `agent/garde.py` : garde-fous.
- `agent/agent.py`, `agent/api.py` : branchements, voie rapide, journal des durées (`agent/chrono.py`).
- `langue/normaliser.py`, `langue/rediger.py`, `langue/*.csv` : compréhension et phrases dans la langue (à relire : colonne `statut`).
- `mesures/` : 40 questions difficiles, scripts d'évaluation et résultats.

## Limites connues

- Les extraits longs de documents restent dans leur langue d'origine (annoncés dans la langue du visiteur) tant que
  `redaction.traduire_extraits` est à false : 3 des 80 questions d'évaluation sont donc comptées « mauvaise langue ».
- Les traductions des tableaux sont marquées `a_relire` : elles doivent être validées par des locuteurs.
- Le reranker CrossEncoder reste disponible (`recherche.reranker_actif: oui`), utile avec une carte graphique.
- Le routeur sémantique se coupe dans `config.yaml` (`agent.routeur_semantique: false`).
