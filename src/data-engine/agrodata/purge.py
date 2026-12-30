"""Remove warehouse rows by source label.

The Phase A demo seeded the warehouse with deterministic "Simulated Market
Data" quotes and the pre-#61 hourly cron kept writing them. They pollute
the analytics (a constant price kills the volatility/correlation math) and
hide behind real CEPEA rows in the same table. This module removes every
row of one source label in a single transaction, with a dry-run mode that
only counts — the destructive call must be an explicit one.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from agrodata.config import Settings
from agrodata.db import TRANSIENT_ERRORS
from agrodata.models import CommodityPrice

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class PurgeReport:
    """Outcome of one purge run."""

    started_at: datetime
    finished_at: datetime
    source: str
    matched: int = 0
    deleted: int = 0
    dry_run: bool = False

    @property
    def duration_ms(self) -> int:
        return int((self.finished_at - self.started_at).total_seconds() * 1000)

    @property
    def ok(self) -> bool:
        return True

    def as_dict(self) -> dict[str, object]:
        return {
            "startedAt": self.started_at.isoformat(),
            "finishedAt": self.finished_at.isoformat(),
            "source": self.source,
            "matched": self.matched,
            "deleted": self.deleted,
            "dryRun": self.dry_run,
            "ok": self.ok,
        }


def run_purge(
    settings: Settings,
    session_factory: sessionmaker[Session],
    *,
    source: str,
    dry_run: bool = False,
) -> PurgeReport:
    """Delete every row whose ``source`` matches ``source`` (exact match)."""
    started = datetime.now(UTC)
    if not source or not source.strip():
        msg = "source must not be empty"
        raise ValueError(msg)

    label = source.strip()
    logger.info("Purge started", extra={"source": label, "dryRun": dry_run})

    with session_factory() as session:
        matched = int(
            session.execute(
                select(func.count())
                .select_from(CommodityPrice)
                .where(CommodityPrice.source == label)
            ).scalar_one()
        )

        if matched and not dry_run:
            def attempt() -> None:
                session.execute(
                    delete(CommodityPrice).where(CommodityPrice.source == label)
                )
                session.commit()

            write = retry(
                reraise=True,
                stop=stop_after_attempt(max(1, settings.db_connect_attempts)),
                wait=wait_exponential(
                    multiplier=max(0.01, settings.db_retry_backoff_seconds), max=8
                ),
                retry=retry_if_exception_type(TRANSIENT_ERRORS),
            )(attempt)
            write()

    deleted = 0 if dry_run else matched
    report = PurgeReport(
        started_at=started,
        finished_at=datetime.now(UTC),
        source=label,
        matched=matched,
        deleted=deleted,
        dry_run=dry_run,
    )
    logger.info("Purge finished", extra=report.as_dict())
    return report


__all__ = ["PurgeReport", "run_purge"]
