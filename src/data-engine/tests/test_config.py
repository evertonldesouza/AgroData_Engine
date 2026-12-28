from __future__ import annotations

import pytest
from pydantic import ValidationError

from agrodata.config import (
    CEPEA_SERIES,
    CEPEA_URLS,
    DEFAULT_SOURCE_LABELS,
    DEFAULT_SYMBOLS,
    Settings,
)


def test_symbols_are_parsed_from_a_comma_separated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:secret@localhost:5432/db")
    monkeypatch.setenv("SYMBOLS", "soja, milho ,cafe")

    settings = Settings()

    assert settings.symbols == ("SOJA", "MILHO", "CAFE")


def test_default_symbols_are_used_when_env_is_blank() -> None:
    settings = Settings(database_url="postgresql://localhost/db", symbols="")
    assert settings.symbols == (
        "SOJA",
        "MILHO",
        "CAFE",
        "ACUCAR",
        "BOI",
        "ALGODAO",
        "TRIGO",
        "LARANJA",
        "ETANOL",
    )


def test_default_symbols_have_nine_commodities() -> None:
    assert DEFAULT_SYMBOLS == (
        "SOJA",
        "MILHO",
        "CAFE",
        "ACUCAR",
        "BOI",
        "ALGODAO",
        "TRIGO",
        "LARANJA",
        "ETANOL",
    )


def test_cepea_urls_cover_all_defaults() -> None:
    assert set(DEFAULT_SYMBOLS) <= set(CEPEA_URLS)
    assert all(url.startswith("https://www.cepea.esalq.usp.br/") for url in CEPEA_URLS.values())


def test_series_map_covers_every_commodity_with_a_public_series() -> None:
    expected = {
        "SOJA": ("soja.aspx", "id=92"),
        "MILHO": ("milho.aspx", "id=77"),
        "CAFE": ("cafe.aspx", "id=23"),
        "ACUCAR": ("acucar.aspx", "id=53"),
        "BOI": ("boi-gordo.aspx", "id=2"),
        "ALGODAO": ("algodao.aspx", "id=54"),
        "TRIGO": ("trigo.aspx", "id=178"),
        "ETANOL": ("etanol.aspx", "id=103"),
    }
    for symbol, (page, series_id) in expected.items():
        assert CEPEA_SERIES[symbol].endswith(f"series/{page}?{series_id}")

    # Verified on the live site: the citros page links no series for the
    # "Laranja Indústria" table the daily collector ingests.
    assert "LARANJA" not in CEPEA_SERIES


def test_default_source_is_cepea(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATA_SOURCE", raising=False)
    settings = Settings(database_url="postgresql://localhost/db", _env_file=None)
    assert settings.data_source == "cepea"


def test_source_label_defers_to_the_collector_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SOURCE_LABEL", raising=False)
    settings = Settings(database_url="postgresql://localhost/db", _env_file=None)

    assert settings.source_label is None
    assert DEFAULT_SOURCE_LABELS["cepea"] == "ESALQ/CEPEA"
    assert DEFAULT_SOURCE_LABELS["simulated"] == "Simulated Market Data"
    assert DEFAULT_SOURCE_LABELS["http"] == "AgroData API"


def test_password_is_masked_in_logs() -> None:
    settings = Settings(database_url="postgresql://user:supersecret@db:5432/agrodata")
    masked = settings.masked_database_url

    assert "supersecret" not in masked
    assert masked == "postgresql://user:***@db:5432/agrodata"


def test_http_source_requires_a_url() -> None:
    with pytest.raises(ValidationError, match="COMMODITY_API_URL"):
        Settings(database_url="postgresql://localhost/db", data_source="http")


def test_unknown_source_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(database_url="postgresql://localhost/db", data_source="carrier-pigeon")


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]
