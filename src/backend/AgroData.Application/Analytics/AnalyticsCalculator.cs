using AgroData.Application.DTOs;

namespace AgroData.Application.Analytics;

/// <summary>
/// Pure analytics over stored price series — no clock, no repository, no I/O:
/// the service feeds series in, the calculator answers, tests seed known
/// numbers.
/// </summary>
/// <remarks>
/// The observation window is anchored at the newest quote of the series, not at
/// wall-clock time: backfilled histories may end weeks before "today", and
/// anchoring on the data keeps the metrics meaningful and the tests
/// deterministic. A return needs a previous day with quotes, so weekends and
/// holidays simply produce no return.
/// </remarks>
public static class AnalyticsCalculator
{
    /// <summary>Smallest window accepted for volatility and correlation, in days.</summary>
    public const int MinWindowDays = 5;

    /// <summary>Largest window accepted for volatility and correlation, in days.</summary>
    public const int MaxWindowDays = 500;

    /// <summary>Overlapping daily returns required to publish a correlation.</summary>
    public const int MinimumSamples = 30;

    /// <summary>Symbol of the exchange-rate series used as the correlation counterpart.</summary>
    public const string FxSymbol = "USD/BRL";

    private const double TradingDaysPerYear = 252.0;

    /// <summary>Clamps the requested window to the supported range.</summary>
    public static int ClampDays(int days) => Math.Clamp(days, MinWindowDays, MaxWindowDays);

    /// <summary>
    /// One return per calendar day: the last quote of each day, then the
    /// relative change against the previous day with quotes.
    /// </summary>
    /// <param name="series">Price series; the order is normalised internally.</param>
    /// <returns>Chronological returns, the day being the day of the newer quote.</returns>
    public static IReadOnlyList<(DateTime Day, double Return)> DailyReturns(
        IReadOnlyList<PricePointResponse> series)
    {
        ArgumentNullException.ThrowIfNull(series);

        var lastOfDay = new Dictionary<DateTime, double>();
        foreach (var point in series.OrderBy(point => point.Timestamp))
        {
            lastOfDay[point.Timestamp.Date] = point.Price; // the last quote of the day wins
        }

        var days = lastOfDay.Keys.OrderBy(day => day).ToList();
        var returns = new List<(DateTime, double)>(Math.Max(0, days.Count - 1));
        for (var index = 1; index < days.Count; index++)
        {
            returns.Add((days[index], lastOfDay[days[index]] / lastOfDay[days[index - 1]] - 1.0));
        }

        return returns;
    }

    /// <summary>
    /// Annualised volatility of the daily returns inside the window, or
    /// <c>null</c> when the window holds fewer than two returns.
    /// </summary>
    public static VolatilityResponse? Volatility(
        string symbol,
        IReadOnlyList<PricePointResponse> series,
        int days)
    {
        ArgumentNullException.ThrowIfNull(series);

        var returns = WindowedReturns(series, ClampDays(days));
        if (returns.Count < 2)
        {
            return null;
        }

        var sigma = SampleStandardDeviation(returns.Select(item => item.Return).ToList());
        return new VolatilityResponse(
            Symbol: symbol,
            DailyPercent: sigma * 100.0,
            AnnualizedPercent: sigma * Math.Sqrt(TradingDaysPerYear) * 100.0,
            Samples: returns.Count);
    }

    /// <summary>
    /// Monthly-return seasonality per calendar month, or <c>null</c> when no
    /// monthly return exists (a single month of data cannot produce one).
    /// </summary>
    public static SeasonalityResponse? Seasonality(
        string symbol,
        IReadOnlyList<PricePointResponse> series)
    {
        ArgumentNullException.ThrowIfNull(series);
        if (series.Count == 0)
        {
            return null;
        }

        var lastOfMonth = new Dictionary<int, double>(); // key: year * 12 + (month - 1)
        foreach (var point in series.OrderBy(point => point.Timestamp))
        {
            lastOfMonth[MonthIndex(point.Timestamp)] = point.Price;
        }

        var returnsByMonth = new Dictionary<int, List<double>>();
        foreach (var index in lastOfMonth.Keys.OrderBy(index => index))
        {
            if (!lastOfMonth.TryGetValue(index - 1, out var previous))
            {
                continue; // the previous calendar month has no quote: no monthly return
            }

            var monthly = lastOfMonth[index] / previous - 1.0;
            var month = (index % 12) + 1;
            if (!returnsByMonth.TryGetValue(month, out var samples))
            {
                samples = [];
                returnsByMonth[month] = samples;
            }

            samples.Add(monthly);
        }

        if (returnsByMonth.Count == 0)
        {
            return null;
        }

        var months = new List<MonthStat?>(capacity: 12);
        for (var month = 1; month <= 12; month++)
        {
            if (!returnsByMonth.TryGetValue(month, out var observed) || observed.Count == 0)
            {
                months.Add(null);
                continue;
            }

            months.Add(new MonthStat(
                Month: month,
                AvgPercent: observed.Average() * 100.0,
                MedianPercent: Median(observed) * 100.0,
                Samples: observed.Count));
        }

        return new SeasonalityResponse(symbol, months);
    }

