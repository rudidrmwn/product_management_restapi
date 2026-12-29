from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

ID = BigInteger().with_variant(Integer, "sqlite")


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


class Timestamps:
    created_at: Mapped[datetime | None] = mapped_column(default=now)
    updated_at: Mapped[datetime | None] = mapped_column(default=now, onupdate=now)


class User(Timestamps, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(ID, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    email_verified_at: Mapped[datetime | None]
    password: Mapped[str] = mapped_column(String(255))
    remember_token: Mapped[str | None] = mapped_column(String(100))


class Token(Timestamps, Base):
    """Kompatibel dengan tabel Sanctum."""
    __tablename__ = "personal_access_tokens"
    id: Mapped[int] = mapped_column(ID, primary_key=True)
    tokenable_type: Mapped[str] = mapped_column(String(255))
    tokenable_id: Mapped[int] = mapped_column(ID)
    name: Mapped[str] = mapped_column(Text)
    token: Mapped[str] = mapped_column(String(64), unique=True)
    abilities: Mapped[str | None] = mapped_column(Text)
    last_used_at: Mapped[datetime | None]
    expires_at: Mapped[datetime | None]


class Product(Timestamps, Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(ID, primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    price: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(255))
    images: Mapped[list | None] = mapped_column(JSON)
    created_by: Mapped[str | None] = mapped_column(String(255))
    created_by_id: Mapped[int | None] = mapped_column(ID)
    updated_by: Mapped[str | None] = mapped_column(String(255))
    updated_by_id: Mapped[int | None] = mapped_column(ID)
