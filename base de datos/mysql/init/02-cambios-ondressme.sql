-- OnDressMe: lo que la página necesita guardar y el esquema base aún no tenía.
-- Se ejecuta después de 01-esquema.sql (orden alfabético) en una base nueva.
-- En una base que ya existe, córrelo a mano una sola vez:
--   docker exec -i ondressme-mysql mysql -u root -p ondressme < "mysql/init/02-cambios-ondressme.sql"

-- El maniquí SAM 3D:
--   model_path  -> GLB del maniquí           (almacenamiento/personas/<uuid>/avatar/modelo.glb)
--   base_path   -> cuerpo predicho (NPZ) con el que el servidor 3D lo reconstruye después de reiniciarse
--   base_key    -> cambia solo con una foto nueva; la ropa de un cuerpo anterior ya no le queda
--   shape       -> medidas exactas (JSON) tal cual las usa el servidor 3D; las columnas *_factor
--                  son la misma información redondeada, para consultas
ALTER TABLE avatar
    ADD COLUMN base_key VARCHAR(40) NULL AFTER base_path,
    ADD COLUMN shape JSON NULL AFTER bust_cm;

-- Las prendas 3D guardan en garment.pipeline_info (JSON):
--   body_key   -> el cuerpo (base_key + medidas) para el que se cosió la prenda
--   detail     -> texto de la tarjeta ("Tops · Size M · Regular fit")
--   category   -> categoría que muestra el clóset
--   sam3d_id   -> id de la prenda en el servidor 3D
-- y garment.body_fingerprint = SHA-256 de body_key. No requiere columnas nuevas.