    /// <summary>
    /// Pearson correlation between the daily returns of the commodity and of
    /// USD/BRL inside the window, joined by calendar day. An insufficient
    /// overlap or a constant series yields <c>null</c> plus a reason instead of
    /// a fabricated coefficient.
    /// </summary>
    public static CorrelationResponse Correlation(
        string symbol,
        IReadOnlyList<PricePointResponse> series,
        IReadOnlyList<PricePointResponse> fxSeries,
        int days)
    {
        ArgumentNullException.ThrowIfNull(series);
        ArgumentNullException.ThrowIfNull(fxSeries);

        var window = ClampDays(days);
        var anchor = OldestWindowStart(series, fxSeries);
        if (anchor is null)
        {
            return new CorrelationResponse(
                symbol, null, 0, MinimumSamples, "One of the series has no quotes.");
        }

        var windowEnd = anchor.Value;
        var commodityReturns = WindowedReturns(series, window, windowEnd);
        var fxReturns = WindowedReturns(fxSeries, window, windowEnd);

        var fxByDay = fxReturns.ToDictionary(item => item.Day, item => item.Return);
        var pairs = commodityReturns
            .Where(item => fxByDay.ContainsKey(item.Day))
            .Select(item => (item.Return, fxByDay[item.Day]))
            .ToList();

        if (pairs.Count < MinimumSamples)
        {
            return new CorrelationResponse(
                symbol,
                null,
                pairs.Count,
                MinimumSamples,
                $"Only {pairs.Count} overlapping daily returns; at least "
                + $"{MinimumSamples} are required to publish a correlation.");
        }

        var xs = pairs.Select(pair => pair.Item1).ToList();
        var ys = pairs.Select(pair => pair.Item2).ToList();
        var sigmaX = SampleStandardDeviation(xs);
        var sigmaY = SampleStandardDeviation(ys);
        if (sigmaX == 0.0 || sigmaY == 0.0)
        {
            return new CorrelationResponse(
                symbol,
                null,
                pairs.Count,
                MinimumSamples,
                "A constant series has no variance, so the correlation is undefined.");
        }

        var meanX = xs.Average();
        var meanY = ys.Average();
        var covariance = xs.Zip(ys, (x, y) => (x - meanX) * (y - meanY)).Sum() / (pairs.Count - 1);

        return new CorrelationResponse(
            symbol,
            covariance / (sigmaX * sigmaY),
            pairs.Count,
            MinimumSamples,
            null);
    }

    /// <summary>
    /// Returns of the series restricted to the window ending at
    /// <paramref name="anchor"/> (the newest quote of the series by default).
    /// </summary>
    private static IReadOnlyList<(DateTime Day, double Return)> WindowedReturns(
        IReadOnlyList<PricePointResponse> series,
        int windowDays,
        DateTime? anchor = null)
    {
        if (series.Count == 0)
        {
            return [];
        }

        var last = anchor ?? series.Max(point => point.Timestamp).Date;
        var fromDate = last.AddDays(-(windowDays - 1));

        return DailyReturns(
            series.Where(point => point.Timestamp.Date >= fromDate).ToList());
    }

    private static DateTime? OldestWindowStart(
        IReadOnlyList<PricePointResponse> series,
        IReadOnlyList<PricePointResponse> fxSeries)
    {
        if (series.Count == 0 || fxSeries.Count == 0)
        {
            return null;
        }

        var anchor = series.Max(point => point.Timestamp).Date;
        var fxAnchor = fxSeries.Max(point => point.Timestamp).Date;
        return anchor < fxAnchor ? anchor : fxAnchor;
    }

    private static int MonthIndex(DateTime timestamp) => (timestamp.Year * 12) + timestamp.Month - 1;

    private static double Median(IReadOnlyList<double> values)
    {
        var ordered = values.OrderBy(value => value).ToList();
        var middle = ordered.Count / 2;
        return ordered.Count % 2 == 1
            ? ordered[middle]
            : (ordered[middle - 1] + ordered[middle]) / 2.0;
    }

    private static double SampleStandardDeviation(IReadOnlyList<double> values)
    {
        var mean = values.Average();
        var variance = values.Sum(value => (value - mean) * (value - mean)) / (values.Count - 1);
        return Math.Sqrt(variance);
    }
}
