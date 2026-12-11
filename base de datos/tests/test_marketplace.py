"""Marketplace: reglas puras (precio, estados, categorías, qué contacto se muestra), sin base de datos."""
import os
from datetime import datetime
from decimal import Decimal

import pytest
from fastapi import HTTPException

os.environ.setdefault("MYSQL_APP_PASSWORD", "no-se-usa")
_mode = os.environ.get("ONDRESSME_MODE")  # el conftest lo deja en "worker", que api.config no acepta
os.environ["ONDRESSME_MODE"] = "local"
from api import marketplace  # noqa: E402
from api.garments import TYPE_CODES  # noqa: E402
os.environ["ONDRESSME_MODE"] = _mode or "local"


@pytest.mark.parametrize("value,expected", [("45", "45"), ("45.5", "45.5"), ("0.01", "0.01"), (" 120.00 ", "120.00")])
def test_precios_validos(value, expected):
    assert marketplace.parse_price(value) == Decimal(expected)


@pytest.mark.parametrize("value", ["", "abc", "0", "-3", "1.234", "NaN", "Infinity", "1e400", "100000000"])
def test_precios_invalidos(value):
    with pytest.raises(HTTPException) as error:
        marketplace.parse_price(value)
    assert error.value.status_code == 422


def test_los_tres_estados_son_los_del_esquema():
    assert marketplace.STATUS_TO_DB == {"available": "published", "paused": "withdrawn", "sold": "sold"}
    assert {v: k for k, v in marketplace.STATUS_TO_DB.items()} == marketplace.STATUS_FROM_DB


def test_toda_prenda_del_closet_tiene_categoria():
    for code in TYPE_CODES.values():
        assert code in marketplace.CATEGORY_OF


def _row(**extra):
    row = {"id": "x", "title": "Blazer", "description": "d", "item_condition": "good", "price": Decimal("45.50"),
           "currency": "MXN", "status": "published", "created_at": datetime(2026, 1, 1), "updated_at": datetime(2026, 1, 2),
           "type_code": "blazer", "size": "M", "photos": 1, "shows_phone": True, "shows_email": True,
           "phone": "+5215512345678", "email": "a@b.co", "seller_id": "s", "username": "ana", "seller_name": "Ana", "is_store": 0}
    return {**row, **extra}


def test_la_salida_traduce_estado_categoria_y_contacto():
    out = marketplace._out(_row(status="withdrawn"), mine=True)
    assert out["status"] == "paused" and out["category"] == "Outerwear" and out["price"] == 45.5
    assert out["seller"]["phone"] == "+5215512345678" and out["seller"]["email"] == "a@b.co" and out["mine"] is True


def test_no_se_muestra_el_contacto_que_el_vendedor_oculta():
    out = marketplace._out(_row(shows_phone=False), mine=False)
    assert out["seller"]["phone"] is None and out["seller"]["email"] == "a@b.co"
    assert marketplace._out(_row(photos=0), mine=False)["hasPhoto"] is False


def test_marca_las_publicaciones_de_tiendas():
    assert marketplace._out(_row(is_store=1), mine=False)["seller"]["isStore"] is True
    assert marketplace._out(_row(), mine=False)["seller"]["isStore"] is False
