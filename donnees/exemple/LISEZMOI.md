# DONNÉES FICTIVES — exemples pour les tests

Ces CSV sont **inventés** (5 lignes chacun). Ils servent uniquement à écrire et tester
`agent/outils.py` en attendant les vrais CSV de P2. **Aucun chiffre ici n'est réel.**

Les noms de colonnes sont ceux de `afi.sql` :

| Fichier | Table d'origine | Remarque |
|---|---|---|
| `zones.csv` | `zones` | colonnes identiques |
| `lots.csv` | `lots` | colonnes utiles ; `LOT_PROMOTEUR` est gardée exprès pour tester qu'elle ne sort jamais |
| `zone_commodites.csv` | `zone_commodites` | colonnes utiles |
| `zone_services.csv` | `zone_services` | colonnes utiles |
| `gouvernorats.csv` | **aucune** | `afi.sql` n'a que `gouv_id` : la correspondance id → nom est À FOURNIR par P2 |
| `services_afi.csv` | **aucune** | fiche de service (conditions, pièces, frais, lieu de dépôt, lien) : À FOURNIR |

Dès qu'un fichier du même nom existe dans `donnees/csv/`, c'est lui qui est lu.
