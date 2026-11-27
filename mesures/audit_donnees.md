# Audit des données Dalila

**23 / 23 contrôles OK.**

| Contrôle | Résultat | Détail |
|---|---|---|
| zones : même nombre que afi.sql | ✅ | 185 zones |
| lots : même nombre que afi.sql | ✅ | 6579 lots |
| zones : prix, superficie et nom identiques à afi.sql | ✅ | 0 écart(s) |
| lots : superficie, étape et zone identiques à afi.sql | ✅ | 0 écart(s) |
| FAQ : 85 connaissances, comme afi.sql | ✅ |  |
| chaque zone a un gouvernorat connu | ✅ | 0 sans gouvernorat |
| aucune colonne promoteur dans dalila | ✅ |  |
| aucun nom de promoteur dans les textes (hors lieux et mots présents dans les sources publiques) | ✅ | 3727 noms cherchés, 23 présents mais tous expliqués par une source publique |
| un lot « disponible » a toujours une étape confirmée disponible | ✅ | 0 lot(s) en défaut |
| lots disponibles = chiffres du chatbot AFI (7 zones) | ✅ |  |
| chaque PDF lu a toutes ses pages en base | ✅ | 60 documents |
| aucune page « faite » sans texte | ✅ | 0 |
| chaque document lu a son PDF sur ce PC | ✅ | 0 manquant(s) |
| aucun passage sans vecteur | ✅ |  |
| vecteurs normalisés (norme 1, 1024 dimensions) | ✅ | 0 hors norme |
| aucune balise HTML dans les passages | ✅ | 0 |
| aucun passage vide ou quasi vide | ✅ | 0 |
| pages citées par les passages : dans le document | ✅ | 0 |
| chaque passage de cahier porte la zone de son document | ✅ | 0 |
| chaque passage de cahier porte le lien de son PDF | ✅ | 0 |
| chaque règle chiffrée est une phrase exacte de sa page | ✅ | 2098 règles, 0 introuvables mot pour mot |
| chaque règle porte la zone de son cahier | ✅ | 0 |
| chaque lien PDF public s'ouvre (HTTP 200) | ✅ | 58 liens, 0 en échec |
