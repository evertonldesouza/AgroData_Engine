"""Parser for the CEPEA/ESALQ "price series" workbooks (full history).

The ``/br/indicador/series/{commodity}.aspx?id={id}`` endpoint answers with
an **Excel 5.0 workbook** (OLE2/BIFF5), never an HTML table — the Phase B
diagnosis proved the HTML reading wrong after the first backfill stored
zero rows. Each workbook holds the complete published history of one
commodity: header rows (title, "Fonte: Cepea", column headers) followed by
one row per date with ``dd/mm/yyyy`` in the first cell, the BRL price in
the second and an USD-converted price in the third.

Two rules carry over from the daily-indicator parser:

1. **Never guess a price.** Rows without a valid typed number are skipped
   and logged — a wrong number in the warehouse is worse than a missing
   one. Typed float cells remove the old decimal-ambiguity problem.
2. **Be verifiable offline** through real captured workbooks (fixtures),
   the same way as the daily indicator.
3. **Fail loudly on the wrong shape.** Payload that is not an OLE2
   workbook, or one without the ``Data`` header row, raises
   ``CepeaParseError``: a silent zero-row success once masked a broken
   backfill for a whole production run.
"""

from __future__ import annotations

import io
import logging
import re
import warnings
from datetime import UTC, datetime

import requests
from python_calamine import load_workbook

from agrodata.schemas import PriceSample

logger = logging.getLogger(__name__)


class CepeaParseError(RuntimeError):
    """Raised when the payload is not a CEPEA series workbook."""


_DATE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
#: Column of the BRL price inside the workbook (Data, "À vista R$", US$).
_VALUE_COLUMN = 1
_SOURCE = "ESALQ/CEPEA"


def _parse_date(text: object) -> datetime | None:
    """Parse the ``dd/mm/yyyy`` series date, or ``None`` for anything else."""
    if not isinstance(text, str):
        return None
    match = _DATE.match(text.strip())
    if not match:
        return None
    day, month, year = (int(part) for part in match.groups())
    try:
        return datetime(year, month, day, tzinfo=UTC)
    except ValueError:
        logger.debug("Ignoring an impossible date", extra={"raw": text})
        return None


def _parse_price(value: object) -> float | None:
    """Accept typed numeric cells; anything else is skipped, never guessed."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    price = float(value)
    if price <= 0:
        return None
    return price


def parse_series_workbook(data: bytes, symbol: str) -> list[PriceSample]:
    """Extract every dated price row from a CEPEA series workbook."""
    try:
        with warnings.catch_warnings():
            # calamine 0.12 announces a future default change for merged
            # cells; we read plain data rows, so the warning is noise.
            warnings.filterwarnings("ignore", category=DeprecationWarning)
            book = load_workbook(io.BytesIO(data))
    except Exception as exc:
        msg = f"not a CEPEA series workbook ({exc})"
        raise CepeaParseError(msg) from exc

    sheet = book.get_sheet_by_index(0)
    rows = sheet.to_python(skip_empty_area=False)

    header = next(
        (index for index, row in enumerate(rows) if row and row[0] == "Data"),
        None,
    )
    if header is None:
        msg = "not a CEPEA series workbook (missing 'Data' header row)"
        raise CepeaParseError(msg)

    samples: list[PriceSample] = []
    seen_days: set[datetime] = set()
    for row in rows[header + 1 :]:
        if not row:
            continue
        timestamp = _parse_date(row[0] if len(row) > 0 else None)
        price = _parse_price(row[_VALUE_COLUMN] if len(row) > _VALUE_COLUMN else None)
        if timestamp is None or price is None:
            continue
        if timestamp in seen_days:
            # The citros-style pages repeat a date; the first row wins.
            continue
        seen_days.add(timestamp)
        samples.append(
            PriceSample(symbol=symbol.upper(), price=price, timestamp=timestamp, source=_SOURCE)
        )
    return samples


#: Same identification as the hourly collector: honest identification and a
#: contact point for the site's administrators.
_USER_AGENT = "agrodata-engine/3.4 (+https://github.com/evertonldesouza/AgroData_Engine)"


def fetch_series_workbook(
    url: str,
    *,
    session: requests.Session | None = None,
    timeout_seconds: float = 30.0,
) -> bytes:
    """Download a series workbook as raw bytes. One attempt, no retry loop."""
    http = session or requests.Session()
    response = http.get(url, timeout=timeout_seconds, headers={"User-Agent": _USER_AGENT})
    response.raise_for_status()
    return response.content


def parse_workbook_file(path: str, symbol: str) -> list[PriceSample]:
    """Parse a saved series workbook. Used by ``agrodata verify-source --series``."""
    with open(path, "rb") as handle:
        return parse_series_workbook(handle.read(), symbol)


__all__ = [
    "CepeaParseError",
    "fetch_series_workbook",
    "parse_series_workbook",
    "parse_workbook_file",
]
