#!/bin/bash
# Runs ONCE, when the mysql-data volume is empty.
#   ondressme_migrator: creates and alters tables (Alembic).
#   ondressme_app:      only reads and writes rows (the API).
set -euo pipefail
: "${MYSQL_MIGRATOR_PASSWORD:?MYSQL_MIGRATOR_PASSWORD is missing in infra/.env}"
: "${MYSQL_APP_PASSWORD:?MYSQL_APP_PASSWORD is missing in infra/.env}"

MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot <<SQL
CREATE USER 'ondressme_migrator'@'%' IDENTIFIED BY '${MYSQL_MIGRATOR_PASSWORD}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES
  ON ondressme.* TO 'ondressme_migrator'@'%';

CREATE USER 'ondressme_app'@'%' IDENTIFIED BY '${MYSQL_APP_PASSWORD}';
GRANT SELECT, INSERT, UPDATE, DELETE ON ondressme.* TO 'ondressme_app'@'%';
SQL
