"""Collector for the Banco Central do Brasil PTAX dollar quotes (Olinda OData).

PTAX is the official reference exchange rate; the Olinda endpoint is public
and needs no API key. Two honesty rules carry over from the CEPEA collectors:

1. **Never guess a price.** A request failure or an unexpected payload returns
   ``None`` and is logged — a wrong number in the warehouse is worse than a
   missing one.
2. **One quote per day:** the PTAX bulletin publishes several quotes per
   day; the stored value is the *closing* quote (last bulletin of the day).
   The quote timestamps are Brasília time (Brazil has no DST since 2019), so
   they are converted to UTC with the fixed -3 offset.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta, timezone

import requests

from agrodata.schemas import PriceSample

logger = logging.getLogger(__name__)

PTAX_URL = (
    "https://olinda.bcb.gov.br/olinda/servico/PTAX/version/v1/odata/"
    "CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
)

SYMBOL = "USD/BRL"
SOURCE = "PTAX/BCB"
#: Brazil abolished DST in 2019, so the BRT offset is fixed.
_BRT = timezone(timedelta(hours=-3))


def parse_ptax(payload: object) -> list[PriceSample]:
    """Turn an Olinda ``CotacaoDolarPeriodo`` payload into daily samples.

    Keeps only the closing quote of each day, oldest first.
    """
    if not isinstance(payload, dict):
        return []
    rows = payload.get("value")
    if not isinstance(rows, list):
        return []

    closing: dict[str, float] = {}
    latest_when: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        when = row.get("cotacaoData")
        price = row.get("cotacaoVenda")
        if not isinstance(when, str) or when[:10].count("-") != 2:
            continue
        if not isinstance(price, (int, float)) or price <= 0:
            continue
        # ISO-ish strings sort lexicographically: the max is the last bulletin.
        if when >= latest_when.get(when[:10], ""):
            latest_when[when[:10]] = when
            closing[when[:10]] = float(price)

    samples: list[PriceSample] = []
    for day in sorted(closing):
        try:
            timestamp = datetime.strptime(latest_when[day][:19], "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=_BRT
            )
        except ValueError:
            logger.warning("Ignoring an impossible PTAX timestamp", extra={"raw": latest_when[day]})
            continue
        samples.append(
            PriceSample(
                symbol=SYMBOL,
                price=closing[day],
                timestamp=timestamp.astimezone(UTC),
                source=SOURCE,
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
            {"Accept": "application/json", "User-Agent": "agrodata-engine/3.3"}
        )

    def _url(self) -> str:
        start = datetime.now(tz=_BRT).date() - timedelta(days=self._days)
        end = datetime.now(tz=_BRT).date()
        query = (
            f"@dataInicial='{start:%d-%m-%Y}'"
            f"&@dataFinalCotacao='{end:%d-%m-%Y}'"
            "&$format=json&$top=200"
        )
        return f"{PTAX_URL}?{query}"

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
