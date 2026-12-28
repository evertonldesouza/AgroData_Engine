from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from agrodata.collectors.ptax import PtaxCollector, parse_ptax

FIXTURE = Path(__file__).parent / "fixtures" / "ptax.json"


@pytest.fixture
def payload() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_parse_ptax_keeps_only_the_closing_quote_of_each_day(payload: dict) -> None:
    samples = parse_ptax(payload)

    # Two quotes on 22/12 (abertura + fechamento): the closing one wins.
    assert len(samples) == 2
    assert samples[0].price == pytest.approx(5.372)
    assert samples[1].price == pytest.approx(5.43)
    assert samples[0].timestamp == datetime(2026, 12, 22, 16, 5, 3, tzinfo=UTC)
    assert samples[1].timestamp == datetime(2026, 12, 23, 16, 10, 0, tzinfo=UTC)
    assert all(sample.symbol == "USD/BRL" and sample.source == "PTAX/BCB" for sample in samples)


def test_parse_ptax_reads_an_empty_period() -> None:
    assert parse_ptax({"value": []}) == []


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
            raise RuntimeError(f"HTTP {self.status}")


class _FakeSession:
    def __init__(self, response: _FakeResponse) -> None:
        self.response = response
        self.headers: dict[str, str] = {}
        self.urls: list[str] = []

    def get(self, url: str, timeout: float | None = None) -> _FakeResponse:
        self.urls.append(url)
        return self.response


def test_collector_returns_the_latest_closing_quote(payload: dict) -> None:
    session = _FakeSession(_FakeResponse(200, payload))
    collector = PtaxCollector(session=session, days=8)

    sample = collector.collect("USD/BRL")

    assert sample is not None
    assert sample.price == pytest.approx(5.43)
    assert sample.timestamp == datetime(2026, 12, 23, 16, 10, 0, tzinfo=UTC)
    assert "olinda.bcb.gov.br" in session.urls[0]
    assert "CotacaoDolarPeriodo" in session.urls[0]


def test_collector_is_honest_when_the_source_has_no_data() -> None:
    collector = PtaxCollector(session=_FakeSession(_FakeResponse(200, {"value": []})))

    assert collector.collect("USD/BRL") is None
