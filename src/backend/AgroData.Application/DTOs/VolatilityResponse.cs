namespace AgroData.Application.DTOs;

/// <summary>
/// Annualised volatility of a symbol, from the daily returns of its stored
/// series.
/// </summary>
/// <param name="Symbol">Ticker the analytics were computed for.</param>
/// <param name="DailyPercent">Standard deviation of the daily simple returns, in percent.</param>
/// <param name="AnnualizedPercent">
/// <see cref="VolatilityResponse.DailyPercent"/> scaled by √252 trading days.
/// </param>
/// <param name="Samples">Number of daily returns the statistics were computed from.</param>
public sealed record VolatilityResponse(
    string Symbol,
    double DailyPercent,
    double AnnualizedPercent,
    int Samples);
