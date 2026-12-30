"""Full-history backfill from the CEPEA "price series" pages.

The hourly collector ingests only the newest rows; this module fills the
warehouse with the complete published history, skipping every date that is
already stored. Running it twice is a no-op the second time (idempotency by
``(symbol, date)``) and an interrupted run simply resumes on the next one —
inserts are committed per chunk, so partial progress survives a failure.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from agrodata.collectors.cepea_series import fetch_series_workbook, parse_series_workbook
from agrodata.config import CEPEA_SERIES, Settings
from agrodata.db import TRANSIENT_ERRORS
from agrodata.models import CommodityPrice
from agrodata.schemas import PriceSample

logger = logging.getLogger(__name__)

#: Rows per commit: a full café series holds ~7k quotes, and one chunk lost
#: to a connection drop must not discard the whole run.
CHUNK_SIZE = 500


@dataclass(slots=True)
class BackfillReport:
    """Outcome of a backfill run."""

    started_at: datetime
    finished_at: datetime
    inserted: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    samples: list[PriceSample] = field(default_factory=list)

    @property
    def duration_ms(self) -> int:
        return int((self.finished_at - self.started_at).total_seconds() * 1000)

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict[str, object]:
        return {
            "startedAt": self.started_at.isoformat(),
            "finishedAt": self.finished_at.isoformat(),
            "durationMs": self.duration_ms,
            "inserted": self.inserted,
            "skipped": self.skipped,
            "errors": self.errors,
            "ok": self.ok,
        }


def _missing(session: Session, symbol: str, samples: list[PriceSample]) -> list[PriceSample]:
    """Samples whose date is neither stored nor duplicated inside the page."""
    stored = {
        timestamp.date()
        for timestamp in session.execute(
            select(CommodityPrice.timestamp).where(CommodityPrice.symbol == symbol)
        ).scalars()
    }
    missing: list[PriceSample] = []
    for sample in samples:
        day = sample.timestamp.date()
        if day in stored:
            continue
        # The citros-style pages repeat a date; the first row wins.
        stored.add(day)
        missing.append(sample)
    return missing


def _persist_chunk(
    session: Session,
    samples: list[PriceSample],
    *,
    attempts: int,
    backoff_seconds: float,
) -> None:
    """Insert one chunk, retrying transient connection failures."""

    def attempt() -> None:
        session.rollback()
        session.add_all(
            [
                CommodityPrice(
                    symbol=sample.symbol.upper(),
                    price=round(sample.price, 2),
                    timestamp=sample.timestamp,
                    source=sample.source,
                )
                for sample in samples
            ]
        )
        session.commit()

    write = retry(
        reraise=True,
        stop=stop_after_attempt(max(1, attempts)),
        wait=wait_exponential(multiplier=max(0.01, backoff_seconds), max=8),
        retry=retry_if_exception_type(TRANSIENT_ERRORS),
    )(attempt)
    write()


def _chunked(samples: list[PriceSample], size: int) -> Iterable[list[PriceSample]]:
    for start in range(0, len(samples), size):
        yield samples[start : start + size]


def run_backfill(
    settings: Settings,
    session_factory: sessionmaker[Session],
    *,
    symbols: tuple[str, ...] | None = None,
    dry_run: bool = False,
    fetch: Callable[..., bytes] = fetch_series_workbook,
) -> BackfillReport:
    """Fill the warehouse with the full published series of each symbol."""
    started = datetime.now(UTC)
    report = BackfillReport(started_at=started, finished_at=started)
    targets = [symbol.upper() for symbol in symbols] if symbols else list(CEPEA_SERIES)

    logger.info(
        "Backfill started",
        extra={"symbols": targets, "dryRun": dry_run},
    )

    with session_factory() as session:
        for symbol in targets:
            url = CEPEA_SERIES.get(symbol)
            if not url:
                report.errors.append(f"{symbol}: no public series page is mapped")
                continue

            try:
                data = fetch(url)
                samples = parse_series_workbook(data, symbol)
            except Exception as exc:  # defensive: one page must not kill the run
                logger.exception("Series fetch/parse failed", extra={"symbol": symbol})
                report.errors.append(f"{symbol}: {exc}")
                continue

            if not samples:
                # Honesty gate: a series page that yields zero rows once
                # masked a broken backfill behind a green run.
                report.errors.append(f"{symbol}: series workbook yielded no samples")
                continue

            missing = _missing(session, symbol, samples)
            report.samples.extend(missing)
            report.skipped += len(samples) - len(missing)

            if dry_run or not missing:
                continue

            for chunk in _chunked(missing, CHUNK_SIZE):
                try:
                    _persist_chunk(
                        session,
                        chunk,
                        attempts=settings.db_connect_attempts,
                        backoff_seconds=settings.db_retry_backoff_seconds,
                    )
                except TRANSIENT_ERRORS as exc:
                    logger.exception("Persisting backfill chunk failed", extra={"symbol": symbol})
                    report.errors.append(f"database {symbol}: {exc}")
                    break
                report.inserted += len(chunk)

    report.finished_at = datetime.now(UTC)
    logger.info("Backfill finished", extra=report.as_dict())
    return report


__all__ = ["BackfillReport", "run_backfill"]
