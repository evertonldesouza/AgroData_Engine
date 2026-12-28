from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select

from agrodata.backfill import run_backfill
from agrodata.config import Settings
from agrodata.models import CommodityPrice

FIXTURES = Path(__file__).parent / "fixtures"
CAFE_HTML = FIXTURES / "cepea_series_cafe.html"
SETTINGS = Settings(database_url="sqlite://")


@pytest.fixture
def fake_fetch():
    """Fetch fake: cada símbolo lê a própria fixture de série."""

    def fetch(url: str, **_: object) -> str:
        for symbol in ("cafe", "etanol", "soja"):
            if f"series/{symbol}" in url:
                return (FIXTURES / f"cepea_series_{symbol}.html").read_text(encoding="utf-8")
        raise AssertionError(f"url inesperada no teste: {url}")

    return fetch


def _seed(session_factory, symbol: str, *days: int) -> None:
    with session_factory() as session:
        session.add_all(
            [
                CommodityPrice(
                    symbol=symbol,
                    price=100.0 + day,
                    timestamp=datetime(1996, 9, day, 12, 0, tzinfo=UTC),
                    source="ESALQ/CEPEA",
                )
                for day in days
            ]
        )
        session.commit()


def _count(session_factory, symbol: str | None = None) -> int:
    with session_factory() as session:
        stmt = select(func.count()).select_from(CommodityPrice)
        if symbol:
            stmt = stmt.where(CommodityPrice.symbol == symbol)
        return int(session.execute(stmt).scalar_one())


def test_inserts_only_the_missing_dates(session_factory, fake_fetch) -> None:
    # A série de café da fixture tem 6 dias (2..6 e 9/09); 2 já estão no banco.
    _seed(session_factory, "CAFE", 2, 3)

    report = run_backfill(SETTINGS, session_factory, symbols=("CAFE",), fetch=fake_fetch)

    assert report.inserted == 4
    assert report.skipped == 2
    assert report.errors == []
    assert _count(session_factory, "CAFE") == 6


def test_backfill_is_idempotent(session_factory, fake_fetch) -> None:
    first = run_backfill(SETTINGS, session_factory, symbols=("CAFE",), fetch=fake_fetch)
    second = run_backfill(SETTINGS, session_factory, symbols=("CAFE",), fetch=fake_fetch)

    assert first.inserted == 6
    assert second.inserted == 0
    assert second.skipped == 6
    assert _count(session_factory, "CAFE") == 6


def test_dry_run_reports_without_writing(session_factory, fake_fetch) -> None:
    _seed(session_factory, "CAFE", 2)

    report = run_backfill(
        SETTINGS, session_factory, symbols=("CAFE",), dry_run=True, fetch=fake_fetch
    )

    assert len(report.samples) == 5
    assert report.inserted == 0
    assert _count(session_factory, "CAFE") == 1


def test_unknown_symbol_fails_in_isolation(session_factory, fake_fetch) -> None:
    # LARANJA não tem série pública; CAFE não pode ser afetado pelo erro.
    report = run_backfill(SETTINGS, session_factory, symbols=("LARANJA", "CAFE"), fetch=fake_fetch)

    assert any(error.startswith("LARANJA") for error in report.errors)
    assert not report.ok
    assert report.inserted == 6
    assert _count(session_factory, "CAFE") == 6


def test_duplicate_dates_within_a_page_keep_the_first(session_factory, fake_fetch) -> None:
    html = (
        "<table>"
        "<tr><td>02/01/2026</td><td>136.42</td></tr>"
        "<tr><td>02/01/2026</td><td>999.99</td></tr>"
        "</table>"
    )

    def fetch(url: str, **_: object) -> str:
        return html

    report = run_backfill(SETTINGS, session_factory, symbols=("CAFE",), fetch=fetch)

    assert report.inserted == 1
    assert _count(session_factory, "CAFE") == 1
    with session_factory() as session:
        stored = session.execute(
            select(CommodityPrice.price).where(CommodityPrice.symbol == "CAFE")
        ).scalar_one()
    assert stored == pytest.approx(136.42)


def test_default_symbols_are_the_ones_with_a_public_series(session_factory, fake_fetch) -> None:
    # Sem --symbols, o backfill processa todas as commodities com série
    # (LARANJA fica de fora por não ter página pública de série).
    report = run_backfill(SETTINGS, session_factory, fetch=fake_fetch)

    processed = {sample.symbol for sample in report.samples}
    assert processed == {"CAFE", "ETANOL", "SOJA"}  # as 3 fixtures do teste
    assert "LARANJA" not in processed
