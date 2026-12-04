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

## 2. Central computer (Windows, `desktop-vs5lm9k`)

The shared database, always on. It holds no test data from Linux: Alembic recreates the same tables, empty.

1. Install Docker Desktop (WSL 2 backend). Enable "Start Docker Desktop when you sign in" and disable Windows sleep.
2. Run `git pull` and add the `MYSQL_*` variables to `infra\.env`, with passwords **different** from development. Keep the Redis ones.
3. `docker compose -f infra/docker-compose.yml up -d --wait mysql`
4. Run the Alembic migrations on that computer.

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
- [ ] Rename the migration user on existing Linux setups (2026-12-03, see the README)
- [ ] SQLAlchemy + Alembic in `backend/`, and `DATABASE_URL` in `backend/.env.example`
- [ ] First migration: `account`, `person`, `store`
- [ ] Shared database on `desktop-vs5lm9k`
- [ ] Automated daily backup
