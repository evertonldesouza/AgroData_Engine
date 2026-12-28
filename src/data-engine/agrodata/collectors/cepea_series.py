"""Parser for the CEPEA/ESALQ "price series" pages (full history).

Each commodity publishes its complete daily history in one page
(``/br/indicador/series/{commodity}.aspx?id={id}``), unlike the indicator
page that shows only the most recent rows. Two rules carry over from the
indicator parser, plus one that is specific to this format:

1. **Never guess a price.** Rows without a valid number are skipped and
   logged — a wrong number in the warehouse is worse than a missing one.
2. **Be verifiable offline** through fixtures, the same way as the daily
   indicator.
3. **Point-decimal numbers can be ambiguous.** The series pages write
   ``123.09`` (dot as decimal separator), and a dot followed by exactly
   three digits (``1.737``) could be a thousands separator (1737) or a
   decimal (1.737) — that case is skipped with a log line: skipping beats
   guessing. ``0.239`` is exempt: thousands grouping never starts with
   ``0.``, so it is always a decimal (real etanol series data relies on it).
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime

import requests

from agrodata.schemas import PriceSample

logger = logging.getLogger(__name__)

_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.IGNORECASE | re.DOTALL)
_CELL = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.IGNORECASE | re.DOTALL)
_TAGS = re.compile(r"<[^>]+>")
#: Single dates ("22/10/2026") and weekly ranges ("30/11 - 06/12/2026") both
#: work with ``search``: for a range it anchors on the END date.
_DATE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
#: Point-decimal numbers with 1, 2 or 4 decimals ("117.3", "123.09",
#: "3.1175") and bare integers ("1737"). Exactly three decimals after the
#: dot are special: "0.239" can only be a decimal (no one writes 239 with a
#: leading "0."), but "1.737" is genuinely ambiguous — see module docstring.
_DECIMAL = re.compile(r"^(\d+)\.(\d{1,2}|\d{4})$")
_LEADING_ZERO = re.compile(r"^0\.(\d{3})$")
_INTEGER = re.compile(r"^(\d+)$")
_AMBIGUOUS = re.compile(r"^[1-9]\d*\.\d{3}$")
_VALUE_COLUMN = 1


def parse_series_number(text: str) -> float | None:
    """Convert a series-page number into a float, or ``None`` when unsure.

    >>> parse_series_number("123.09")
    123.09
    >>> parse_series_number("1737")
    1737.0
    >>> parse_series_number("1.737") is None
    True
    """
    cleaned = text.strip().replace("\xa0", " ").replace(" ", "")
    if not cleaned or cleaned.count(".") > 1:
        return None

    decimal = _DECIMAL.match(cleaned)
    if decimal:
        return float(f"{decimal.group(1)}.{decimal.group(2)}")

    integer = _INTEGER.match(cleaned)
    if integer:
        return float(integer.group(1))

    # "0.239" is unambiguous: thousands grouping never starts with "0.".
    if _LEADING_ZERO.match(cleaned):
        return float(cleaned)

    if _AMBIGUOUS.match(cleaned):
        logger.warning(
            "Ambiguous series number skipped (thousands separator or decimal?)",
            extra={"raw": cleaned},
        )
    return None


def parse_series_page(html: str, symbol: str) -> list[PriceSample]:
    """Extract every dated, unambiguous price row from a series page."""
    samples: list[PriceSample] = []
    for row_html in _ROW.findall(html):
        cells = [_TAGS.sub("", cell).strip() for cell in _CELL.findall(row_html)]
        if len(cells) <= _VALUE_COLUMN:
            continue

        match = _DATE.search(cells[0])
        price = parse_series_number(cells[_VALUE_COLUMN])
        if not match or price is None or price <= 0:
            continue

        day, month, year = (int(part) for part in match.groups())
        try:
            timestamp = datetime(year, month, day, tzinfo=UTC)
        except ValueError:
            logger.debug("Ignoring an impossible date", extra={"symbol": symbol, "raw": cells[0]})
            continue

        samples.append(
            PriceSample(
                symbol=symbol.upper(),
                price=price,
                timestamp=timestamp,
                source="ESALQ/CEPEA",
            )
        )
    return samples


#: Same identification as the hourly collector: honest identification and a
#: contact point for the site's administrators.
_USER_AGENT = "agrodata-engine/3.3 (+https://github.com/evertonldesouza/AgroData_Engine)"


def fetch_series_page(
    url: str,
    *,
    session: requests.Session | None = None,
    timeout_seconds: float = 30.0,
) -> str:
    """Download a series page. Manual command: one attempt, no retry loop."""
    http = session or requests.Session()
    response = http.get(url, timeout=timeout_seconds, headers={"User-Agent": _USER_AGENT})
    response.raise_for_status()
    return response.text


def parse_file_series(path: str, symbol: str) -> list[PriceSample]:
    """Parse a saved series page. Used by ``agrodata verify-source --series``."""
    with open(path, encoding="utf-8") as handle:
        return parse_series_page(handle.read(), symbol)


__all__ = [
    "fetch_series_page",
    "parse_file_series",
    "parse_series_number",
    "parse_series_page",
]
