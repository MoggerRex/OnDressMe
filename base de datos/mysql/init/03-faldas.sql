-- OnDressMe: faldas (tipo "skirt" de la página), creadas desde sus fotos.
-- Se ejecuta después de 02 en una base nueva. En una base que ya existe, córrelo a mano una sola vez:
--   docker exec -i ondressme-mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot ondressme' < "mysql/init/03-faldas.sql"
INSERT IGNORE INTO garment_type (id, category_id, code, name, slot, pipeline_code)
VALUES (11, 2, 'skirt', 'Skirt', 'legs', 'skirt');
