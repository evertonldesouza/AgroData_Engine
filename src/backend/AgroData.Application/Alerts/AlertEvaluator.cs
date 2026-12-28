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

    private static PriceAlert Build(CommoditySnapshotResponse snapshot, double severeThreshold)
    {
        var change = snapshot.DeltaPercent ?? 0;
        var isDrop = change < 0;
        var magnitude = Math.Abs(change);
        var previousPrice = snapshot.PreviousPrice ?? snapshot.Price;

        return new PriceAlert(
            Symbol: snapshot.Symbol,
            Kind: isDrop ? AlertKind.PriceDrop : AlertKind.PriceSpike,
            Severity: magnitude >= severeThreshold ? AlertSeverity.Critical : AlertSeverity.Warning,
            Price: snapshot.Price,
            ReferencePrice: snapshot.PreviousPrice ?? snapshot.Price,
            ChangePercent: Math.Round(change, 2),
            Timestamp: snapshot.Timestamp,
            // string.Create (not concatenation) keeps the single interpolated string
            // bound to an IFormatProvider, so the decimal separator never depends on
            // the server's culture.
            Message: string.Create(
                CultureInfo.InvariantCulture,
                $"{snapshot.Symbol} {(isDrop ? "caiu" : "subiu")} {magnitude:0.00}% ({previousPrice:0.00} → {snapshot.Price:0.00})."));
    }
}
