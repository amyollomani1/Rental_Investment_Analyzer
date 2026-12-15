import json

import httpx
import pytest

from analyzer.cli import _sample
from analyzer.hasdata import HasDataSource
from analyzer.ingest import SourceError

URL = "https://www.zillow.com/homedetails/1-Main-St/123_zpid/"


def source(handler, key="test-key"):
    return HasDataSource(key, transport=httpx.MockTransport(handler))


def test_sends_url_and_key():
    def handler(request):
        assert request.url.host == "api.hasdata.com"
        assert request.url.path == "/scrape/zillow/property"
        assert request.url.params["url"] == URL
        assert request.headers["x-api-key"] == "test-key"
        return httpx.Response(200, json={"anything": 1})

    assert source(handler).fetch_raw(URL) == {"anything": 1}


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(401), "API key"),
        (httpx.Response(403), "credits"),
        (httpx.Response(500), "HTTP 500"),
        (httpx.Response(200, json={"error": "not found"}), "not found"),
        (httpx.Response(200, text="<html>"), "invalid JSON"),
        (httpx.Response(200, json=[]), "isn't an object"),
    ],
)
def test_bad_responses_become_source_errors(response, message):
    with pytest.raises(SourceError, match=message):
        source(lambda _: response).fetch_raw(URL)


def test_network_failure():
    def handler(request):
        raise httpx.ConnectTimeout("slow")

    with pytest.raises(SourceError, match="could not reach"):
        source(handler).fetch_raw(URL)


def test_missing_key_makes_no_request():
    with pytest.raises(SourceError, match="HASDATA_API_KEY"):
        source(lambda _: pytest.fail("request sent"), key="").fetch_raw(URL)


def test_sample_saves_response_and_never_overwrites(tmp_path):
    output = tmp_path / "sample.json"
    assert _sample(source(lambda _: httpx.Response(200, json={"a": 1})), URL, output) == 0
    assert json.loads(output.read_text()) == {"a": 1}
    assert _sample(source(lambda _: pytest.fail("request sent")), URL, output) == 1
