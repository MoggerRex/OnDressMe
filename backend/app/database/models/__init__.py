"""Aquí se importa cada modelo, para que Alembic vea todas las tablas.

Al agregar un archivo en esta carpeta, agrega su import abajo.
"""
from app.database.models.account import Account  # noqa: F401
from app.database.models.person import Person  # noqa: F401
from app.database.models.store import Store  # noqa: F401
from app.database.models.account_token import AccountToken  # noqa: F401
from app.database.models.account_session import AccountSession  # noqa: F401
from app.database.models.privacy_notice import PrivacyNotice  # noqa: F401
from app.database.models.consent import Consent  # noqa: F401
from app.database.models.avatar import Avatar  # noqa: F401
from app.database.models.color_catalog import ColorSeason, ColorVariant  # noqa: F401
from app.database.models.colorimetry import Colorimetry  # noqa: F401
from app.database.models.garment_catalog import Category, GarmentType, Occasion, Season, Size, Style  # noqa: F401
from app.database.models.garment import Garment  # noqa: F401
from app.database.models.outfit import Outfit, OutfitGarment  # noqa: F401
from app.database.models.listing import Listing, ListingPhoto  # noqa: F401
from app.database.models.favorite import FavoriteListing, FavoriteStore  # noqa: F401
from app.database.models.social import Friendship, Plan, PlanParticipant  # noqa: F401
