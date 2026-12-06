-- PARTE 2. CONSULTAS ÚTILES (solo lectura)
-- =====================================================================================
-- Cambia los valores de ejemplo ('ana', 1, etc.) por los que quieras revisar.


-- ---------- 2.1 Estructura ----------

-- Todas las tablas de la base
SHOW TABLES;

-- Columnas de una tabla
DESCRIBE garment;

-- El CREATE TABLE real de una tabla, con todas sus reglas
SHOW CREATE TABLE listing;

-- Versión del esquema (última migración aplicada)
SELECT version_num FROM alembic_version;

-- Cuántas filas tiene cada tabla (aproximado)
SELECT table_name, table_rows
FROM information_schema.tables
WHERE table_schema = 'ondressme'
ORDER BY table_name;

-- Todas las llaves foráneas: qué tabla apunta a cuál
SELECT table_name, column_name, referenced_table_name, referenced_column_name
FROM information_schema.key_column_usage
WHERE table_schema = 'ondressme' AND referenced_table_name IS NOT NULL
ORDER BY table_name;


-- ---------- 2.2 Catálogos ----------

SELECT * FROM category;
SELECT * FROM occasion;
SELECT * FROM season;
SELECT * FROM style;
SELECT * FROM size ORDER BY kind, sort_order;
SELECT * FROM privacy_notice;

-- Tipos de prenda con su categoría y si generan modelo 3D
SELECT gt.code, gt.name, c.name AS category, gt.slot,
       gt.pipeline_code IS NOT NULL AS has_3d
FROM garment_type gt
JOIN category c ON c.id = gt.category_id
ORDER BY c.id, gt.id;

-- Las 12 variantes de colorimetría con su estación
SELECT cs.name AS season, cv.code, cv.name
FROM color_variant cv
JOIN color_season cs ON cs.id = cv.color_season_id
ORDER BY cs.id, cv.id;


-- ---------- 2.3 Cuentas ----------
-- Nunca selecciones password_hash para mostrarlo: no hace falta para nada.

-- Cuentas activas (personas y tiendas)
SELECT a.id, BIN_TO_UUID(a.uuid) AS uuid, a.type, a.email,
       a.email_verified_at IS NOT NULL AS verified, a.created_at,
       COALESCE(p.username, s.name) AS display_name
FROM account a
LEFT JOIN person p ON p.account_id = a.id
LEFT JOIN store  s ON s.account_id = a.id
WHERE a.deleted_at IS NULL
ORDER BY a.created_at DESC;

-- Cuentas cerradas (anonimizadas)
SELECT id, email, deleted_at FROM account WHERE deleted_at IS NOT NULL;

-- Perfil de una persona
SELECT p.username, p.name, p.birth_date, p.height_cm,
       TIMESTAMPDIFF(YEAR, p.birth_date, CURDATE()) AS age,
       p.photo_path, p.banner_path, p.banner_color_hex
FROM person p
WHERE p.username = 'ana';

-- Sesiones abiertas (no vencidas ni revocadas) por cuenta
SELECT a.email, COUNT(*) AS open_sessions, MAX(se.created_at) AS last_login
FROM account_session se
JOIN account a ON a.id = se.account_id
WHERE se.revoked_at IS NULL AND se.expires_at > NOW(6)
GROUP BY a.email;

-- Ligas de correo pendientes (verificar, cambiar correo, restablecer contraseña)
SELECT a.email, t.type, t.new_email, t.expires_at
FROM account_token t
JOIN account a ON a.id = t.account_id
WHERE t.used_at IS NULL AND t.expires_at > NOW(6);


-- ---------- 2.4 Privacidad y consentimientos ----------

-- Consentimientos vigentes de cada cuenta
SELECT a.email, c.purpose, pn.version AS notice_version, c.granted_at
FROM consent c
JOIN account a ON a.id = c.account_id
JOIN privacy_notice pn ON pn.id = c.privacy_notice_id
WHERE c.revoked_at IS NULL
ORDER BY a.email, c.purpose;

