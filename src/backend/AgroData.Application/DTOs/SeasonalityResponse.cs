namespace AgroData.Application.DTOs;

/// <summary>
/// Monthly-return statistics of one calendar month, aggregated over every year
/// in the stored series.
/// </summary>
/// <param name="Month">Calendar month, 1–12.</param>
/// <param name="AvgPercent">Mean monthly return for the month, in percent.</param>
/// <param name="MedianPercent">Median monthly return for the month, in percent.</param>
/// <param name="Samples">Number of monthly returns aggregated for the month.</param>
public sealed record MonthStat(
    int Month,
    double AvgPercent,
    double MedianPercent,
    int Samples);

/// <summary>
/// Seasonality of a symbol: the monthly return (last quote of the month against
/// the last quote of the previous calendar month) aggregated per calendar month.
/// </summary>
/// <param name="Symbol">Ticker the analytics were computed for.</param>
/// <param name="Months">
/// Twelve slots, January to December; a month without observations is
/// <c>null</c> instead of a fabricated zero.
/// </param>
public sealed record SeasonalityResponse(
    string Symbol,
    IReadOnlyList<MonthStat?> Months);
