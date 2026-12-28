"""Collector protocol plus factory."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from agrodata.config import DEFAULT_SOURCE_LABELS, Settings
from agrodata.schemas import PriceSample


@runtime_checkable
class PriceCollector(Protocol):
    """A source of commodity prices."""

    name: str

    def collect(self, symbol: str) -> PriceSample | None:
        """Return a sample for ``symbol`` or ``None`` when the source has no data."""
        ...


def build_collector(settings: Settings) -> PriceCollector:
    """Instantiate the collector selected by ``DATA_SOURCE``.

    The stored ``Source`` is honest by construction: an unset ``SOURCE_LABEL``
    resolves to the collector's own default label, so a real CEPEA quote is
    never stored as simulated data.
    """
    label = settings.source_label or DEFAULT_SOURCE_LABELS[settings.data_source]

    if settings.data_source == "http":
        from agrodata.collectors.http import HttpCollector

        assert settings.commodity_api_url is not None  # validated in Settings
        return HttpCollector(
            base_url=settings.commodity_api_url,
            source_label=label,
            timeout_seconds=settings.http_timeout_seconds,
            max_retries=settings.max_retries,
            backoff_seconds=settings.retry_backoff_seconds,
        )

    if settings.data_source == "cepea":
        from agrodata.collectors.cepea import CEPEA_FALLBACK_URLS, CepeaCollector

        return CepeaCollector(
            urls=dict(CEPEA_FALLBACK_URLS),
            url_template=settings.cepea_url_template,
            source_label=label,
            timeout_seconds=settings.http_timeout_seconds,
            max_retries=settings.max_retries,
            backoff_seconds=settings.retry_backoff_seconds,
        )

    from agrodata.collectors.simulated import SimulatedCollector

    return SimulatedCollector(source_label=label, seed=settings.random_seed)


__all__ = ["PriceCollector", "build_collector"]