-- Historial completo de consentimientos (otorgados y revocados)
SELECT a.email, c.purpose, c.granted_at, c.revoked_at
FROM consent c
JOIN account a ON a.id = c.account_id
ORDER BY c.granted_at DESC;

-- Revisión de cumplimiento: personas con colorimetría guardada SIN consentimiento face_photo vigente
-- (debe salir vacía)
SELECT p.username
FROM colorimetry col
JOIN person p ON p.id = col.person_id
WHERE NOT EXISTS (
  SELECT 1 FROM consent c
  WHERE c.account_id = p.account_id AND c.purpose = 'face_photo' AND c.revoked_at IS NULL
);

-- Igual para el avatar y body_photo_avatar (debe salir vacía)
SELECT p.username
FROM avatar av
JOIN person p ON p.id = av.person_id
WHERE NOT EXISTS (
  SELECT 1 FROM consent c
  WHERE c.account_id = p.account_id AND c.purpose = 'body_photo_avatar' AND c.revoked_at IS NULL
);


-- ---------- 2.5 Colorimetría y avatar ----------

-- Resultado de colorimetría de cada persona
SELECT p.username, cs.name AS season, cv.name AS variant,
       col.undertone, col.depth, col.contrast,
       col.confidence, col.confidence_label, col.rules_version, col.analyzed_at
FROM colorimetry col
JOIN person p         ON p.id = col.person_id
JOIN color_variant cv ON cv.id = col.color_variant_id
JOIN color_season cs  ON cs.id = cv.color_season_id;

-- Cuántas personas hay por estación
SELECT cs.name AS season, COUNT(*) AS people
FROM colorimetry col
JOIN color_variant cv ON cv.id = col.color_variant_id
JOIN color_season cs  ON cs.id = cv.color_season_id
GROUP BY cs.id, cs.name
ORDER BY cs.id;

-- Estado de los avatares
SELECT p.username, av.status, av.shape_source, av.model_path IS NOT NULL AS has_model,
       av.chest_factor, av.waist_factor, av.hips_factor, av.arms_factor, av.legs_factor, av.bust_cm,
       av.updated_at
FROM avatar av
JOIN person p ON p.id = av.person_id;

-- Avatares atorados en 'processing' más de 1 hora (worker caído)
SELECT p.username, av.updated_at
FROM avatar av
JOIN person p ON p.id = av.person_id
WHERE av.status = 'processing' AND av.updated_at < NOW(6) - INTERVAL 1 HOUR;


-- ---------- 2.6 Clóset ----------

-- Prendas de una persona (sin las borradas)
SELECT BIN_TO_UUID(g.uuid) AS uuid, g.name, gt.name AS type, sz.code AS size, g.fit,
       g.brand, g.primary_color_hex, g.is_favorite, g.model_status, g.created_at
FROM garment g
JOIN person p        ON p.id = g.person_id
JOIN garment_type gt ON gt.id = g.garment_type_id
LEFT JOIN size sz    ON sz.id = g.size_id
WHERE p.username = 'ana' AND g.deleted_at IS NULL
ORDER BY g.created_at DESC;

-- Temporadas y estilos de cada prenda (en una sola fila)
SELECT g.name,
       (SELECT GROUP_CONCAT(s.code ORDER BY s.id) FROM garment_season gs JOIN season s ON s.id = gs.season_id
        WHERE gs.garment_id = g.id) AS seasons,
       (SELECT GROUP_CONCAT(st.code ORDER BY st.id) FROM garment_style gy JOIN style st ON st.id = gy.style_id
        WHERE gy.garment_id = g.id) AS styles
FROM garment g
WHERE g.deleted_at IS NULL;

