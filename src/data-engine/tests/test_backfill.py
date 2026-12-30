from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select

from agrodata.backfill import run_backfill
from agrodata.config import Settings
from agrodata.models import CommodityPrice

FIXTURES = Path(__file__).parent / "fixtures"
SETTINGS = Settings(database_url="sqlite://")
CAFE_ROWS = 7548  # linhas de dados do workbook real de café (desde 02/09/1996)


@pytest.fixture
def fake_fetch():
    """Fetch fake: cada símbolo devolve o próprio workbook real de série."""

    def fetch(url: str, **_: object) -> bytes:
        for symbol in ("cafe", "etanol", "soja"):
            if f"series/{symbol}" in url:
                return (FIXTURES / f"cepea_series_{symbol}.xls").read_bytes()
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
    # Dois dias de 09/1996 já estão no banco; o resto da série entra.
    _seed(session_factory, "CAFE", 2, 3)

    report = run_backfill(SETTINGS, session_factory, symbols=("CAFE",), fetch=fake_fetch)

    assert report.inserted == CAFE_ROWS - 2
    assert report.skipped == 2
    assert report.errors == []
    assert _count(session_factory, "CAFE") == CAFE_ROWS


def test_backfill_is_idempotent(session_factory, fake_fetch) -> None:
    first = run_backfill(SETTINGS, session_factory, symbols=("CAFE",), fetch=fake_fetch)
    second = run_backfill(SETTINGS, session_factory, symbols=("CAFE",), fetch=fake_fetch)

    assert first.inserted == CAFE_ROWS
    assert second.inserted == 0
    assert second.skipped == CAFE_ROWS
    assert _count(session_factory, "CAFE") == CAFE_ROWS


def test_dry_run_reports_without_writing(session_factory, fake_fetch) -> None:
    _seed(session_factory, "CAFE", 2)

    report = run_backfill(
        SETTINGS, session_factory, symbols=("CAFE",), dry_run=True, fetch=fake_fetch
    )

    assert len(report.samples) == CAFE_ROWS - 1
    assert report.inserted == 0
    assert _count(session_factory, "CAFE") == 1


def test_unknown_symbol_fails_in_isolation(session_factory, fake_fetch) -> None:
    # LARANJA não tem série pública; CAFE não pode ser afetado pelo erro.
    report = run_backfill(SETTINGS, session_factory, symbols=("LARANJA", "CAFE"), fetch=fake_fetch)

    assert any(error.startswith("LARANJA") for error in report.errors)
    assert not report.ok
    assert report.inserted == CAFE_ROWS
    assert _count(session_factory, "CAFE") == CAFE_ROWS


def test_zero_samples_is_a_loud_error(session_factory) -> None:
    # A causa raiz da fase B: payload que não é um workbook (ex.: HTML de
    # bloqueio) precisa virar ERRO no relatório — nunca um run verde com
    # zero linhas inseridas.
    report = run_backfill(
        SETTINGS, session_factory, symbols=("CAFE",), fetch=lambda url, **_: b"<html>erro</html>"
    )

    assert any("CAFE" in error for error in report.errors)
    assert not report.ok
    assert report.inserted == 0
    assert _count(session_factory, "CAFE") == 0


def test_fetch_failure_is_recorded_and_isolated(session_factory) -> None:
    def failing_fetch(url: str, **_: object) -> bytes:
        msg = "connection refused"
        raise RuntimeError(msg)

    report = run_backfill(
        SETTINGS,
        session_factory,
        symbols=("CAFE", "SOJA"),
        fetch=failing_fetch,  # type: ignore[arg-type, arg-type]
    )

    assert len(report.errors) == 2
    assert not report.ok
    assert report.inserted == 0


def test_default_symbols_are_the_ones_with_a_public_series(session_factory, fake_fetch) -> None:
    # Sem --symbols, o backfill processa todas as commodities com série
    # (LARANJA fica de fora por não ter página pública de série).
    report = run_backfill(SETTINGS, session_factory, fetch=fake_fetch)

    processed = {sample.symbol for sample in report.samples}
    assert processed == {"CAFE", "ETANOL", "SOJA"}  # os 3 workbooks do teste
    assert "LARANJA" not in processed
