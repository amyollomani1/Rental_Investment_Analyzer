from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, Numeric, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

Money = Numeric(14, 2)


class Base(DeclarativeBase):
    pass


class Property(Base):
    __tablename__ = "properties"

    id: Mapped[int] = mapped_column(primary_key=True)
    zpid: Mapped[str] = mapped_column(unique=True)
    source: Mapped[str]
    address: Mapped[str]
    city: Mapped[str]
    state: Mapped[str]
    zip: Mapped[str]
    listing_url: Mapped[str]
    listing_price: Mapped[Decimal] = mapped_column(Money)
    estimated_monthly_rent: Mapped[Decimal] = mapped_column(Money)
    annual_property_tax: Mapped[Decimal] = mapped_column(Money)
    annual_insurance: Mapped[Decimal] = mapped_column(Money)
    hoa_monthly: Mapped[Decimal] = mapped_column(Money)
    estimated_fields: Mapped[list[str]] = mapped_column(JSONB)
    estimated_market_value: Mapped[Decimal | None] = mapped_column(Money)
    lat: Mapped[float | None]
    lng: Mapped[float | None]
    beds: Mapped[float | None]
    baths: Mapped[float | None]
    sqft: Mapped[int | None]
    year_built: Mapped[int | None]
    listed_date: Mapped[date | None]
    raw: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
