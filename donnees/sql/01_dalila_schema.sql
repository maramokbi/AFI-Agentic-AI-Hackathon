-- Schéma `dalila` : données propres pour l'agent. Idempotent (peut être relancé).
-- Règles :
--   * aucun nom de promoteur n'est copié ici (seulement « attribué oui/non ») ;
--   * une ligne modifiée dans l'admin passe à verrouille = true et n'est plus écrasée
--     par la reconstruction depuis `afi` (02_dalila_remplir.sql) ;
--   * chaque modification de l'admin est écrite dans dalila.journal (avant/après).

CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS dalila;

-- ---------- Référentiels ----------
CREATE TABLE IF NOT EXISTS dalila.gouvernorats (
    id          integer PRIMARY KEY,
    nom_fr      text NOT NULL,
    nom_ar      text,
    a_verifier  boolean NOT NULL DEFAULT true   -- déduit des noms de zones : à confirmer
);

-- Signification des codes numériques de l'AFI (LOT_ETAT, LOT_ETAPE, zone_type…).
-- `disponible` : NULL = inconnu. L'agent ne dit « disponible » que si c'est true.
CREATE TABLE IF NOT EXISTS dalila.codes (
    champ       text    NOT NULL,     -- lot_etat, lot_etape, lot_nature, lot_valide, zone_type, zone_niveau
    code        integer NOT NULL,
    libelle_fr  text,
    disponible  boolean,
    nb_lignes   integer,
    PRIMARY KEY (champ, code)
);

