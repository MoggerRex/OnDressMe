"""Administración de los workers (solo la cuenta admin): listar, agregar, pausar, quitar y comprobar estado.

Un worker es otra computadora de la misma cuenta de Tailscale que corre el servidor 3D en modo worker.
La central lo comprueba cada WORKER_CHECK_SECONDS; solo cuenta como "vivo" mientras contesta.
"""
import ipaddress
import re
from typing import Any

import asyncio

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from api.auth import CurrentAdmin
from api.config import MODE, WORKER_TOKEN
from api.db import engine
from api.dispatch import LOCAL

router = APIRouter(prefix="/admin/workers", tags=["administración"])
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")  # rango de las IP 100.x.x.x de Tailscale

COLUMNS = ("id, host, port, label, active, status, last_seen_at, last_checked_at, load_active, load_max, "
           "gpu_name, last_error")


class WorkerIn(BaseModel):
    host: str
    port: int = 8000
    label: str | None = None


class WorkerPatch(BaseModel):
    active: bool


def clean_host(value: str) -> str:
    """Solo IP de Tailscale (100.64.0.0/10) o de esta misma computadora: no se aceptan destinos cualquiera."""
    host = value.strip()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        raise HTTPException(status_code=422, detail="Enter the worker's Tailscale IP address (like 100.x.x.x).") from None
    if address.version != 4 or not (address in TAILSCALE or address.is_loopback):
        raise HTTPException(status_code=422, detail="Only Tailscale addresses (100.64.0.0 – 100.127.255.255) are allowed.")
    return str(address)


def _out(row: Any, live: dict | None) -> dict:
    return {
        "id": row["id"], "host": row["host"], "port": row["port"], "label": row["label"] or "",
        "active": bool(row["active"]), "status": row["status"] if row["active"] else "paused",
        "lastSeenAt": row["last_seen_at"].isoformat() + "Z" if row["last_seen_at"] else None,
        "lastCheckedAt": row["last_checked_at"].isoformat() + "Z" if row["last_checked_at"] else None,
        "load": {"active": live["active"] if live else row["load_active"],
                 "max": live["max"] if live else row["load_max"]},
        "gpu": row["gpu_name"] or "", "error": row["last_error"] or "",
    }


def load_rows() -> list[dict]:
    """Lo que el coordinador necesita de la base: los workers activos (con el token compartido)."""
    with engine.connect() as db:
        rows = db.execute(text(f"SELECT {COLUMNS} FROM worker WHERE active = TRUE")).mappings().all()
    return [{**row, "token": WORKER_TOKEN or None} for row in rows]


def save_health(worker_id: int, info: dict) -> None:
    with engine.begin() as db:
        if info["online"]:
            db.execute(text("""
                UPDATE worker SET status = 'online', last_seen_at = UTC_TIMESTAMP(6), last_checked_at = UTC_TIMESTAMP(6),
                       load_active = :a, load_max = :m, gpu_name = :g, last_error = NULL WHERE id = :id
            """), {"a": info.get("active", 0), "m": max(info.get("max", 1), 1), "g": (info.get("gpu") or None), "id": worker_id})
        else:
            db.execute(text("""
                UPDATE worker SET status = 'offline', last_checked_at = UTC_TIMESTAMP(6), load_active = 0,
                       last_error = :e WHERE id = :id
            """), {"e": (info.get("error") or "")[:255], "id": worker_id})


def _coordinator(request: Request):
    return getattr(request.app.state, "coordinator", None)


def _listing(request: Request) -> dict:
    with engine.connect() as db:
        rows = db.execute(text(f"SELECT {COLUMNS} FROM worker ORDER BY id")).mappings().all()
    coordinator = _coordinator(request)
    live = coordinator.registry.snapshot() if coordinator else {}
    workers = [_out(row, live.get(f"w{row['id']}")) for row in rows]
    local = None
    if coordinator and LOCAL in coordinator.registry.targets:
        target = coordinator.registry.targets[LOCAL]
        local = {"status": "online" if target.online else "offline",
                 "load": {"active": live[LOCAL]["active"], "max": live[LOCAL]["max"]}, "gpu": target.gpu}
    return {
        "mode": MODE,
        "alive": sum(1 for w in workers if w["status"] == "online"),
        "total": len(workers),
        "central": local,
        "workers": workers,
    }


