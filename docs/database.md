# Database: setup and operation

What is stored: [`data-dictionary.md`](data-dictionary.md). This guide covers running MySQL 8.4 with Docker.

## How the pieces fit

| Concept | In this project |
|---|---|
| **Image** | `mysql:8.4`: the read-only "recipe", downloaded once from Docker Hub |
| **Container** | `infra-mysql-1`: a running copy of the image, with its own isolated Linux filesystem |
| **Volume** | `infra_mysql-data`: where the data lives. It survives deleting the container; `down -v` deletes it |
| **Port mapping** | `127.0.0.1:3307 → 3306`: your computer's port 3307 reaches MySQL's port 3306 inside the container |
| **Compose file** | `infra/docker-compose.yml`: the containers, written once, the same on every computer |
| **`infra/.env`** | Passwords and per-computer settings. Ignored by git; each computer has its own |
| **Init script** | `infra/mysql/init/01-users.sh`: creates the users the first time only, when the volume is empty |

The image and compose file are identical everywhere; only `infra/.env` changes. The container always runs Linux, even on Windows (Docker Desktop runs it inside WSL 2), so MySQL behaves the same on both computers.

## 1. Development (Linux)

From the repository root:

```bash
cp -n infra/.env.example infra/.env
openssl rand -hex 24      # run it three times, one per password
nano infra/.env           # paste the three MYSQL_* passwords; set REDIS_BIND_IP=127.0.0.1
docker compose -f infra/docker-compose.yml up -d --wait mysql
docker compose -f infra/docker-compose.yml ps
```

Open a MySQL console (asks for `MYSQL_MIGRATOR_PASSWORD`):

```bash
docker compose -f infra/docker-compose.yml exec mysql mysql -h127.0.0.1 -uondressme_migrator -p ondressme
```

| User | Purpose |
|---|---|
| `root` | Emergencies and backups only |
| `ondressme_migrator` | Alembic: creates and alters tables |
| `ondressme_app` | The API: reads and writes rows; cannot drop tables |

| Action | Command (prefix with `docker compose -f infra/docker-compose.yml`) |
|---|---|
| Stop, keeping data | `stop mysql` |
| Start | `up -d mysql` |
| Show errors | `logs mysql` |
| Delete MySQL and its data (keeps Redis) | `rm -sf mysql` and then `docker volume rm infra_mysql-data` |

**Careful:** `down -v` deletes **all** data, Redis included. Users are created only the first time: changing a password in `.env` afterwards does not change it in MySQL.

If `up --wait` never says *Healthy*, run `logs mysql`: the healthcheck signs in as `ondressme_app`, so it fails when `01-users.sh` did not create the users (usually a missing variable in `infra/.env`). Fix `.env` and recreate the volume.

## 2. Connecting the backend

`backend/.env` needs two URLs, with the passwords from `infra/.env` (template in `backend/.env.example`):

| Variable | User | Used by |
|---|---|---|
| `DATABASE_URL` | `ondressme_app` | The API (`app/database/session.py`) |
| `MIGRATIONS_DATABASE_URL` | `ondressme_migrator` | Alembic (`migrations/env.py`) |

## 3. Migrations (Alembic)

Run from `backend/` with the virtual environment active.

| Step | Command |
|---|---|
| Write or change a model in `app/database/models/` and import it in its `__init__.py` | — |
| Generate the migration by comparing the models with MySQL | `alembic revision --autogenerate -m "create account"` |
| **Read** the generated file in `migrations/versions/` and fix it if needed | — |
| See the SQL without running it | `alembic upgrade head --sql` |
| Apply it | `alembic upgrade head` |
| Undo the last one (development only) | `alembic downgrade -1` |
| Where is this database? | `alembic current` |
| Do the models and the database match? | `alembic check` |

Autogenerate is a draft, not the truth. It does not detect renamed columns (it sees a drop and an add, which loses data), and it may miss changes to `CHECK` constraints or defaults.

| File | Role |
|---|---|
| `app/database/base.py` | `Base`, constraint naming, and the shared columns `PublicUuid`, `Timestamps`, `SoftDelete` |
| `app/database/models/` | One file per table or group of tables |
| `app/database/session.py` | API connection; `get_session` is the FastAPI dependency |
| `migrations/versions/` | Migrations, committed to git, applied in order |

## 4. Central computer (Windows, `desktop-vs5lm9k`)

The shared database, always on. It holds no test data from Linux: Alembic recreates the same tables, empty.

1. Install Docker Desktop (WSL 2 backend). Enable "Start Docker Desktop when you sign in" and disable Windows sleep.
2. Run `git pull` and add the `MYSQL_*` variables to `infra\.env`, with passwords **different** from development. Keep the Redis ones.
3. `docker compose -f infra/docker-compose.yml up -d --wait mysql`
4. Fill `backend\.env` and run `alembic upgrade head` on that computer.

`restart: unless-stopped` starts MySQL again after a reboot, as long as Docker Desktop starts.

### Connecting from your Linux computer

| Where the API runs | `MYSQL_BIND_IP` on Windows | `DATABASE_URL` host |
|---|---|---|
| On Windows itself | `127.0.0.1` (closed to the network) | `127.0.0.1:3307` |
| On Linux, against the Windows database | The Windows Tailscale IP | That IP `:3307` |

In the second case, allow port 3307 in Windows Firewall **only for the Tailscale interface**. Never use `0.0.0.0`, and never put MySQL behind a public tunnel. Each computer has its own `backend/.env` with its own `DATABASE_URL`.

### Backups (asks for the root password)

```powershell
docker compose -f infra/docker-compose.yml exec mysql sh -c 'mysqldump -uroot -p --single-transaction --databases ondressme --result-file=/tmp/ondressme.sql'
docker compose -f infra/docker-compose.yml cp mysql:/tmp/ondressme.sql ./ondressme.sql
```

Move the file out of the repository and copy it to another computer. Not automated yet.

## Status

- [x] MySQL 8.4 in Docker with least-privilege users, tested on Linux (2026-12-02)
- [x] Migration user renamed to `ondressme_migrator`; healthcheck checks the users exist (2026-12-03)
- [x] SQLAlchemy 2.1 + Alembic 1.20 + PyMySQL in `backend/`, tested against MySQL (2026-12-03)
- [x] First migration: `account` (2026-12-03, revision `110df08f71ff`)
- [ ] Next migrations: `person`, `store`
- [ ] Shared database on `desktop-vs5lm9k`
- [ ] Automated daily backup
