from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select

from agrodata.config import Settings
from agrodata.models import CommodityPrice
from agrodata.purge import run_purge

SETTINGS = Settings(database_url="sqlite://")


def _seed(session_factory) -> None:
    rows = [
        # 3 linhas simuladas (fase A) e 2 reais (CEPEA).
        ("CAFE", "Simulated Market Data", datetime(2026, 5, 11, 21, 53, tzinfo=UTC)),
        ("CAFE", "Simulated Market Data", datetime(2026, 5, 12, 5, 24, tzinfo=UTC)),
        ("SOJA", "Simulated Market Data", datetime(2026, 6, 1, 3, 0, tzinfo=UTC)),
        ("CAFE", "ESALQ/CEPEA", datetime(1996, 9, 2, tzinfo=UTC)),
        ("SOJA", "ESALQ/CEPEA", datetime(2006, 3, 13, tzinfo=UTC)),
    ]
    with session_factory() as session:
        session.add_all(
            [CommodityPrice(symbol=s, price=10.0, timestamp=t, source=src) for s, src, t in rows]
        )
        session.commit()


def _count(session_factory, source: str | None = None) -> int:
    with session_factory() as session:
        stmt = select(func.count()).select_from(CommodityPrice)
        if source:
            stmt = stmt.where(CommodityPrice.source == source)
        return int(session.execute(stmt).scalar_one())


def test_dry_run_counts_without_deleting(session_factory) -> None:
    _seed(session_factory)

    report = run_purge(
        SETTINGS, session_factory, source="Simulated Market Data", dry_run=True
    )

    assert report.deleted == 0
    assert report.matched == 3
    assert report.ok
    assert _count(session_factory, "Simulated Market Data") == 3
    assert _count(session_factory) == 5


def test_purge_removes_only_the_matching_source(session_factory) -> None:
    _seed(session_factory)

    report = run_purge(SETTINGS, session_factory, source="Simulated Market Data")

    assert report.deleted == 3
    assert report.ok
    assert _count(session_factory, "Simulated Market Data") == 0
    assert _count(session_factory) == 2


def test_purge_of_an_absent_source_is_a_clean_noop(session_factory) -> None:
    _seed(session_factory)

    report = run_purge(SETTINGS, session_factory, source="Fonte Inexistente")

    assert report.deleted == 0
    assert report.matched == 0
    assert report.ok
    assert _count(session_factory) == 5


def test_report_is_honest_about_scope(session_factory) -> None:
    _seed(session_factory)

    report = run_purge(SETTINGS, session_factory, source="ESALQ/CEPEA")

    assert report.deleted == 2
    assert report.source == "ESALQ/CEPEA"
    assert report.as_dict()["deleted"] == 2


@pytest.mark.parametrize("empty_source", ["", "   "])
def test_rejects_an_empty_source_label(session_factory, empty_source: str) -> None:
    with pytest.raises(ValueError, match="source must not be empty"):
        run_purge(SETTINGS, session_factory, source=empty_source)
