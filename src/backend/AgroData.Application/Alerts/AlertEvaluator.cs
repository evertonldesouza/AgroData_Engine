using System.Globalization;
using AgroData.Application.DTOs;

namespace AgroData.Application.Alerts;

/// <summary>
/// Turns snapshots into alerts. Pure functions over DTOs, so the rules are
/// tested without a database, a clock or a container.
/// </summary>
public static class AlertEvaluator
{
    /// <summary>
    /// Evaluates the snapshots against the configured thresholds.
    /// </summary>
    /// <param name="snapshots">Latest snapshot per symbol.</param>
    /// <param name="options">Thresholds.</param>
    /// <returns>Alerts ordered by severity, then by absolute change.</returns>
    public static IReadOnlyList<PriceAlert> Evaluate(
        IEnumerable<CommoditySnapshotResponse> snapshots,
        AlertOptions options)
    {
        ArgumentNullException.ThrowIfNull(snapshots);
        ArgumentNullException.ThrowIfNull(options);

        if (!options.Enabled)
        {
            return [];
        }

        return snapshots
            .Where(snapshot => snapshot.DeltaPercent is { } change
                && Math.Abs(change) >= ThresholdFor(snapshot.Symbol, options))
            .Select(snapshot => Build(
                snapshot,
                Math.Max(ThresholdFor(snapshot.Symbol, options), options.SeverePercent)))
            .OrderByDescending(alert => alert.Severity)
            .ThenByDescending(alert => Math.Abs(alert.ChangePercent))
            .Take(Math.Max(1, options.MaxAlerts))
            .ToList();
    }

    /// <summary>
    /// Absolute threshold for a symbol: its override when the map has one,
    /// otherwise the global <see cref="AlertOptions.ThresholdPercent"/>.
    /// </summary>
    public static double ThresholdFor(string symbol, AlertOptions options)
    {
        ArgumentNullException.ThrowIfNull(symbol);
        ArgumentNullException.ThrowIfNull(options);

        // Keys of SymbolThresholds are uppercase symbols (see AlertOptions).
        var key = symbol.Trim().ToUpperInvariant();
        return options.SymbolThresholds.TryGetValue(key, out var overrideThreshold)
            ? Math.Max(0, overrideThreshold)
            : Math.Max(0, options.ThresholdPercent);
    }

    /// <summary>
    /// Recalculates the alert events of a symbol over its price history: every
    /// consecutive pair of quotes that crosses the threshold is an event.
    /// </summary>
    /// <remarks>
    /// Events are derived, not stored — recomputing is microseconds-cheap and
    /// the result always reflects the thresholds currently in force.
    /// </remarks>
    /// <param name="points">Chronological series, oldest first.</param>
    /// <param name="symbol">Ticker the series belongs to.</param>
    /// <param name="options">Thresholds.</param>
    /// <returns>Events in chronological order.</returns>
    public static IReadOnlyList<PriceAlert> EvaluateHistory(
        IReadOnlyList<PricePointResponse> points,
        string symbol,
        AlertOptions options)
    {
        ArgumentNullException.ThrowIfNull(points);
        ArgumentException.ThrowIfNullOrWhiteSpace(symbol);
        ArgumentNullException.ThrowIfNull(options);

        if (!options.Enabled || points.Count < 2)
        {
            return [];
        }

        var threshold = ThresholdFor(symbol, options);
        var severe = Math.Max(threshold, options.SeverePercent);
        var events = new List<PriceAlert>();

        for (var index = 1; index < points.Count; index++)
        {
            var previous = points[index - 1];
            var current = points[index];

            if (previous.Price <= 0)
            {
                continue;
            }

            var change = (current.Price - previous.Price) / previous.Price * 100;
            if (Math.Abs(change) < threshold)
            {
                continue;
            }

            events.Add(Build(symbol, current.Price, previous.Price, change, current.Timestamp, severe));
        }

        return events;
    }

    private static PriceAlert Build(
        string symbol,
        double price,
        double referencePrice,
        double change,
        DateTime timestamp,
        double severeThreshold)
    {
        var isDrop = change < 0;
        var magnitude = Math.Abs(change);

        return new PriceAlert(
            Symbol: symbol,
            Kind: isDrop ? AlertKind.PriceDrop : AlertKind.PriceSpike,
            Severity: magnitude >= severeThreshold ? AlertSeverity.Critical : AlertSeverity.Warning,
            Price: price,
            ReferencePrice: referencePrice,
            ChangePercent: Math.Round(change, 2),
            Timestamp: timestamp,
            // string.Create (not concatenation) keeps the single interpolated string
            // bound to an IFormatProvider, so the decimal separator never depends on
            // the server's culture.
            Message: string.Create(
                CultureInfo.InvariantCulture,
                $"{symbol} {(isDrop ? "caiu" : "subiu")} {magnitude:0.00}% ({referencePrice:0.00} → {price:0.00})."));
    }

    private static PriceAlert Build(CommoditySnapshotResponse snapshot, double severeThreshold) =>
        Build(
            snapshot.Symbol,
            snapshot.Price,
            snapshot.PreviousPrice ?? snapshot.Price,
            snapshot.DeltaPercent ?? 0,
            snapshot.Timestamp,
            severeThreshold);
}
