-- Remplit / met à jour le schéma `dalila` depuis la copie brute `afi`.
-- Relançable : les lignes verrouillées (modifiées dans l'admin) ne sont jamais écrasées.

-- Gouvernorats : déduits des noms des zones de chaque gouv_id (à confirmer, a_verifier = true).
INSERT INTO dalila.gouvernorats (id, nom_fr, nom_ar) VALUES
 (1,'Tunis','تونس'), (2,'Ariana','أريانة'), (3,'Ben Arous','بن عروس'), (4,'Manouba','منوبة'),
 (5,'Béja','باجة'), (6,'Bizerte','بنزرت'), (7,'Gabès','قابس'), (8,'Gafsa','قفصة'),
 (9,'Jendouba','جندوبة'), (10,'Kairouan','القيروان'), (11,'Kasserine','القصرين'), (12,'Kébili','قبلي'),
 (13,'Le Kef','الكاف'), (14,'Mahdia','المهدية'), (15,'Médenine','مدنين'), (16,'Monastir','المنستير'),
 (17,'Nabeul','نابل'), (18,'Sidi Bouzid','سيدي بوزيد'), (19,'Siliana','سليانة'), (20,'Sfax','صفاقس'),
 (21,'Sousse','سوسة'), (22,'Tataouine','تطاوين'), (23,'Tozeur','توزر'), (24,'Zaghouan','زغوان')
ON CONFLICT (id) DO NOTHING;

-- Zones
INSERT INTO dalila.zones AS d (code_zone, nom_fr, nom_ar, gouv_id, superficie_totale_m2,
    superficie_amenagee_m2, dev_regional, type_code, niveau_code, direction_regionale, prix_m2,
    prix_prive, prix_taux, annee_creation, longitude, latitude, visible_carte, assainie,
    annee_assainissement)
SELECT z.code_zone, trim(z.zone_libelle_francais), trim(z.zone_libelle_arabe),
       CASE WHEN z.gouv_id BETWEEN 1 AND 24 THEN z.gouv_id END,
       z.zone_sup_total, z.zone_sup_amenager, z.zone_devreg = 1, z.zone_type, z.niveau_id,
       z.dirreg_id, nullif(z.prixunitaire, 0), nullif(z.zone_prix_prive, 0), nullif(z.zone_prix_taux, 0),
       nullif(nullif(trim(z.datecreation), '-'), ''),
       CASE WHEN z.zone_long ~ '^-?[0-9.]+$' THEN z.zone_long::double precision END,
       CASE WHEN z.zone_lat  ~ '^-?[0-9.]+$' THEN z.zone_lat::double precision END,
       z.zone_show = 1, z.zone_assainie = 1, z.annee_assainissement
FROM afi.zones z
ON CONFLICT (code_zone) DO UPDATE SET
    nom_fr = excluded.nom_fr, nom_ar = excluded.nom_ar, gouv_id = excluded.gouv_id,
    superficie_totale_m2 = excluded.superficie_totale_m2,
    superficie_amenagee_m2 = excluded.superficie_amenagee_m2, dev_regional = excluded.dev_regional,
    type_code = excluded.type_code, niveau_code = excluded.niveau_code,
    direction_regionale = excluded.direction_regionale, prix_m2 = excluded.prix_m2,
    prix_prive = excluded.prix_prive, prix_taux = excluded.prix_taux,
    annee_creation = excluded.annee_creation, longitude = excluded.longitude,
    latitude = excluded.latitude, visible_carte = excluded.visible_carte,
    assainie = excluded.assainie, annee_assainissement = excluded.annee_assainissement, maj = now()
WHERE NOT d.verrouille;

-- Lots (le nom du promoteur n'est PAS copié : seulement attribue = oui/non)
INSERT INTO dalila.lots AS d (lot_id, code_zone, numero, superficie_m2, nature_code, etat_code,
    etape_code, valide_code, attribue, main_levee)
SELECT l.lot_id,
       CASE WHEN l.zone_id ~ '^[0-9]+$' THEN l.zone_id::integer END,
       l.lot_num, nullif(l.lot_sup_lotis, 0), l.lot_nature, l.lot_etat, l.lot_etape, l.lot_valid,
       coalesce(trim(l.lot_promoteur), '') <> '' OR l.lot_inv_id IS NOT NULL,
       l.main_levee = 1
FROM afi.lots l
ON CONFLICT (lot_id) DO UPDATE SET
    code_zone = excluded.code_zone, numero = excluded.numero, superficie_m2 = excluded.superficie_m2,
    nature_code = excluded.nature_code, etat_code = excluded.etat_code,
    etape_code = excluded.etape_code, valide_code = excluded.valide_code,
    attribue = excluded.attribue, main_levee = excluded.main_levee, maj = now()
WHERE NOT d.verrouille;

-- Codes : on ajoute les nouveaux codes et on met à jour les comptes, sans toucher aux libellés.
INSERT INTO dalila.codes (champ, code, nb_lignes)
SELECT 'lot_etat', etat_code, count(*) FROM dalila.lots WHERE etat_code IS NOT NULL GROUP BY 1, 2
UNION ALL SELECT 'lot_etape', etape_code, count(*) FROM dalila.lots WHERE etape_code IS NOT NULL GROUP BY 1, 2
UNION ALL SELECT 'lot_nature', nature_code, count(*) FROM dalila.lots WHERE nature_code IS NOT NULL GROUP BY 1, 2
UNION ALL SELECT 'lot_valide', valide_code, count(*) FROM dalila.lots WHERE valide_code IS NOT NULL GROUP BY 1, 2
UNION ALL SELECT 'zone_type', type_code, count(*) FROM dalila.zones WHERE type_code IS NOT NULL GROUP BY 1, 2
UNION ALL SELECT 'zone_niveau', niveau_code, count(*) FROM dalila.zones WHERE niveau_code IS NOT NULL GROUP BY 1, 2
ON CONFLICT (champ, code) DO UPDATE SET nb_lignes = excluded.nb_lignes;

-- Sens des codes, déduit des réponses du chatbot AFI dans afi.chatbot_logs (« Lots cessibles : 53
-- (26 attribué, 5 réservé, 19 disponible, 1 non disponible, 2 non précisé) » pour Jendouba, etc.),
-- vérifié zone par zone sur 13 zones. Seulement si le libellé est vide : une saisie dans l'admin reste.
UPDATE dalila.codes c SET libelle_fr = v.libelle, disponible = v.disponible
FROM (VALUES ('lot_etape', 0, 'non précisé', NULL::boolean),
             ('lot_etape', 1, 'disponible', true),
             ('lot_etape', 2, 'réservé', false),
             ('lot_etape', 3, 'attribué', false),
             ('lot_etape', 4, 'mis aux enchères', false),
             ('lot_etape', 5, 'non disponible', false),
             ('lot_nature', 1, 'lot cessible', NULL)) AS v(champ, code, libelle, disponible)
WHERE c.champ = v.champ AND c.code = v.code AND c.libelle_fr IS NULL;

-- Commodités (ports, aéroports, autoroutes… et leur distance)
INSERT INTO dalila.commodites AS d (id, code_zone, libelle_fr, libelle_ar, distance, unite, valeur, type)
SELECT c.id, c.code_zone, nullif(trim(c.zc_libelle_francais), ''), nullif(trim(c.zc_libelle_arabe), ''),
       c.zc_distance, nullif(trim(c.zc_unite), ''), nullif(trim(c.value), ''),
       -- com_id d'afi.sql ; les deux lignes de test (unité « 50 », « 767 ») restent sans type
       CASE WHEN c.com_id = 6 AND c.zc_unite <> 'Kva/Hec' OR c.com_id = 7 AND c.zc_unite <> 'm3/j/hec' THEN NULL
            ELSE (ARRAY['aeroport', 'port', 'gare', 'autoroute', 'route', 'electricite', 'eau', 'gaz', NULL,
                        'gmg', 'telephone', 'assainissement'])[c.com_id] END
FROM afi.zone_commodites c
ON CONFLICT (id) DO UPDATE SET code_zone = excluded.code_zone, libelle_fr = excluded.libelle_fr,
    libelle_ar = excluded.libelle_ar, distance = excluded.distance, unite = excluded.unite,
    valeur = excluded.valeur, type = excluded.type
WHERE NOT d.verrouille;

-- Services de proximité (OpenStreetMap)
INSERT INTO dalila.services_proximite AS d (id, code_zone, categorie, nom, latitude, longitude, distance_km)
SELECT s.id, s.code_zone, s.categorie, s.nom, s.lat, s.lng, s.distance_km
FROM afi.zone_services s
ON CONFLICT (id) DO UPDATE SET code_zone = excluded.code_zone, categorie = excluded.categorie,
    nom = excluded.nom, latitude = excluded.latitude, longitude = excluded.longitude,
    distance_km = excluded.distance_km
WHERE NOT d.verrouille;

-- Connaissances (FAQ et fiches services AFI)
INSERT INTO dalila.connaissances AS d (id, question, reponse, mots_cles, lang, actif)
SELECT c.id, trim(c.question), trim(c.reponse), c.mots_cles, c.lang, c.actif = 1
FROM afi.chatbot_connaissances c
ON CONFLICT (id) DO UPDATE SET question = excluded.question, reponse = excluded.reponse,
    mots_cles = excluded.mots_cles, lang = excluded.lang, actif = excluded.actif, maj = now()
WHERE NOT d.verrouille;

-- Pages web déjà collectées (TIA, SICAD, FIPA, APII, APIA)
INSERT INTO dalila.sources_web AS d (id, source, url, titre, contenu)
SELECT s.id, s.source, s.url, s.titre, s.contenu
FROM afi.chatbot_sources s
ON CONFLICT (id) DO UPDATE SET source = excluded.source, url = excluded.url, titre = excluded.titre,
    contenu = excluded.contenu, maj = now()
WHERE NOT d.verrouille;

-- Documents connus de l'application (le fichier peut manquer sur le disque : voir documents.py)
INSERT INTO dalila.documents (code_zone, type, fichier, nom_original, url_publique)
SELECT zd.zone_id, zd.type,
       zd.type || '/' || regexp_replace(zd.fichier, '^.*/', ''),
       zd.nom_original, zd.fichier
FROM afi.zone_documents zd
-- une adresse publique déjà trouvée (www.afi.nat.tn, donnees/sources_pdf.py) n'est pas écrasée par le chemin interne
ON CONFLICT (fichier) DO UPDATE SET code_zone = excluded.code_zone,
    url_publique = CASE WHEN dalila.documents.url_publique LIKE 'https://%' THEN dalila.documents.url_publique
                        ELSE excluded.url_publique END;