-- Prendas por categoría de cada persona
SELECT p.username, c.name AS category, COUNT(*) AS garments
FROM garment g
JOIN person p        ON p.id = g.person_id
JOIN garment_type gt ON gt.id = g.garment_type_id
JOIN category c      ON c.id = gt.category_id
WHERE g.deleted_at IS NULL
GROUP BY p.username, c.id, c.name
ORDER BY p.username, c.id;

-- Prendas en la papelera (se pueden restaurar)
SELECT p.username, g.name, g.deleted_at
FROM garment g
JOIN person p ON p.id = g.person_id
WHERE g.deleted_at IS NOT NULL;

-- Estado de los modelos 3D de prendas
SELECT model_status, COUNT(*) AS garments
FROM garment
WHERE deleted_at IS NULL
GROUP BY model_status;


-- ---------- 2.7 Outfits ----------

-- Outfits de una persona con sus prendas, de abajo hacia arriba por capa
SELECT o.name AS outfit, oc.name AS occasion, og.layer, g.name AS garment, gt.slot
FROM outfit o
JOIN person p          ON p.id = o.person_id
LEFT JOIN occasion oc  ON oc.id = o.occasion_id
JOIN outfit_garment og ON og.outfit_id = o.id
JOIN garment g         ON g.id = og.garment_id
JOIN garment_type gt   ON gt.id = g.garment_type_id
WHERE p.username = 'ana' AND o.deleted_at IS NULL AND g.deleted_at IS NULL
ORDER BY o.created_at DESC, og.layer;

-- Prendas más usadas en outfits
SELECT g.name, COUNT(*) AS outfits
FROM outfit_garment og
JOIN garment g ON g.id = og.garment_id
JOIN outfit o  ON o.id = og.outfit_id
WHERE o.deleted_at IS NULL AND g.deleted_at IS NULL
GROUP BY g.id, g.name
ORDER BY outfits DESC
LIMIT 10;

-- Prendas que nunca se han usado en un outfit
SELECT p.username, g.name
FROM garment g
JOIN person p ON p.id = g.person_id
WHERE g.deleted_at IS NULL
  AND NOT EXISTS (SELECT 1 FROM outfit_garment og WHERE og.garment_id = g.id);


-- ---------- 2.8 Marketplace ----------

-- Feed público: publicaciones activas con su primera foto
SELECT BIN_TO_UUID(l.uuid) AS uuid, l.title, l.price, l.currency, l.item_condition,
       gt.name AS type, sz.code AS size, l.brand,
       COALESCE(p.username, s.name) AS seller,
       (SELECT lp.photo_path FROM listing_photo lp WHERE lp.listing_id = l.id
        ORDER BY lp.sort_order LIMIT 1) AS cover,
       l.created_at
FROM listing l
JOIN account a       ON a.id = l.account_id
LEFT JOIN person p   ON p.account_id = a.id
LEFT JOIN store s    ON s.account_id = a.id
JOIN garment_type gt ON gt.id = l.garment_type_id
JOIN size sz         ON sz.id = l.size_id
WHERE l.status = 'published' AND l.deleted_at IS NULL
ORDER BY l.created_at DESC
LIMIT 20;

-- Feed filtrado: playeras talla M de menos de 300 pesos
SELECT l.title, l.price, sz.code AS size
FROM listing l
JOIN garment_type gt ON gt.id = l.garment_type_id
JOIN size sz         ON sz.id = l.size_id
WHERE l.status = 'published' AND l.deleted_at IS NULL
  AND gt.code = 'tshirt' AND sz.code = 'M' AND l.price <= 300
ORDER BY l.price;

-- Publicaciones por estado
SELECT status, COUNT(*) AS listings, SUM(price) AS total_value
FROM listing
WHERE deleted_at IS NULL
GROUP BY status;

-- Publicaciones más guardadas en favoritos
SELECT l.title, COUNT(*) AS favorites
FROM favorite_listing fl
JOIN listing l ON l.id = fl.listing_id
WHERE l.deleted_at IS NULL
GROUP BY l.id, l.title
ORDER BY favorites DESC
LIMIT 10;

