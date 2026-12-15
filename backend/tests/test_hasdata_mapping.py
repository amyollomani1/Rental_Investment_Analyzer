import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from analyzer.config import Assumptions
from analyzer.db import Property
from analyzer.hasdata import HasDataSource, to_listing
from analyzer.ingest import SourceError, add_listings

FIXTURE = Path(__file__).parent / "fixtures" / "hasdata_townhouse.json"


@pytest.fixture
def raw():
    """A real HasData response, trimmed to the parts we read."""
    return json.loads(FIXTURE.read_text())


def test_maps_a_real_response(raw):
    listing = to_listing(raw)
    assert listing.model_dump(exclude={"raw"}) == {
        "zpid": "10274565",
        "address": "653 Gerhard St",
        "city": "Philadelphia",
        "state": "PA",
        "zip": "19128",
        "listing_url": "https://www.zillow.com/homedetails/"
        "653-Gerhard-St-Philadelphia-PA-19128/10274565_zpid/",
        "listing_price": 275000,
        "estimated_monthly_rent": 2763,
        "annual_property_tax": 4323,
        "annual_insurance": None,
        "hoa_monthly": 0,
        "estimated_fields": [],
        "estimated_market_value": 272500,
        "lat": 40.031742,
        "lng": -75.2086,
        "beds": 3,
        "baths": 2,
        "sqft": 1224,
        "year_built": 1940,
        "listed_date": date(2026, 12, 1),
    }
    assert listing.raw == raw


def test_tax_falls_back_to_latest_bill_then_unknown(raw):
    del raw["property"]["resoData"]["taxAnnualAmount"]
    raw["property"]["taxHistory"] = [
        {"time": 1, "taxPaid": 100},
        {"time": 3, "taxPaid": None},
        {"time": 2, "taxPaid": 200},
    ]
    assert to_listing(raw).annual_property_tax == 200
    raw["property"]["taxHistory"] = None
    assert to_listing(raw).annual_property_tax is None


@pytest.mark.parametrize("has_association", [True, None])
def test_hoa_is_unknown_unless_there_is_no_association(raw, has_association):
    raw["property"]["resoData"]["hasAssociation"] = has_association
    assert to_listing(raw).hoa_monthly is None


def test_lot_in_other_units_is_not_stored_as_sqft(raw):
    raw["property"]["area"]["livingAreaUnits"] = "Square Meters"
    assert to_listing(raw).sqft is None


def test_response_without_property():
    with pytest.raises(SourceError, match="no property data"):
        to_listing({"requestMetadata": {"status": "ok"}})


def add(session, raw):
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=raw))
    url = "https://www.zillow.com/homedetails/653-Gerhard-St/10274565_zpid/"
    return list(add_listings(session, HasDataSource("k", transport), [url], Assumptions()))


def test_response_to_database(session, raw):
    assert [r.status for r in add(session, raw)] == ["added"]
    row = session.scalar(select(Property))
    assert row.source == "hasdata"
    assert row.annual_insurance == Decimal("1375.00")  # 0.5% of 275,000
    assert row.estimated_fields == ["annual_insurance"]
    assert row.raw == raw


def test_missing_sections_fail_without_crashing(session, raw):
    raw["property"] = {"id": 10274565, "address": None, "zestimate": None}
    (result,) = add(session, raw)
    assert result.status == "failed"
    assert "listing_price" in result.detail
