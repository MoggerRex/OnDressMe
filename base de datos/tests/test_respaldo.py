"""Seguridad del archivo de copia (sin Docker): solo entra lo permitido."""
import io
import tarfile

import pytest

pytest.importorskip("sqlalchemy")


@pytest.fixture
def snapshot(monkeypatch):
    monkeypatch.setenv("MYSQL_APP_PASSWORD", "x")
    monkeypatch.setenv("ONDRESSME_MODE", "local")
    from respaldo import snapshot
    return snapshot


def make_tar(path, members):
    with tarfile.open(path, "w") as tar:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))


def test_extrae_una_copia_valida(tmp_path, snapshot):
    make_tar(tmp_path / "a.tar", [("dump.sql", b"-- x"), ("almacenamiento/personas/u/avatar.glb", b"glTF")])
    out = tmp_path / "out"
    out.mkdir()
    snapshot._safe_extract(tmp_path / "a.tar", out)
    assert (out / "almacenamiento/personas/u/avatar.glb").read_bytes() == b"glTF"


@pytest.mark.parametrize("name", ["../fuera.txt", "/etc/passwd", "almacenamiento/../../fuera", "otra/cosa.txt"])
def test_rechaza_rutas_peligrosas(tmp_path, snapshot, name):
    make_tar(tmp_path / "a.tar", [("dump.sql", b"x"), (name, b"x")])
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(snapshot.SnapshotError):
        snapshot._safe_extract(tmp_path / "a.tar", out)


def test_rechaza_enlaces_y_copias_sin_dump(tmp_path, snapshot):
    with tarfile.open(tmp_path / "l.tar", "w") as tar:
        link = tarfile.TarInfo("almacenamiento/x")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
        tar.addfile(link)
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(snapshot.SnapshotError):
        snapshot._safe_extract(tmp_path / "l.tar", out)
    make_tar(tmp_path / "n.tar", [("almacenamiento/a", b"x")])
    with pytest.raises(snapshot.SnapshotError, match="dump.sql"):
        snapshot._safe_extract(tmp_path / "n.tar", out)
