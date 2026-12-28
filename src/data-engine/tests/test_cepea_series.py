from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from agrodata.collectors.cepea_series import parse_series_number, parse_series_page

FIXTURES = Path(__file__).parent / "fixtures"
CAFE = FIXTURES / "cepea_series_cafe.html"
ETANOL = FIXTURES / "cepea_series_etanol.html"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("123.09", 123.09),
        ("1737", 1737.0),
        ("3.1175", 3.1175),
        ("117.3", 117.3),
        ("0.239", 0.239),
        ("0.861", 0.861),
        (" 123.09 ", 123.09),
    ],
)
def test_parse_series_number_reads_point_decimal(raw: str, expected: float) -> None:
    assert parse_series_number(raw) == pytest.approx(expected)


@pytest.mark.parametrize("raw", ["", "—", "abc", "123,09", "1.737.00"])
def test_parse_series_number_rejects_garbage(raw: str) -> None:
    # "123,09" is the daily-indicator format, not the series one;
    # two dots ("1.737.00") are impossible in either reading.
    assert parse_series_number(raw) is None


def test_parse_series_number_never_guesses_a_thousands_separator(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # A dot followed by exactly three digits is ambiguous: "1.737" may be a
    # thousands separator (1737) or a decimal (1.737). Skipping beats guessing.
    assert parse_series_number("1.737") is None
    assert "ambiguous" in caplog.text.lower()


def test_parse_page_reads_every_dated_row() -> None:
    samples = parse_series_page(CAFE.read_text(encoding="utf-8"), "CAFE")

    assert len(samples) == 6
    assert samples[0].timestamp == datetime(1996, 9, 2, tzinfo=UTC)
    assert samples[0].price == pytest.approx(123.09)
    assert samples[-1].timestamp == datetime(1996, 9, 9, tzinfo=UTC)
    assert samples[-1].price == pytest.approx(117.3)
    assert all(sample.symbol == "CAFE" and sample.source == "ESALQ/CEPEA" for sample in samples)


def test_parse_page_skips_rows_without_a_price() -> None:
    html = (
        "<table><tr><th>Data</th><th>&Agrave; vista R$</th></tr>"
        "<tr><td>02/01/2026</td><td>136.42</td></tr>"
        "<tr><td>05/01/2026</td><td>&mdash;</td></tr>"
        "<tr><td>06/01/2026</td><td>137.00</td></tr></table>"
    )

    samples = parse_series_page(html, "SOJA")

    assert [sample.timestamp.day for sample in samples] == [2, 6]


def test_parse_page_skips_ambiguous_values(caplog: pytest.LogCaptureFixture) -> None:
    html = (
        "<table><tr><td>02/01/2026</td><td>1.737</td></tr>"
        "<tr><td>05/01/2026</td><td>1737.00</td></tr></table>"
    )

    samples = parse_series_page(html, "CAFE")

    assert [sample.price for sample in samples] == [pytest.approx(1737.0)]
    assert "ambiguous" in caplog.text.lower()


def test_parse_page_reads_the_etanol_series_fixture() -> None:
    # The real etanol series page holds single weekly dates with 3- and
    # 4-decimal prices; the "0.239" style must be read as a decimal.
    samples = parse_series_page(ETANOL.read_text(encoding="utf-8"), "ETANOL")

    assert len(samples) == 3
    assert samples[0].timestamp == datetime(2002, 11, 29, tzinfo=UTC)
    assert samples[0].price == pytest.approx(0.6842)
    assert samples[2].price == pytest.approx(0.6926)


def test_parse_page_reads_weekly_ranges_by_their_end() -> None:
    # Range dates appear on the daily etanol indicator; the series parser
    # keeps the same capability (the range's END date is the timestamp).
    html = (
        "<table>"
        "<tr><td>19 - 22/10/2026</td><td>3.1175</td></tr>"
        "<tr><td>12 - 16/10/2026</td><td>3.1045</td></tr>"
        "</table>"
    )

    samples = parse_series_page(html, "ETANOL")

    assert samples[0].timestamp == datetime(2026, 10, 22, tzinfo=UTC)
    assert samples[0].price == pytest.approx(3.1175)


def test_parse_page_returns_empty_without_a_table() -> None:
    assert parse_series_page("<html><body>erro</body></html>", "SOJA") == []
