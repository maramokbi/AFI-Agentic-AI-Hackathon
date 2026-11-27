# Limites connues et travail restant avant une mise en production

**Données.** Le tableau de l'AFI s'arrête à la signature : l'exécution (ordres de service, décomptes, paiements,
réceptions) est démontrée sur deux marchés SIMULÉS. Les montants estimés TTC ne figurent pas dans le tableau : le
contrôle de l'article 50 utilise alors le montant attribué et le signale. La nature de chaque marché est déduite de
son intitulé arabe (à confirmer). Les dates d'avis de la commission de contrôle ne sont pas renseignées : le délai de
20 jours de l'article 72 ne peut pas être vérifié sur les données réelles.

**Référentiel juridique.** Une seule copie consolidée informative du décret 2014-1039 (legislation-securite.tn) ;
seules les modifications des articles 53 et 77 par le décret 2018-416 y sont annotées. D'autres textes modificatifs
peuvent exister : à vérifier sur le JORT (le JORT prévaut toujours). Deux points relevés dans le texte, à faire
trancher par l'AFI : (1) le cahier des charges attribue à l'article 51 une convocation « trois jours ouvrables avant
l'ouverture » que le texte disponible ne contient pas — règle laissée « à vérifier » et inactive ; (2) quorum de la
commission d'achats : « tous ses membres » (texte français) contre « أغلبية أعضائها » (texte arabe).

**Documents à fournir par l'AFI** (section XIV) : notes de la Direction générale fixant des délais (dont les 15 jours),
manuel de procédures des achats simplifiés, CCAG applicables (sans eux, pas de calcul de pénalités), décisions de
création des commissions et seuils de compétence, calendrier officiel des jours fériés religieux.

**Non réalisé** : calcul des pénalités, veille automatique du portail marchespublics.gov.tn (inaccessible depuis le
poste de développement), connecteur TUNEPS, OCR des notes scannées, export Excel, authentification réelle (le rôle
est choisi dans l'interface pour la démonstration). Les messages du moteur (points à vérifier) sont en français ;
l'interface et les réponses de Rafik sont en français et en arabe.

**Langue.** Le tunisien est compris grâce à un glossaire du domaine ajouté au message et à la recherche
multilingue, mais la rédaction en dialecte par un modèle 7B reste perfectible ; l'arabizi est mieux traité après
reformulation qu'en recherche directe (voir `mesures/eval_recherche.md`).

**Ce que les contrôles ne voient pas.** Le code vérifie les nombres, les dates, les articles cités (existence et
attribution au bon passage) et la langue de la réponse. Il ne détecte pas un nom propre mal traduit : en traduisant
la rédaction arabe initiale de l'article 53, le modèle a une fois nommé l'organisme de façon inexacte (au lieu de la
Haute Instance de la Commande Publique). Les citations restent cliquables pour vérifier le texte exact.

**Avant production** : authentification AFI et habilitations par marché ; validation juridique du référentiel par
l'administrateur juridique ; jeu de tests validé par l'AFI (scénarios de délais, jours ouvrables, suspensions,
prorogations) ; sauvegardes, chiffrement et journalisation centralisée ; GPU ou modèle plus léger sur le serveur.