-- Tiendas favoritas de cada persona
SELECT p.username, s.name AS store, fs.created_at
FROM favorite_store fs
JOIN person p ON p.id = fs.person_id
JOIN store s  ON s.id = fs.store_id;

-- Revisión: publicaciones publicadas sin foto (debe salir vacía; publicar exige foto)
SELECT l.title
FROM listing l
WHERE l.status = 'published' AND l.deleted_at IS NULL
  AND NOT EXISTS (SELECT 1 FROM listing_photo lp WHERE lp.listing_id = l.id);


-- ---------- 2.9 Amigos y planes ----------

-- Amigos de una persona (la amistad es una sola fila por pareja, en cualquier dirección)
SELECT CASE WHEN f.requester_id = me.id THEN other_b.username ELSE other_a.username END AS friend,
       f.responded_at AS friends_since
FROM friendship f
JOIN person me      ON me.id IN (f.requester_id, f.addressee_id)
JOIN person other_a ON other_a.id = f.requester_id
JOIN person other_b ON other_b.id = f.addressee_id
WHERE me.username = 'ana' AND f.status = 'accepted';

-- Solicitudes de amistad pendientes que recibió una persona
SELECT r.username AS from_user, f.created_at
FROM friendship f
JOIN person r  ON r.id = f.requester_id
JOIN person me ON me.id = f.addressee_id
WHERE me.username = 'ana' AND f.status = 'pending';

-- Próximos planes con anfitrión e invitados
SELECT pl.title, pl.starts_at, h.username AS host,
       GROUP_CONCAT(CONCAT(g.username, ' (', pp.status, ')') ORDER BY g.username SEPARATOR ', ') AS guests
FROM plan pl
JOIN person h               ON h.id = pl.host_id
LEFT JOIN plan_participant pp ON pp.plan_id = pl.id
LEFT JOIN person g          ON g.id = pp.person_id
WHERE pl.deleted_at IS NULL AND pl.starts_at >= NOW(6)
GROUP BY pl.id, pl.title, pl.starts_at, h.username
ORDER BY pl.starts_at;

-- Qué outfit eligió cada quien para un plan
SELECT pl.title, h.username AS person, o.name AS outfit, 'host' AS role
FROM plan pl
JOIN person h      ON h.id = pl.host_id
LEFT JOIN outfit o ON o.id = pl.outfit_id
WHERE pl.deleted_at IS NULL
UNION ALL
SELECT pl.title, g.username, o.name, pp.status
FROM plan pl
JOIN plan_participant pp ON pp.plan_id = pl.id
JOIN person g            ON g.id = pp.person_id
LEFT JOIN outfit o       ON o.id = pp.outfit_id
WHERE pl.deleted_at IS NULL
ORDER BY title, role;


-- ---------- 2.10 Resumen general ----------

SELECT
  (SELECT COUNT(*) FROM account WHERE deleted_at IS NULL AND type = 'personal') AS people,
  (SELECT COUNT(*) FROM account WHERE deleted_at IS NULL AND type = 'store')    AS stores,
  (SELECT COUNT(*) FROM garment WHERE deleted_at IS NULL)                       AS garments,
  (SELECT COUNT(*) FROM outfit  WHERE deleted_at IS NULL)                       AS outfits,
  (SELECT COUNT(*) FROM listing WHERE deleted_at IS NULL AND status = 'published') AS live_listings,
  (SELECT COUNT(*) FROM friendship WHERE status = 'accepted')                   AS friendships,
  (SELECT COUNT(*) FROM plan WHERE deleted_at IS NULL)                          AS plans,
  (SELECT COUNT(*) FROM avatar WHERE status = 'ready')                          AS ready_avatars,
  (SELECT COUNT(*) FROM colorimetry)                                            AS colorimetries;
