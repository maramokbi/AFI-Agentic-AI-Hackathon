# Évaluation de la recherche (RAG)

Mesure du 27/11/2026 23:51 — corpus : décret 2014-1039 (FR + AR, 196 versions d'articles) et documents simulés. Rang de l'article attendu dans les 5 premiers résultats.

| Langue | Question | Attendu | Hybride (RRF) | Plein texte seul | Vecteurs seuls |
|---|---|---|---|---|---|
| fr | Quel est le délai minimum de publication d'un appel d'offres ? | Art. 53 | ✅ 1 (0.4 s) | ✅ 1 (0.1 s) | ✅ 1 (0.1 s) |
| fr | Dans quel délai la commission de contrôle doit-elle rendre son avis sur le rapport d'évaluation ? | Art. 72 | ✅ 2 (0.3 s) | ❌ (0.1 s) | ✅ 2 (0.0 s) |
| fr | Délai pour soumettre le règlement définitif après la réception définitive | Art. 104 | ✅ 1 (0.1 s) | ✅ 3 (0.1 s) | ✅ 1 (0.0 s) |
| fr | Seuil de la procédure simplifiée pour des travaux | Art. 50 | ✅ 4 (0.1 s) | ✅ 5 (0.1 s) | ✅ 4 (0.0 s) |
| fr | Qui ouvre et évalue les offres dans une procédure simplifiée ? | Art. 51 | ✅ 5 (0.2 s) | ✅ 2 (0.1 s) | ✅ 5 (0.0 s) |
| fr | Combien de membres compte la commission d'ouverture des offres et qui la préside ? | Art. 58 | ✅ 1 (0.2 s) | ✅ 2 (0.1 s) | ✅ 1 (0.0 s) |
| fr | Dans quel délai le comptable public doit-il payer le titulaire du marché ? | Art. 103 | ✅ 1 (0.2 s) | ✅ 2 (0.1 s) | ✅ 1 (0.0 s) |
| fr | Délai de constatation des fournitures livrées et intérêts moratoires | Art. 101 | ✅ 3 (0.1 s) | ✅ 1 (0.1 s) | ✅ 3 (0.0 s) |
| fr | Quand le cautionnement provisoire est-il restitué au titulaire ? | Art. 76 | ✅ 1 (0.1 s) | ✅ 1 (0.1 s) | ✅ 1 (0.0 s) |
| fr | Comment est établie la méthodologie d'évaluation des offres ? | Art. 63, Art. 64 | ✅ 1 (0.2 s) | ✅ 1 (0.1 s) | ✅ 1 (0.0 s) |
| fr | Le conseil d'administration peut-il passer outre l'avis de la commission de contrôle ? | Art. 163 | ✅ 1 (0.2 s) | ✅ 1 (0.1 s) | ✅ 1 (0.0 s) |
| fr | Composition de la commission interne de contrôle des marchés d'une entreprise publique | Art. 161 | ✅ 1 (0.2 s) | ❌ (0.1 s) | ✅ 1 (0.1 s) |
| fr | Date d'entrée en vigueur du décret | Art. 193 | ✅ 1 (0.2 s) | ❌ (0.1 s) | ✅ 1 (0.1 s) |
| ar | ما هو أجل نشر إعلان الدعوة إلى المنافسة ؟ | Art. 53 | ✅ 1 (0.2 s) | ✅ 2 (0.1 s) | ✅ 1 (0.1 s) |
| ar | ما هي مهام لجنة الشراءات الخاصة بالصفقات الخاضعة للإجراءات المبسطة ؟ | Art. 51 | ✅ 1 (0.2 s) | ✅ 1 (0.1 s) | ✅ 1 (0.1 s) |
| ar | في أي أجل يتم عرض الختم النهائي على لجنة مراقبة الصفقات ؟ | Art. 104 | ✅ 1 (0.2 s) | ❌ (0.1 s) | ✅ 1 (0.1 s) |
| tn | قداش من نهار عندها لجنة المراقبة باش تعطي رأيها في تقرير التقييم ؟ | Art. 72 | ❌ (0.2 s) | ❌ (0.1 s) | ❌ (0.1 s) |
| tn | شنوة الآجال بعد القبول النهائي متاع الصفقة ؟ | Art. 104 | ✅ 3 (0.2 s) | ❌ (0.1 s) | ✅ 2 (0.1 s) |
| tn | شكون يحل العروض في الإجراءات المبسطة ؟ | Art. 51 | ✅ 1 (0.2 s) | ✅ 3 (0.1 s) | ✅ 1 (0.1 s) |
| tn | 9addech men nhar 3andha lajnet el mora9ba bech ta3ti ra2yha fel ta9yim ? | Art. 72 | ❌ (0.3 s) | ❌ (0.1 s) | ❌ (0.1 s) |
| tn | kifech el ijra2at el mobassta lel achghal, 9addech el seuil ? | Art. 50 | ❌ (0.2 s) | ❌ (0.1 s) | ❌ (0.1 s) |
| fr | Quels articles le décret 2018-416 a-t-il modifiés concernant TUNEPS ? | Art. 53, Art. 77 | ✅ 1 (0.2 s) | ✅ 2 (0.1 s) | ✅ 1 (0.1 s) |

| Mode | Trouvé (top 5) | En 1re position | MRR |
|---|---|---|---|
| hybride | 19/22 | 14/22 | 0.71 |
| plein_texte | 14/22 | 6/22 | 0.426 |
| vecteurs | 19/22 | 14/22 | 0.717 |

Version temporelle de l'article 53 : dossier de 2016 → **initiale** ; dossier de 2026 → **modifiée 2018-416**.
