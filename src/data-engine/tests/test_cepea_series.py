"""Tests for the CEPEA series workbook parser (full-history .xls files).

The fixtures are REAL workbooks downloaded from
``https://www.cepea.org.br/br/indicador/series/{commodity}.aspx?id={id}``
during the Phase B diagnosis (2026-12-28): the "series" endpoint answers
with an Excel 5.0 workbook (OLE2), never an HTML table — that is why the
first HTML-based backfill parsed zero rows. The fixtures are trimmed by
nature of the endpoint itself (one workbook per commodity) and are kept as
regression anchors: if CEPEA changes the layout, these tests fail.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from agrodata.collectors.cepea_series import (
    CepeaParseError,
    fetch_series_workbook,
    parse_series_workbook,
)

FIXTURES = Path(__file__).parent / "fixtures"
CAFE = FIXTURES / "cepea_series_cafe.xls"
ETANOL = FIXTURES / "cepea_series_etanol.xls"
SOJA = FIXTURES / "cepea_series_soja.xls"


def test_parse_workbook_reads_the_full_cafe_history() -> None:
    # The café workbook holds the whole published Arábica series since
    # 02/09/1996 — the acceptance proof of Phase B.
    samples = parse_series_workbook(CAFE.read_bytes(), "CAFE")

    assert len(samples) == 7548
    assert samples[0].timestamp == datetime(1996, 9, 2, tzinfo=UTC)
    assert samples[0].price == pytest.approx(123.09)
    assert samples[-1].timestamp == datetime(2026, 12, 23, tzinfo=UTC)
    assert samples[-1].price == pytest.approx(1737.0)
    assert all(sample.symbol == "CAFE" and sample.source == "ESALQ/CEPEA" for sample in samples)


def test_parse_workbook_reads_the_etanol_weekly_series() -> None:
    # Etanol publishes one row per week with 3-4 decimal prices: the typed
    # float cell removes the whole decimal-ambiguity problem.
    samples = parse_series_workbook(ETANOL.read_bytes(), "ETANOL")

    assert len(samples) == 1257
    assert samples[0].timestamp == datetime(2002, 11, 29, tzinfo=UTC)
    assert samples[0].price == pytest.approx(0.6842)
    assert samples[-1].timestamp == datetime(2026, 12, 23, tzinfo=UTC)
    assert samples[-1].price == pytest.approx(3.1175)


def test_parse_workbook_reads_the_soja_series() -> None:
    # The workbook has THREE columns (Data, R$, US$) — the parser must take
    # the BRL one (column index 1) and ignore the dollar column.
    samples = parse_series_workbook(SOJA.read_bytes(), "SOJA")

    assert len(samples) == 5182
    assert samples[0].timestamp == datetime(2006, 3, 13, tzinfo=UTC)
    assert samples[0].price == pytest.approx(27.66)
    assert samples[-1].price == pytest.approx(160.64)


def test_parse_workbook_rejects_non_excel_bytes() -> None:
    # The old failure mode: an HTML page (or any non-OLE2 payload) must be a
    # loud parse error, never a silent zero-row success.
    with pytest.raises(CepeaParseError, match="not a CEPEA series workbook"):
        parse_series_workbook(b"<html><body>erro</body></html>", "SOJA")


def test_parse_workbook_requires_the_data_header() -> None:
    # An OLE2 file without the "Data" header row is also rejected loudly.
    ole_without_table = CAFE.read_bytes()[:512]  # header sector only, no rows
    with pytest.raises(CepeaParseError):
        parse_series_workbook(ole_without_table, "CAFE")


class _FakeResponse:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.headers: dict[str, str] = {}

    def raise_for_status(self) -> None:
        return None


class _FakeSession:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.requested: dict[str, object] = {}

    def get(self, url: str, timeout: float, headers: dict[str, str]) -> _FakeResponse:
        self.requested = {"url": url, "timeout": timeout, "headers": headers}
        return _FakeResponse(self.content)


def test_fetch_series_workbook_returns_raw_bytes() -> None:
    session = _FakeSession(b"D0CF11E0A1B11AE1-fake-workbook")

    data = fetch_series_workbook(
        "https://www.cepea.org.br/br/indicador/series/cafe.aspx?id=23",
        session=session,  # type: ignore[arg-type]
        timeout_seconds=12.5,
    )

    assert data.startswith(b"D0CF")
    assert session.requested["timeout"] == 12.5
    headers = session.requested["headers"]
    assert isinstance(headers, dict)
    assert "agrodata-engine" in headers["User-Agent"]


def test_fetch_series_workbook_surfaces_http_errors() -> None:
    class _FailingResponse:
        content = b""

        def raise_for_status(self) -> None:
            msg = "503"
            raise AssertionError(msg)

    class _FailingSession:
        def get(self, url: str, timeout: float, headers: dict[str, str]) -> _FailingResponse:
            return _FailingResponse()

    with pytest.raises(AssertionError):
        fetch_series_workbook(
            "https://www.cepea.org.br/br/indicador/series/cafe.aspx?id=23",
            session=_FailingSession(),  # type: ignore[arg-type]
        )
