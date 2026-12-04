"""`account`: how someone signs in. See docs/data-dictionary.md, section 3."""

from datetime import datetime

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import ID, UTC_DATETIME, Base, PublicUuid, SoftDelete, Timestamps

ACCOUNT_TYPES = ("personal", "store")


class Account(PublicUuid, Timestamps, SoftDelete, Base):
    __tablename__ = "account"
    __table_args__ = (
        # The name "type" becomes ck_account_type through the naming convention in base.py.
        CheckConstraint(f"type IN {ACCOUNT_TYPES}", name="type"),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True)
    type: Mapped[str] = mapped_column(String(10))
    # The backend saves it lowercase. The unique index also ignores case (utf8mb4_0900_ai_ci).
    email: Mapped[str] = mapped_column(String(254), unique=True)
    # Argon2id hash, never the password itself.
    password_hash: Mapped[str] = mapped_column(String(255))
    email_verified_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
    # Format +525512345678 (E.164: at most 15 digits plus "+").
    phone: Mapped[str | None] = mapped_column(String(16))
