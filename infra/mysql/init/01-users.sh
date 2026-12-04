#!/bin/bash
# Se ejecuta UNA vez, cuando el volumen mysql-data está vacío.
#   ondressme_migrator: crea y modifica tablas (Alembic).
#   ondressme_app:      solo lee y escribe filas (la API).
set -euo pipefail
: "${MYSQL_MIGRATOR_PASSWORD:?MYSQL_MIGRATOR_PASSWORD falta en infra/.env}"
: "${MYSQL_APP_PASSWORD:?MYSQL_APP_PASSWORD falta en infra/.env}"

MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot <<SQL
CREATE USER 'ondressme_migrator'@'%' IDENTIFIED BY '${MYSQL_MIGRATOR_PASSWORD}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES
  ON ondressme.* TO 'ondressme_migrator'@'%';

CREATE USER 'ondressme_app'@'%' IDENTIFIED BY '${MYSQL_APP_PASSWORD}';
GRANT SELECT, INSERT, UPDATE, DELETE ON ondressme.* TO 'ondressme_app'@'%';
SQL
