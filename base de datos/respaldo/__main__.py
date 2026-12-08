"""Comandos de respaldo entre la central y el worker de respaldo.

    python -m respaldo estado              ¿responden los agentes de las dos computadoras?
    python -m respaldo enviar              mi base + almacenamiento REESCRIBEN los de la otra computadora
    python -m respaldo traer               los de la otra computadora REESCRIBEN los míos

La otra computadora es BACKUP_HOST (.env) o --host. Se pide escribir SOBRESCRIBIR antes de reescribir (--yes lo omite).
Lo que había se guarda en respaldos/anterior de la computadora reescrita (solo la última vez).
"""
import argparse
import ipaddress
import sys
import tempfile
from pathlib import Path

import httpx

from api.config import BACKUP_HOST, BACKUP_PORT, MYSQL_CONTAINER, WORKER_TOKEN
from respaldo.snapshot import SnapshotError, export_snapshot, import_snapshot

TAILSCALE = ipaddress.ip_network("100.64.0.0/10")
TOKEN = {"X-Worker-Token": WORKER_TOKEN}


def fail(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    raise SystemExit(1)


def remote_url(host: str | None, port: int) -> str:
    host = (host or BACKUP_HOST).strip()
    if not host:
        fail("Falta la otra computadora: pon BACKUP_HOST en base de datos/.env o usa --host <IP de Tailscale>.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        fail(f"{host!r} no es una IP. Usa la IP de Tailscale (100.x.x.x).")
    if not (address in TAILSCALE or address.is_loopback):
        fail("Solo se aceptan IP de Tailscale (100.64.0.0 – 100.127.255.255) o de esta misma computadora.")
    return f"http://{address}:{port}"


def remote_health(url: str) -> dict:
    try:
        response = httpx.get(f"{url}/backup/health", headers=TOKEN, timeout=8)
    except httpx.HTTPError as error:
        fail(f"No se pudo hablar con el agente de respaldo en {url} ({type(error).__name__}). "
             "¿Está encendido (python -m respaldo.servidor) y en Tailscale?")
    if response.status_code == 401:
        fail("El agente rechazó el token: WORKER_TOKEN debe ser el mismo en las dos computadoras.")
    response.raise_for_status()
    return response.json()


def confirm(action: str, victim: str, yes: bool) -> None:
    print(f"\n{action}\nSe REESCRIBEN por completo la base de datos y la carpeta almacenamiento/ de {victim}.")
    print("Lo que había ahí se guarda en respaldos/anterior (solo queda la última vez).")
    print("Apaga antes la API de datos de esa computadora para evitar errores a medias.")
    if not yes and input("Escribe SOBRESCRIBIR para continuar: ").strip() != "SOBRESCRIBIR":
        fail("Cancelado: no se cambió nada.")


def chunks(path: Path, size: int = 1 << 20):
    with open(path, "rb") as source:
        while block := source.read(size):
            yield block


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # la consola de Windows (cp1252) no imprime todos los caracteres
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="python -m respaldo", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("accion", choices=["estado", "enviar", "traer"])
    parser.add_argument("--host", help="IP de Tailscale de la otra computadora (por defecto BACKUP_HOST)")
    parser.add_argument("--port", type=int, default=BACKUP_PORT, help="puerto de su agente (por defecto BACKUP_PORT)")
    parser.add_argument("--yes", action="store_true", help="no pedir confirmación")
    args = parser.parse_args()
    if not WORKER_TOKEN:
        fail("Falta WORKER_TOKEN en base de datos/.env.")
    url = remote_url(args.host, args.port)
    info = remote_health(url)
    other = f"{info['host']} ({url})"
    print(f"Otra computadora: {other}, MySQL '{info['mysql']}'")
    if args.accion == "estado":
        print("Listo: el agente responde" + (" (ocupado con otra operación)." if info["busy"] else "."))
        return
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "ondressme.tar"
        try:
            if args.accion == "enviar":
                confirm(f"ENVIAR: esta computadora -> {other}", other, args.yes)
                print("Preparando la copia de esta computadora…")
                export_snapshot(archive)
                print(f"Enviando {archive.stat().st_size / 1e6:.1f} MB…")
                response = httpx.post(f"{url}/backup/import", headers=TOKEN, content=chunks(archive),
                                      timeout=httpx.Timeout(None, connect=10))
                if response.status_code != 200:
                    fail(f"La otra computadora respondió {response.status_code}: {response.text[:300]}")
            else:
                confirm(f"TRAER: {other} -> esta computadora", "esta computadora", args.yes)
                print("Descargando la copia…")
                with httpx.stream("GET", f"{url}/backup/export", headers=TOKEN, timeout=httpx.Timeout(None, connect=10)) as response:
                    if response.status_code != 200:
                        response.read()
                        fail(f"La otra computadora respondió {response.status_code}: {response.text[:300]}")
                    with open(archive, "wb") as out:
                        for block in response.iter_bytes(1 << 20):
                            out.write(block)
                print(f"Restaurando {archive.stat().st_size / 1e6:.1f} MB en esta computadora…")
                import_snapshot(archive)
        except SnapshotError as error:
            fail(str(error))
    print("Listo. La base y almacenamiento/ quedaron iguales. Reinicia la API de datos de la computadora reescrita.")


if __name__ == "__main__":
    main()
