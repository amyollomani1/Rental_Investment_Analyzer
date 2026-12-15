"""Zillow listings via HasData. Docs: https://docs.hasdata.com/apis/zillow/property"""

from typing import Any

import httpx

from analyzer.ingest import SourceError
from analyzer.listing import Listing

ENDPOINT = "https://api.hasdata.com/scrape/zillow/property"
TIMEOUT_SECONDS = 300  # recommended by HasData

ERRORS = {
    400: "HasData could not read the Zillow page",
    401: "HasData rejected the API key",
    403: "HasData API credits are used up",
    422: "HasData rejected the link",
    429: "HasData concurrency limit reached, try again shortly",
    504: "the Zillow page took too long to load",
}


class HasDataSource:
    name = "hasdata"

    def __init__(self, api_key: str, transport: httpx.BaseTransport | None = None):
        self._api_key = api_key
        self._transport = transport

    def fetch(self, url: str) -> Listing:
        return to_listing(self.fetch_raw(url))

    def fetch_raw(self, url: str) -> dict[str, Any]:
        """Return HasData's JSON unchanged. Costs 10 credits when it succeeds."""
        if not self._api_key:
            raise SourceError("HASDATA_API_KEY is not set; add it to .env in the repo root")
        try:
            with httpx.Client(timeout=TIMEOUT_SECONDS, transport=self._transport) as client:
                response = client.get(
                    ENDPOINT, params={"url": url}, headers={"x-api-key": self._api_key}
                )
        except httpx.HTTPError as error:
            raise SourceError(f"could not reach HasData ({type(error).__name__})") from error

        if response.status_code != 200:
            reason = ERRORS.get(response.status_code, "unexpected HasData error")
            raise SourceError(f"{reason} (HTTP {response.status_code})")
        try:
            body = response.json()
        except ValueError as error:
            raise SourceError("HasData returned invalid JSON") from error
        if not isinstance(body, dict):
            raise SourceError("HasData returned JSON that isn't an object")
        # HasData answers 200 with an `error` message when the listing doesn't exist.
        if body.get("error"):
            raise SourceError(f"HasData: {body['error']}")
        return body


def to_listing(raw: dict[str, Any]) -> Listing:
    """Map a HasData response to a Listing. Missing values stay None for `fill_missing`."""
    prop = raw.get("property")
    if not isinstance(prop, dict):
        raise SourceError("HasData returned no property data")
    address = prop.get("address") or {}
    area = prop.get("area") or {}
    geo = prop.get("geo") or {}
    zestimate = prop.get("zestimate") or {}
    facts = prop.get("resoData") or {}

    return Listing(
        zpid=str(prop.get("id")),
        address=address.get("street"),
        city=address.get("city"),
        state=address.get("state"),
        zip=address.get("zipcode"),
        listing_url=prop.get("url"),
        listing_price=prop.get("price"),
        estimated_monthly_rent=zestimate.get("rentZestimate"),
        annual_property_tax=_annual_tax(prop, facts),
        # No insurance field has been seen in a response.
        annual_insurance=None,
        # False means there is no HOA, so $0 is a fact. Otherwise the fee is unknown.
        # TODO(FEAT-01): map the fee once we have a sample of a property with an HOA.
        hoa_monthly=0 if facts.get("hasAssociation") is False else None,
        estimated_market_value=zestimate.get("zestimate"),
        lat=geo.get("latitude"),
        lng=geo.get("longitude"),
        beds=prop.get("beds"),
        baths=prop.get("baths"),
        sqft=area.get("livingArea") if area.get("livingAreaUnits") == "Square Feet" else None,
        year_built=prop.get("yearBuilt"),
        listed_date=prop.get("datePosted"),
        raw=raw,
    )


def _annual_tax(prop: dict[str, Any], facts: dict[str, Any]) -> float | None:
    """The listing's current tax, or else the most recent bill in the tax history."""
    if facts.get("taxAnnualAmount") is not None:
        return facts["taxAnnualAmount"]
    bills = [b for b in prop.get("taxHistory") or [] if b.get("taxPaid") is not None]
    return max(bills, key=lambda b: b.get("time") or 0)["taxPaid"] if bills else None
