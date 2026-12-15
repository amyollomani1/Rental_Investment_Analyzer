from decimal import Decimal

import pytest
from sqlalchemy import func, select

from analyzer.config import Assumptions
from analyzer.db import Property
from analyzer.ingest import SourceError, add_listings, zpid_from_url
from analyzer.listing import Listing


def link(zpid):
    return f"https://www.zillow.com/homedetails/1-Main-St/{zpid}_zpid/"


def record(zpid, **changes):
    return {
        "zpid": zpid,
        "address": "1 Main St",
        "city": "Austin",
        "state": "TX",
        "zip": "78701",
        "listing_url": link(zpid),
        "listing_price": 300000,
        "estimated_monthly_rent": 2400,
        "annual_property_tax": 5000,
        "annual_insurance": 1800,
        "hoa_monthly": 50,
        "raw": {"dummy": True},
        **changes,
    }


class FakeSource:
    name = "fake"

    def __init__(self, *records):
        self.records = {link(r["zpid"]): r for r in records}
        self.calls = []

    def fetch(self, url):
        self.calls.append(url)
        if url not in self.records:
            raise SourceError("no such listing")
        return Listing(**self.records[url])


def add(session, source, *urls, refresh=False):
    return [r.status for r in add_listings(session, source, urls, Assumptions(), refresh)]


def count(session):
    return session.scalar(select(func.count()).select_from(Property))


def test_adding_twice_stores_once_and_fetches_once(session):
    source = FakeSource(record("1"))
    assert add(session, source, link("1")) == ["added"]
    assert add(session, source, link("1")) == ["skipped"]
    assert count(session) == 1
    assert len(source.calls) == 1


def test_refresh_updates_the_stored_record(session):
    add(session, FakeSource(record("1")), link("1"))
    before = session.scalar(select(Property)).updated_at
    cheaper = FakeSource(record("1", listing_price=250000))
    assert add(session, cheaper, link("1"), refresh=True) == ["updated"]
    row = session.scalar(select(Property))
    assert count(session) == 1
    assert row.listing_price == Decimal("250000.00")
    assert row.updated_at > before


def test_same_property_twice_in_one_command_fetches_once(session):
    source = FakeSource(record("1"))
    assert add(session, source, link("1"), link("1"), refresh=True) == ["added", "skipped"]
    assert len(source.calls) == 1


def test_failures_do_not_stop_the_rest(session):
    source = FakeSource(record("1", listing_price=None), record("3"))
    urls = ["https://example.com/", link("1"), link("2"), link("3")]
    assert add(session, source, *urls) == ["failed", "failed", "failed", "added"]
    assert count(session) == 1


def test_data_for_another_property_is_rejected(session):
    source = FakeSource(record("1"))
    source.records[link("1")] = record("9")
    assert add(session, source, link("1")) == ["failed"]
    assert count(session) == 0


def test_missing_costs_are_defaulted_and_flagged(session):
    source = FakeSource(record("1", annual_insurance=None, hoa_monthly=None))
    add(session, source, link("1"))
    row = session.scalar(select(Property))
    assert row.annual_insurance == Decimal("1500.00")  # 0.5% of 300,000
    assert row.hoa_monthly == 0
    assert row.estimated_fields == ["annual_insurance", "hoa_monthly"]
    assert row.estimated_monthly_rent == 2400
    assert row.raw == {"dummy": True}


def test_zero_is_a_real_value_not_a_missing_one(session):
    add(session, FakeSource(record("1", hoa_monthly=0)), link("1"))
    assert session.scalar(select(Property)).estimated_fields == []


def test_zpid_from_url():
    assert zpid_from_url(link("31543731") + "?utm=x") == "31543731"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.zillow.com/austin-tx/",
        "https://zillow.com.example.com/homedetails/x/1_zpid/",
        "www.zillow.com/homedetails/x/1_zpid/",
    ],
)
def test_other_links_are_rejected(url):
    with pytest.raises(SourceError):
        zpid_from_url(url)
