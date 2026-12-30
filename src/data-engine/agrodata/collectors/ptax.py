"""Collector for the Banco Central do Brasil PTAX dollar quotes (SGS series).

PTAX is the official reference exchange rate. Phase B proved the Olinda
OData endpoint (``olinda.bcb.gov.br``) answers **403 to datacenter IPs**
(same result with a browser User-Agent), so GitHub Actions can never fetch
it. The same official value lives in the BCB's open-data API
(``api.bcb.gov.br``, SGS series **10813** — "Dólar/ptax dólar americano
venda", the daily closing rate) which does accept datacenter calls, so the
collector reads that series instead. Two honesty rules carry over from the
CEPEA collectors:

1. **Never guess a price.** A request failure or an unexpected payload
   returns ``None`` and is logged — a wrong number in the warehouse is
   worse than a missing one.
2. **One quote per day.** SGS 10813 publishes exactly one value per day
   (the closing rate). The sample is timestamped at the official close,
   13:00 Brasília (Brazil has no DST since 2019) = 16:00 UTC.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta, timezone

import requests

from agrodata.schemas import PriceSample

logger = logging.getLogger(__name__)

PTAX_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.10813/dados"

SYMBOL = "USD/BRL"
SOURCE = "PTAX/BCB"
#: Brazil abolished DST in 2019, so the BRT offset is fixed.
_BRT = timezone(timedelta(hours=-3))
#: The PTAX closing bulletin is fixed at 13:00 BRT.
_CLOSE_HOUR = 13


def _parse_date(text: object) -> datetime | None:
    """Parse the SGS ``dd/mm/yyyy`` date, or ``None`` for anything else."""
    if not isinstance(text, str):
        return None
    try:
        day, month, year = (int(part) for part in text.strip().split("/"))
    except ValueError:
        return None
    try:
        return datetime(year, month, day, _CLOSE_HOUR, tzinfo=_BRT)
    except ValueError:
        logger.warning("Ignoring an impossible PTAX date", extra={"raw": text})
        return None


def _parse_value(value: object) -> float | None:
    """Accept a string or numeric SGS value; anything else is skipped."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, str):
        try:
            price = float(value)
        except ValueError:
            return None
    elif isinstance(value, int | float):
        price = float(value)
    else:
        return None
    return price if price > 0 else None


def parse_ptax(payload: object) -> list[PriceSample]:
    """Turn an SGS series payload into daily closing samples, oldest first."""
    if not isinstance(payload, list):
        return []

    samples: list[PriceSample] = []
    for row in payload:
        if not isinstance(row, dict):
            continue
        timestamp = _parse_date(row.get("data"))
        price = _parse_value(row.get("valor"))
        if timestamp is None or price is None:
            continue
        samples.append(
            PriceSample(
                symbol=SYMBOL, price=price, timestamp=timestamp.astimezone(UTC), source=SOURCE
            )
        )
    return samples


class PtaxCollector:
    """Fetches the recent PTAX window and yields the latest closing quote."""

    name = "ptax"

    def __init__(
        self,
        *,
        days: int = 8,
        session: requests.Session | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self._days = max(1, days)
        self._timeout = timeout_seconds
        self._session = session or requests.Session()
        self._session.headers.update(
            {"Accept": "application/json", "User-Agent": "agrodata-engine/3.4"}
        )

    def _url(self) -> str:
        start = datetime.now(tz=_BRT).date() - timedelta(days=self._days)
        end = datetime.now(tz=_BRT).date()
        return f"{PTAX_URL}?formato=json&dataInicial={start:%d/%m/%Y}&dataFinal={end:%d/%m/%Y}"

    def collect(self, symbol: str) -> PriceSample | None:
        del symbol  # the collector always answers for USD/BRL
        try:
            response = self._session.get(self._url(), timeout=self._timeout)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            logger.error("PTAX request failed", extra={"error": str(exc)})
            return None

        samples = parse_ptax(payload)
        if not samples:
            logger.warning("PTAX returned no quotes for the window")
            return None
        return samples[-1]


__all__ = ["PTAX_URL", "SOURCE", "SYMBOL", "PtaxCollector", "parse_ptax"]