-- ---------- Zones et lots ----------
CREATE TABLE IF NOT EXISTS dalila.zones (
    code_zone               integer PRIMARY KEY,
    nom_fr                  text,
    nom_ar                  text,
    gouv_id                 integer REFERENCES dalila.gouvernorats(id),
    superficie_totale_m2    integer,
    superficie_amenagee_m2  integer,
    dev_regional            boolean,      -- zone de développement régional (avantages)
    type_code               integer,
    niveau_code             integer,
    direction_regionale     integer,
    prix_m2                 numeric(12,3),  -- NULL si l'AFI n'a pas de prix (0 dans le dump)
    prix_prive              numeric(12,3),
    prix_taux               numeric(6,2),
    annee_creation          text,
    longitude               double precision,
    latitude                double precision,
    visible_carte           boolean,
    assainie                boolean,
    annee_assainissement    text,
    verrouille              boolean NOT NULL DEFAULT false,
    maj                     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS dalila.lots (
    lot_id          integer PRIMARY KEY,
    code_zone       integer,              -- pas de clé étrangère : certains lots ont une zone absente
    numero          text,
    superficie_m2   integer,
    nature_code     integer,
    etat_code       integer,
    etape_code      integer,
    valide_code     integer,
    attribue        boolean,              -- un promoteur est enregistré (son nom reste dans afi)
    main_levee      boolean,
    verrouille      boolean NOT NULL DEFAULT false,
    maj             timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS lots_zone ON dalila.lots (code_zone);

CREATE TABLE IF NOT EXISTS dalila.commodites (
    id          integer PRIMARY KEY,
    code_zone   integer NOT NULL,
    libelle_fr  text,
    libelle_ar  text,
    distance    numeric(10,2),
    unite       text,
    valeur      text,
    verrouille  boolean NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS commodites_zone ON dalila.commodites (code_zone);
-- type de commodité (com_id d'afi.sql) : aeroport, port, gare, autoroute, route (distances en km),
-- electricite, eau, gaz, telephone (capacités), gmg, assainissement (états). NULL = ligne de test à ignorer.
ALTER TABLE dalila.commodites ADD COLUMN IF NOT EXISTS type text;

CREATE TABLE IF NOT EXISTS dalila.services_proximite (
    id           bigint PRIMARY KEY,
    code_zone    integer NOT NULL,
    categorie    text NOT NULL,           -- banque, hôpital, hôtel…
    nom          text,
    latitude     numeric(10,7),
    longitude    numeric(10,7),
    distance_km  numeric(7,2),
    verrouille   boolean NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS services_zone ON dalila.services_proximite (code_zone);

-- ---------- Connaissances (FAQ AFI) et pages web ----------
CREATE TABLE IF NOT EXISTS dalila.connaissances (
    id          bigint PRIMARY KEY,
    question    text NOT NULL,
    reponse     text NOT NULL,
    mots_cles   text,
    lang        text,
    actif       boolean NOT NULL DEFAULT true,
    verrouille  boolean NOT NULL DEFAULT false,
    maj         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS dalila.sources_web (
    id          bigint PRIMARY KEY,
    source      text NOT NULL,            -- tia, sicad, fipa, apii, apia
    url         text NOT NULL UNIQUE,
    titre       text,
    contenu     text,
    actif       boolean NOT NULL DEFAULT true,
    verrouille  boolean NOT NULL DEFAULT false,
    maj         timestamptz NOT NULL DEFAULT now()
);

-- ---------- Documents PDF et OCR ----------
CREATE TABLE IF NOT EXISTS dalila.documents (
    id            serial PRIMARY KEY,
    code_zone     integer,
    type          text NOT NULL DEFAULT 'cahier_charges',   -- cahier_charges, plan_lotissement
    fichier       text NOT NULL UNIQUE,  -- chemin relatif à donnees/pdf
    nom_original  text,
    url_publique  text,                  -- lien pour la balise [[PDF:url:libellé]]
    sha256        text,
    nb_pages      integer,
    langues_ocr   text NOT NULL DEFAULT 'fr',               -- fr, ar ou fr+ar
    statut        text NOT NULL DEFAULT 'nouveau',          -- nouveau, ocr, a_verifier, pret, erreur
    actif         boolean NOT NULL DEFAULT true,
    maj           timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS dalila.pages (
    id             serial PRIMARY KEY,
    document_id    integer NOT NULL REFERENCES dalila.documents(id) ON DELETE CASCADE,
    numero         integer NOT NULL,      -- 1 = première page
    image          text,                  -- PNG relatif à donnees/ocr
    texte_ocr      text,                  -- sortie brute du moteur (Markdown, tableaux inclus)
    texte_corrige  text,                  -- correction manuelle : prioritaire sur texte_ocr
    confiance      real,                  -- moyenne des scores de reconnaissance (0-1)
    langue         text,
    moteur         text,
    statut         text NOT NULL DEFAULT 'a_faire',   -- a_faire, fait, a_verifier, corrige, erreur
    erreur         text,
    maj            timestamptz NOT NULL DEFAULT now(),
    UNIQUE (document_id, numero)
);

-- ---------- Index de recherche (RAG) ----------
-- Un chunk = un passage indexé. `texte` est toujours l'original (source des chiffres).
-- `texte_fr` = traduction française si l'original n'est pas en français.
CREATE TABLE IF NOT EXISTS dalila.chunks (
    id              serial PRIMARY KEY,
    origine         text NOT NULL,        -- cahier_charges, connaissance, source_web, fiche_zone
    origine_id      bigint NOT NULL,      -- documents.id, connaissances.id, sources_web.id, zones.code_zone
    rang            integer NOT NULL DEFAULT 0,
    code_zone       integer,
    page_debut      integer,
    page_fin        integer,
    titre           text,
    texte           text NOT NULL,
    langue          text NOT NULL DEFAULT 'fr',
    texte_fr        text,
    traduction_ok   boolean,              -- false = chiffres différents entre original et traduction
    url             text,
    empreinte       text NOT NULL,        -- sha1 du texte : ré-indexer seulement si ça change
    embedding       vector(1024),         -- vecteur de titre + texte_fr (ou texte)
    embedding_orig  vector(1024),         -- vecteur de l'original, si langue <> fr
    tsv             tsvector GENERATED ALWAYS AS (
                        to_tsvector('french', coalesce(titre, '') || ' ' || coalesce(texte_fr, texte))
                    ) STORED,
    maj             timestamptz NOT NULL DEFAULT now(),
    UNIQUE (origine, origine_id, rang)
);
CREATE INDEX IF NOT EXISTS chunks_embedding ON dalila.chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_embedding_orig ON dalila.chunks USING hnsw (embedding_orig vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_tsv ON dalila.chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS chunks_zone ON dalila.chunks (code_zone);

-- Provenance de chaque passage, remplie par donnees/decoupage.py (completer_provenance) :
--   document_id        documents.id pour un cahier des charges (NULL pour les autres origines,
--                      dont l'identifiant reste origine + origine_id)
--   fichier            nom du PDF d'origine
--   source_officielle  adresse publique du PDF ou de la page web ; libellé de la base sinon
--   extrait_le         date de lecture OCR des pages du passage, de lecture de la page web,
--                      ou de mise à jour de la fiche / de la zone
--   statut_validation  ocr_corrige (relu par un humain), ocr_non_relu, ocr_a_verifier, ocr_erreur ;
--                      sans_ocr pour un texte qui ne vient pas d'un scan
--   confiance_ocr      plus faible confiance OCR des pages du passage (0-1)
ALTER TABLE dalila.chunks ADD COLUMN IF NOT EXISTS document_id integer REFERENCES dalila.documents(id) ON DELETE CASCADE;
ALTER TABLE dalila.chunks ADD COLUMN IF NOT EXISTS fichier text;
ALTER TABLE dalila.chunks ADD COLUMN IF NOT EXISTS source_officielle text;
ALTER TABLE dalila.chunks ADD COLUMN IF NOT EXISTS extrait_le timestamptz;
ALTER TABLE dalila.chunks ADD COLUMN IF NOT EXISTS statut_validation text;
ALTER TABLE dalila.chunks ADD COLUMN IF NOT EXISTS confiance_ocr real;
-- nature : texte, ou sommaire (table des matières : « Article 5 … 12 » en pointillés). Un sommaire
-- cite les titres de tous les articles sans leur contenu : il reste en base mais la recherche l'écarte.
ALTER TABLE dalila.chunks ADD COLUMN IF NOT EXISTS nature text NOT NULL DEFAULT 'texte';
CREATE INDEX IF NOT EXISTS chunks_document ON dalila.chunks (document_id);

-- ---------- Règles extraites des cahiers des charges (tâche B1) ----------
CREATE TABLE IF NOT EXISTS dalila.regles_zone (
    id            serial PRIMARY KEY,
    code_zone     integer NOT NULL,
    document_id   integer REFERENCES dalila.documents(id) ON DELETE CASCADE,
    regle         text NOT NULL,          -- activites_autorisees, activites_interdites, hauteur_max, cos, recul…
    valeur        text NOT NULL,
    page          integer,
    extrait       text,                   -- citation exacte du document
    valide        boolean NOT NULL DEFAULT false,   -- vérifié par un humain dans l'admin
    maj           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS regles_zone_zone ON dalila.regles_zone (code_zone);
CREATE INDEX IF NOT EXISTS regles_zone_document ON dalila.regles_zone (document_id);

-- ---------- Synonymes (élargissent la recherche par mots-clés) ----------
-- « 9at3a », « أرض », « plot » → « lot ». Ajoutés depuis l'admin (questions à traiter) ou le lexique de P1.
CREATE TABLE IF NOT EXISTS dalila.synonymes (
    id        bigserial PRIMARY KEY,
    forme     text NOT NULL,             -- ce que le visiteur écrit
    terme     text NOT NULL,             -- le mot des documents (français)
    concept   text,                      -- famille de l'ontologie : Lot, Lieu, Démarche…
    langue    text,                      -- tn, ar, en, fr…
    origine   text NOT NULL DEFAULT 'admin',   -- admin, lexique_p1
    actif     boolean NOT NULL DEFAULT true,
    cree      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (forme, terme)
);

-- ---------- Questions que Dalila n'a pas su traiter ----------
-- Un GROUPE = un même sujet demandé (questions proches par le sens, même type, même zone).
-- type : information_absente (sujet AFI sans réponse), document_manquant (PDF de la zone absent),
--        demande_non_satisfaite (la donnée existe mais la réponse est « aucun » : besoin pour l'AFI),
--        incompris (le visiteur est perdu), avis_negatif, hors_perimetre (maths, météo… : compté à part).
-- statut : nouveau → alerte (assez de personnes distinctes) → resolu / ignore ; rouvert si ça revient.
CREATE TABLE IF NOT EXISTS dalila.signalement_groupes (
    id            bigserial PRIMARY KEY,
    type          text NOT NULL,
    sujet         text NOT NULL,          -- « lots ≥ 3000 m² à Sfax », exemple de question…
    code_zone     integer,
    gouvernorat   text,
    exemple       text,                   -- première question (anonymisée)
    nb_questions  integer NOT NULL DEFAULT 0,
    nb_personnes  integer NOT NULL DEFAULT 0,
    statut        text NOT NULL DEFAULT 'nouveau',
    resolution    text,                   -- ce que l'admin a fait
    vecteur       vector(1024),           -- centre du groupe (question française)
    premiere      timestamptz NOT NULL DEFAULT now(),
    derniere      timestamptz NOT NULL DEFAULT now(),
    resolu_le     timestamptz
);
CREATE INDEX IF NOT EXISTS signalement_groupes_statut ON dalila.signalement_groupes (statut, type);

CREATE TABLE IF NOT EXISTS dalila.signalements (
    id            bigserial PRIMARY KEY,
    groupe_id     bigint REFERENCES dalila.signalement_groupes(id) ON DELETE CASCADE,
    type          text NOT NULL,
    personne      text,                   -- empreinte de la session (jamais l'identité)
    question      text NOT NULL,          -- anonymisée : noms, téléphones, CIN, RNE, e-mails retirés
    question_fr   text,
    lang          text,
    confiance     real,
    passages      jsonb,                  -- [{id, citation, similarite}] trouvés à ce moment-là
    details       jsonb,                  -- outil et arguments, commentaire d'avis…
    cree          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS signalements_groupe ON dalila.signalements (groupe_id);

-- Questions résolues dans l'admin : rejouées par les tests pour ne jamais régresser.
CREATE TABLE IF NOT EXISTS dalila.tests_regression (
    id          bigserial PRIMARY KEY,
    groupe_id   bigint REFERENCES dalila.signalement_groupes(id) ON DELETE SET NULL,
    question_fr text NOT NULL,
    question    text,
    code_zone   integer,
    attendu     jsonb NOT NULL,           -- {"origine": "connaissance", "origine_id": 92} ou {"chunk_ids": [...]}
    cree        timestamptz NOT NULL DEFAULT now()
);

-- ---------- Journal des modifications (admin) ----------
CREATE TABLE IF NOT EXISTS dalila.journal (
    id         bigserial PRIMARY KEY,
    quand      timestamptz NOT NULL DEFAULT now(),
    auteur     text,
    table_nom  text NOT NULL,
    ligne_id   text,
    action     text NOT NULL,             -- creation, modification, suppression, ocr, indexation
    avant      jsonb,
    apres      jsonb
);

-- ---------- Vues pour l'agent (P3) ----------
CREATE OR REPLACE VIEW dalila.v_lots AS
SELECT l.lot_id, l.code_zone, z.nom_fr AS zone_nom, l.numero, l.superficie_m2,
       l.etat_code, ce.libelle_fr AS etat,
       l.etape_code, cp.libelle_fr AS etape,
       -- disponible = l'ÉTAPE du lot est confirmée « disponible » dans dalila.codes (lot_etape 1).
       -- C'est la règle qu'applique le chatbot actuel de l'AFI : ses réponses dans afi.chatbot_logs
       -- (« 159 lots disponibles à Gabès »…) correspondent au lot près à lot_etape = 1.
       -- Un nom de promoteur n'y change rien (ancien demandeur), et LOT_ETAT n'est pas la disponibilité.
       coalesce(cp.disponible, false) AS disponible,
       cp.disponible IS NULL AS statut_inconnu
FROM dalila.lots l
LEFT JOIN dalila.zones z ON z.code_zone = l.code_zone
LEFT JOIN dalila.codes ce ON ce.champ = 'lot_etat' AND ce.code = l.etat_code
LEFT JOIN dalila.codes cp ON cp.champ = 'lot_etape' AND cp.code = l.etape_code;

-- Commodités lisibles : une distance (km), une capacité (kVA/ha, m³/j/ha, bar, paires) ou un état.
CREATE OR REPLACE VIEW dalila.v_commodites AS
SELECT c.id, c.code_zone, c.type,
       CASE c.type WHEN 'aeroport' THEN 'Aéroport' WHEN 'port' THEN 'Port' WHEN 'gare' THEN 'Gare'
            WHEN 'autoroute' THEN 'Autoroute' WHEN 'route' THEN 'Route nationale' WHEN 'electricite' THEN 'Électricité'
            WHEN 'eau' THEN 'Eau potable' WHEN 'gaz' THEN 'Gaz naturel' WHEN 'telephone' THEN 'Téléphone'
            WHEN 'gmg' THEN 'Groupement de maintenance et de gestion (GMG)' WHEN 'assainissement' THEN 'Assainissement' END AS libelle,
       CASE WHEN c.type IN ('aeroport', 'port', 'gare', 'autoroute', 'route') THEN c.libelle_fr END AS lieu,
       CASE WHEN c.type IN ('aeroport', 'port', 'gare', 'autoroute', 'route') THEN trim_scale(c.distance) END AS distance_km,
       CASE WHEN c.type = 'electricite' THEN trim_scale(nullif(c.distance, 0))::text || ' kVA/ha'
            WHEN c.type = 'eau' THEN trim_scale(nullif(c.distance, 0))::text || ' m³/jour/ha'
            WHEN c.type = 'gaz' THEN CASE WHEN c.distance > 0 THEN trim_scale(c.distance)::text || ' bar' ELSE 'non précisé' END
            WHEN c.type = 'telephone' THEN trim_scale(nullif(c.distance, 0))::text || ' paires'
            WHEN c.type IN ('gmg', 'assainissement') THEN lower(c.valeur) END AS valeur
FROM dalila.commodites c
WHERE c.type IS NOT NULL;

CREATE OR REPLACE VIEW dalila.v_zones AS
SELECT z.code_zone, z.nom_fr, z.nom_ar, g.nom_fr AS gouvernorat, z.gouv_id,
       z.superficie_totale_m2, z.superficie_amenagee_m2, z.dev_regional,
       ct.libelle_fr AS type, z.prix_m2, z.latitude, z.longitude, z.visible_carte,
       count(l.lot_id) AS nb_lots,
       count(l.lot_id) FILTER (WHERE l.disponible) AS nb_lots_disponibles,
       max(l.superficie_m2) FILTER (WHERE l.disponible) AS plus_grand_lot_disponible_m2,
       (SELECT d.url_publique FROM dalila.documents d
         WHERE d.code_zone = z.code_zone AND d.type = 'cahier_charges' AND d.actif
         ORDER BY d.id DESC LIMIT 1) AS cahier_charges_url
FROM dalila.zones z
LEFT JOIN dalila.gouvernorats g ON g.id = z.gouv_id
LEFT JOIN dalila.codes ct ON ct.champ = 'zone_type' AND ct.code = z.type_code
LEFT JOIN dalila.v_lots l ON l.code_zone = z.code_zone
GROUP BY z.code_zone, g.nom_fr, ct.libelle_fr;

-- Provenance lisible de chaque passage (admin, contrôles du pipeline) : un manque se voit d'un coup d'œil.
DROP VIEW IF EXISTS dalila.v_chunks_provenance;   -- colonnes ajoutées au milieu : recréée
CREATE VIEW dalila.v_chunks_provenance AS
SELECT c.id, c.origine, c.origine_id, c.document_id, c.code_zone, c.page_debut, c.page_fin, c.nature, c.fichier,
       c.source_officielle, c.extrait_le, c.statut_validation, c.confiance_ocr, c.maj AS indexe_le,
       array_remove(ARRAY[
           CASE WHEN c.origine = 'cahier_charges' AND c.document_id IS NULL THEN 'document_id' END,
           CASE WHEN c.origine = 'cahier_charges' AND c.page_debut IS NULL THEN 'page' END,
           CASE WHEN c.origine = 'cahier_charges' AND c.fichier IS NULL THEN 'fichier' END,
           CASE WHEN c.source_officielle IS NULL THEN 'source_officielle' END,
           CASE WHEN c.extrait_le IS NULL THEN 'extrait_le' END,
           CASE WHEN c.statut_validation IS NULL THEN 'statut_validation' END], NULL) AS manques
FROM dalila.chunks c;

-- ---------- Passages ↔ zones ----------
-- lien = 'origine' : le passage vient de la zone (son cahier des charges, sa fiche) ;
--        'mention' : une page web ou une fiche de la FAQ cite le nom de la zone.
-- La recherche limitée à une zone prend les deux : « Thyna » trouve aussi la page de la SICAD qui en parle.
CREATE TABLE IF NOT EXISTS dalila.chunk_zones (
    chunk_id   integer NOT NULL REFERENCES dalila.chunks(id) ON DELETE CASCADE,
    code_zone  integer NOT NULL REFERENCES dalila.zones(code_zone) ON DELETE CASCADE,
    lien       text    NOT NULL,
    PRIMARY KEY (chunk_id, code_zone)
);
CREATE INDEX IF NOT EXISTS chunk_zones_zone ON dalila.chunk_zones (code_zone);
