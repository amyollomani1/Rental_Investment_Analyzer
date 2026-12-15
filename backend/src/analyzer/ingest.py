import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal, Protocol
from urllib.parse import urlsplit

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from analyzer.config import Assumptions
from analyzer.db import Property
from analyzer.listing import Listing, fill_missing


class SourceError(Exception):
    """A listing could not be fetched. The message is shown to the user."""


class ListingSource(Protocol):
    name: str

    def fetch(self, url: str) -> Listing: ...


@dataclass(frozen=True)
class Result:
    url: str
    status: Literal["added", "updated", "skipped", "failed"]
    detail: str


def zpid_from_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or parts.hostname not in (
        "zillow.com",
        "www.zillow.com",
    ):
        raise SourceError("not a Zillow link")
    match = re.search(r"/(\d+)_zpid(?:/|$)", parts.path)
    if not match:
        raise SourceError("not a link to a single property (no zpid in it)")
    return match.group(1)


def add_listings(
    session: Session,
    source: ListingSource,
    urls: Iterable[str],
    assumptions: Assumptions,
    refresh: bool = False,
) -> Iterable[Result]:
    """Fetch and store each link, committing one at a time so a failure can't undo the others."""
    seen: set[str] = set()
    for url in urls:
        try:
            zpid = zpid_from_url(url)
            if zpid in seen:
                yield Result(url, "skipped", "same property listed twice")
                continue
            seen.add(zpid)

            stored = session.scalar(select(Property).where(Property.zpid == zpid))
            if stored and not refresh:
                yield Result(url, "skipped", "already stored, use --refresh to update it")
                continue

            listing = fill_missing(source.fetch(url), assumptions)
            if listing.zpid != zpid:
                raise SourceError(f"got data for a different property (zpid {listing.zpid})")
        except SourceError as error:
            yield Result(url, "failed", str(error))
            continue
        except ValidationError as error:
            fields = ", ".join(".".join(map(str, e["loc"])) for e in error.errors())
            yield Result(url, "failed", f"missing or invalid data: {fields}")
            continue

        row = stored or Property()
        for name, value in listing.model_dump().items():
            setattr(row, name, value)
        row.source = source.name
        session.add(row)
        session.commit()

        detail = listing.address
        if listing.estimated_fields:
            detail += f" (estimated: {', '.join(listing.estimated_fields)})"
        yield Result(url, "updated" if stored else "added", detail)
