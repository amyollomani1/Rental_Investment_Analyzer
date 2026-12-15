from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from analyzer.config import Assumptions

CENT = Decimal("0.01")


class Listing(BaseModel):
    """A property listing in our own format, independent of where it came from."""

    zpid: str = Field(pattern=r"^\d+$")
    address: str = Field(min_length=1)
    city: str = Field(min_length=1)
    state: str = Field(min_length=1)
    zip: str = Field(min_length=1)
    listing_url: str
    listing_price: Decimal = Field(gt=0)

    # Filled from Assumptions when the source doesn't have them.
    estimated_monthly_rent: Decimal | None = Field(default=None, gt=0)
    annual_property_tax: Decimal | None = Field(default=None, ge=0)
    annual_insurance: Decimal | None = Field(default=None, ge=0)
    hoa_monthly: Decimal | None = Field(default=None, ge=0)
    estimated_fields: list[str] = Field(default_factory=list)

    estimated_market_value: Decimal | None = Field(default=None, gt=0)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    beds: float | None = Field(default=None, ge=0)
    baths: float | None = Field(default=None, ge=0)
    sqft: int | None = Field(default=None, gt=0)
    year_built: int | None = None
    listed_date: date | None = None

    raw: dict[str, Any]


def fill_missing(listing: Listing, assumptions: Assumptions) -> Listing:
    """Return a copy with missing cost fields defaulted and named in `estimated_fields`."""
    price = listing.listing_price
    defaults = {
        "estimated_monthly_rent": price * assumptions.monthly_rent_pct_of_price,
        "annual_property_tax": price * assumptions.annual_tax_pct_of_price,
        "annual_insurance": price * assumptions.annual_insurance_pct_of_price,
        "hoa_monthly": assumptions.hoa_monthly,
    }
    filled = {
        name: value.quantize(CENT)
        for name, value in defaults.items()
        if getattr(listing, name) is None
    }
    return listing.model_copy(update={**filled, "estimated_fields": sorted(filled)})