def _all_rows() -> list[dict]:
    with engine.connect() as db:
        return list(db.execute(text(f"SELECT {COLUMNS} FROM worker ORDER BY id")).mappings().all())


async def _check_now(request: Request, ids: list[int] | None = None) -> None:
    """Comprueba ya (sin esperar al ciclo) y anota el resultado. En modo local se usa un coordinador solo para esto."""
    coordinator = _coordinator(request) or request.app.state.checker
    rows = [r for r in await asyncio.to_thread(_all_rows) if ids is None or r["id"] in ids]
    coordinator.registry.sync_workers([{**r, "token": WORKER_TOKEN or None} for r in await asyncio.to_thread(_all_rows)])
    for row in rows:
        target = coordinator.registry.targets.get(f"w{row['id']}")
        if target is not None:  # los pausados no están en el registro
            await asyncio.to_thread(save_health, row["id"], await coordinator.check(target))


def _write(sql: str, params: dict) -> tuple[int, int]:
    with engine.begin() as db:
        result = db.execute(text(sql), params)
        return result.rowcount, result.lastrowid


def _exists(worker_id: int) -> bool:
    with engine.connect() as db:
        return bool(db.execute(text("SELECT 1 FROM worker WHERE id = :id"), {"id": worker_id}).scalar())


@router.get("")
async def list_workers(_: CurrentAdmin, request: Request) -> dict:
    return await asyncio.to_thread(_listing, request)


@router.post("", status_code=201)
async def add_worker(data: WorkerIn, _: CurrentAdmin, request: Request) -> dict:
    host = clean_host(data.host)
    if not 1 <= data.port <= 65535:
        raise HTTPException(status_code=422, detail="Enter a port between 1 and 65535.")
    label = (data.label or "").strip()[:80] or None
    if label and not re.match(r"^[\w .\-]+$", label):
        raise HTTPException(status_code=422, detail="The name can only use letters, numbers, spaces, dots and dashes.")
    try:
        _, worker_id = await asyncio.to_thread(
            _write, "INSERT INTO worker (host, port, label) VALUES (:h, :p, :l)", {"h": host, "p": data.port, "l": label})
    except IntegrityError:
        raise HTTPException(status_code=409, detail="That worker is already in the list.") from None
    await _check_now(request, [worker_id])
    return await asyncio.to_thread(_listing, request)


@router.delete("/{worker_id}", status_code=204)
async def remove_worker(worker_id: int, _: CurrentAdmin, request: Request) -> None:
    count, _id = await asyncio.to_thread(_write, "DELETE FROM worker WHERE id = :id", {"id": worker_id})
    if not count:
        raise HTTPException(status_code=404, detail="That worker does not exist.")
    coordinator = _coordinator(request)
    if coordinator:
        coordinator.registry.sync_workers(await asyncio.to_thread(load_rows))


@router.patch("/{worker_id}")
async def pause_worker(worker_id: int, data: WorkerPatch, _: CurrentAdmin, request: Request) -> dict:
    await asyncio.to_thread(_write, "UPDATE worker SET active = :a WHERE id = :id", {"a": data.active, "id": worker_id})
    if not await asyncio.to_thread(_exists, worker_id):
        raise HTTPException(status_code=404, detail="That worker does not exist.")
    coordinator = _coordinator(request)
    if coordinator:
        coordinator.registry.sync_workers(await asyncio.to_thread(load_rows))
    if data.active:
        await _check_now(request, [worker_id])
    return await asyncio.to_thread(_listing, request)


@router.post("/check")
async def check_all(_: CurrentAdmin, request: Request) -> dict:
    await _check_now(request)
    return await asyncio.to_thread(_listing, request)


@router.post("/{worker_id}/check")
async def check_one(worker_id: int, _: CurrentAdmin, request: Request) -> dict:
    if not await asyncio.to_thread(_exists, worker_id):
        raise HTTPException(status_code=404, detail="That worker does not exist.")
    await _check_now(request, [worker_id])
    return await asyncio.to_thread(_listing, request)
