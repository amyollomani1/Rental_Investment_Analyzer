import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from analyzer.config import Assumptions, Settings
from analyzer.hasdata import HasDataSource
from analyzer.ingest import SourceError, add_listings, zpid_from_url


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="analyzer")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="fetch and store properties from Zillow links")
    add.add_argument("urls", nargs="+", metavar="url")
    add.add_argument("--refresh", action="store_true", help="re-fetch links already stored")

    sample = commands.add_parser("sample", help="save one raw HasData response (10 credits)")
    sample.add_argument("url")
    sample.add_argument("output", type=Path)

    args = parser.parse_args(argv)
    settings = Settings()
    source = HasDataSource(settings.hasdata_api_key.get_secret_value())
    if args.command == "sample":
        return _sample(source, args.url, args.output)
    return _add(settings, source, args.urls, args.refresh)


def _add(settings: Settings, source: HasDataSource, urls: list[str], refresh: bool) -> int:
    failed = False
    try:
        with Session(create_engine(settings.database_url)) as session:
            for result in add_listings(session, source, urls, Assumptions(), refresh):
                failed = failed or result.status == "failed"
                print(f"{result.status:8} {result.url}\n         {result.detail}")
    except OperationalError:
        print(
            "Can't connect to the database. Is it running? (docker compose up -d db)",
            file=sys.stderr,
        )
        return 1
    except ProgrammingError as error:
        print(
            f"Database error; have you run `alembic upgrade head`?\n{error.orig}", file=sys.stderr
        )
        return 1
    return 1 if failed else 0


def _sample(source: HasDataSource, url: str, output: Path) -> int:
    # Check everything that can be checked before spending credits.
    if output.exists():
        print(f"{output} already exists", file=sys.stderr)
        return 1
    if not output.parent.is_dir():
        print(f"{output.parent} is not a folder", file=sys.stderr)
        return 1
    try:
        zpid_from_url(url)
        raw = source.fetch_raw(url)
    except SourceError as error:
        print(error, file=sys.stderr)
        return 1
    output.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n")
    print(f"Saved {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
