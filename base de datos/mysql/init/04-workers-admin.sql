-- OnDressMe: modo central + workers.
--   * account.type admite 'admin' (la cuenta que administra los workers; no tiene maniquí ni clóset).
--   * worker: las computadoras (IP de Tailscale) que reciben trabajos de la central.
-- Se ejecuta después de 03 en una base nueva. En una base que ya existe, córrelo a mano una sola vez
-- (se puede repetir sin daño):
--   docker exec -i ondressme-mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot ondressme' < "mysql/init/04-workers-admin.sql"

ALTER TABLE account DROP CHECK ck_account_type;
ALTER TABLE account ADD CONSTRAINT ck_account_type CHECK (type IN ('personal', 'store', 'admin'));

CREATE TABLE IF NOT EXISTS worker (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    host VARCHAR(45) NOT NULL,                       -- IP de Tailscale (100.64.0.0/10) o de esta misma computadora
    port SMALLINT UNSIGNED NOT NULL DEFAULT 8000,    -- puerto del servidor 3D en modo worker
    label VARCHAR(80) NULL,                          -- nombre para reconocerla
    active BOOLEAN NOT NULL DEFAULT TRUE,            -- FALSE = en pausa: la central no le manda trabajos
    status VARCHAR(10) NOT NULL DEFAULT 'unknown',   -- online / offline / unknown (lo escribe la comprobación periódica)
    last_seen_at DATETIME(6) NULL,                   -- última vez que respondió bien
    last_checked_at DATETIME(6) NULL,                -- última comprobación (respondiera o no)
    load_active SMALLINT UNSIGNED NOT NULL DEFAULT 0, -- trabajos en curso que reportó
    load_max SMALLINT UNSIGNED NOT NULL DEFAULT 1,   -- trabajos a la vez que acepta
    gpu_name VARCHAR(120) NULL,
    last_error VARCHAR(255) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_worker PRIMARY KEY (id),
    CONSTRAINT uq_worker_host_port UNIQUE (host, port),
    CONSTRAINT ck_worker_status CHECK (status IN ('unknown', 'online', 'offline'))
);
