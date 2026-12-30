from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import requests

from agrodata.collectors.ptax import PtaxCollector, parse_ptax

FIXTURE = Path(__file__).parent / "fixtures" / "ptax.json"


@pytest.fixture
def payload() -> list[dict[str, str]]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_parse_ptax_reads_one_sample_per_day(payload: list[dict[str, str]]) -> None:
    # SGS 10813 answers a JSON list with one closing value per day; the
    # quote is timestamped at the official close (13:00 BRT = 16:00 UTC).
    samples = parse_ptax(payload)

    assert len(samples) == 2
    assert samples[0].price == pytest.approx(5.372)
    assert samples[1].price == pytest.approx(5.43)
    assert samples[0].timestamp == datetime(2026, 12, 22, 16, 0, tzinfo=UTC)
    assert samples[1].timestamp == datetime(2026, 12, 23, 16, 0, tzinfo=UTC)
    assert all(sample.symbol == "USD/BRL" and sample.source == "PTAX/BCB" for sample in samples)


def test_parse_ptax_reads_numeric_values_too() -> None:
    # Some SGS answers return the value already as a number, not a string.
    samples = parse_ptax([{"data": "24/12/2026", "valor": 5.5}])

    assert len(samples) == 1
    assert samples[0].price == pytest.approx(5.5)


def test_parse_ptax_skips_rows_without_a_valid_quote() -> None:
    rows = [
        {"data": "22/12/2026", "valor": "5.372"},
        {"data": "23/12/2026", "valor": "abc"},
        {"data": "24/12/2026", "valor": "0"},
        {"data": "26/12/2026", "valor": "-1"},
        {"valor": "5.5"},
        {"data": "31/02/2026", "valor": "5.5"},
    ]

    samples = parse_ptax(rows)

    assert [sample.timestamp.day for sample in samples] == [22]


def test_parse_ptax_reads_an_empty_period() -> None:
    assert parse_ptax([]) == []


def test_parse_ptax_copes_with_an_unexpected_payload() -> None:
    assert parse_ptax({"detail": "nope"}) == []
    assert parse_ptax([1, 2, 3]) == []


class _FakeResponse:
    def __init__(self, status: int, body: object) -> None:
        self.status = status
        self._body = body

    def json(self) -> object:
        return self._body

    def raise_for_status(self) -> None:
        if self.status >= 400:
            raise requests.HTTPError(f"HTTP {self.status}")


class _FakeSession:
    def __init__(self, response: _FakeResponse) -> None:
        self.response = response
        self.headers: dict[str, str] = {}
        self.urls: list[str] = []

    def get(self, url: str, timeout: float | None = None) -> _FakeResponse:
        self.urls.append(url)
        return self.response


def test_collector_returns_the_latest_closing_quote(payload: list[dict[str, str]]) -> None:
    session = _FakeSession(_FakeResponse(200, payload))
    collector = PtaxCollector(session=session, days=8)

    sample = collector.collect("USD/BRL")

    assert sample is not None
    assert sample.price == pytest.approx(5.43)
    assert sample.timestamp == datetime(2026, 12, 23, 16, 0, tzinfo=UTC)
    assert "api.bcb.gov.br" in session.urls[0]
    assert "bcdata.sgs.10813" in session.urls[0]
    assert "dataInicial" in session.urls[0]


def test_collector_is_honest_when_the_source_has_no_data() -> None:
    collector = PtaxCollector(session=_FakeSession(_FakeResponse(200, [])))

    assert collector.collect("USD/BRL") is None


def test_collector_is_honest_when_the_source_rejects_the_call() -> None:
    # The Olinda OData endpoint answers 403 to datacenter IPs; the SGS host
    # could change policy too. A blocked call is a None, never a guess.
    collector = PtaxCollector(session=_FakeSession(_FakeResponse(403, "blocked")))

    assert collector.collect("USD/BRL") is None
