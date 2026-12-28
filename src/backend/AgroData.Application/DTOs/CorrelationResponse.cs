namespace AgroData.Application.DTOs;

/// <summary>
/// Pearson correlation between the daily returns of a commodity and of
/// USD/BRL, joined by calendar day.
/// </summary>
/// <param name="Symbol">Ticker the analytics were computed for.</param>
/// <param name="Correlation">
/// Pearson coefficient in [-1, 1], or <c>null</c> when the answer would be
/// statistically meaningless.
/// </param>
/// <param name="Samples">Overlapping daily returns used.</param>
/// <param name="MinimumSamples">Overlap required to publish a coefficient.</param>
/// <param name="Reason">
/// Why <see cref="Correlation"/> is <c>null</c> (insufficient overlap or a
/// constant series); <c>null</c> when a coefficient is present.
/// </param>
public sealed record CorrelationResponse(
    string Symbol,
    double? Correlation,
    int Samples,
    int MinimumSamples,
    string? Reason);
