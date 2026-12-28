using AgroData.Application.Interfaces;
using Microsoft.Extensions.Options;

namespace AgroData.Application.Alerts;

/// <summary>Reads the active alerts.</summary>
public interface IAlertService
{
    /// <summary>Returns the price movements that crossed the configured thresholds.</summary>
    /// <param name="cancellationToken">Cancellation token.</param>
    Task<IReadOnlyList<PriceAlert>> GetActiveAlertsAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Returns the alert events of the last <paramref name="days"/> days,
    /// recalculated over the quote history, newest first.
    /// </summary>
    /// <param name="days">How far back to look (1–90).</param>
    /// <param name="cancellationToken">Cancellation token.</param>
    Task<IReadOnlyList<PriceAlert>> GetAlertHistoryAsync(
        int days,
        CancellationToken cancellationToken = default);
}

/// <inheritdoc />
/// <remarks>
/// Alerts are derived from the snapshot use case rather than stored in a table:
/// the rule is "how much did the last quote move", which the snapshot already
/// answers. Persisting them would add a write path (and a migration) for data
/// that can be recomputed in microseconds.
/// </remarks>
public sealed class AlertService : IAlertService
{
    private readonly ICommodityService _commodities;
    private readonly AlertOptions _options;

    /// <summary>Initialises the service.</summary>
    /// <param name="commodities">Snapshot use case.</param>
    /// <param name="options">Thresholds.</param>
    public AlertService(ICommodityService commodities, IOptions<AlertOptions> options)
    {
        ArgumentNullException.ThrowIfNull(commodities);
        ArgumentNullException.ThrowIfNull(options);

        _commodities = commodities;
        _options = options.Value;
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<PriceAlert>> GetActiveAlertsAsync(
        CancellationToken cancellationToken = default)
    {
        var snapshots = await _commodities.GetLatestPricesAsync(cancellationToken).ConfigureAwait(false);
        return AlertEvaluator.Evaluate(snapshots, _options);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<PriceAlert>> GetAlertHistoryAsync(
        int days,
        CancellationToken cancellationToken = default)
    {
        var snapshots = await _commodities.GetLatestPricesAsync(cancellationToken).ConfigureAwait(false);
        // Quotes are ingested a few times a day; 24 points per day is generous
        // and the API caps the series anyway.
        var points = Math.Clamp(days * 24, 24, 500);
        var events = new List<PriceAlert>();

        foreach (var snapshot in snapshots)
        {
            var history = await _commodities
                .GetHistoryAsync(snapshot.Symbol, points, cancellationToken)
                .ConfigureAwait(false);
            if (history is null)
            {
                continue;
            }

            events.AddRange(AlertEvaluator.EvaluateHistory(history.Points, snapshot.Symbol, _options));
        }

        return events
            .OrderByDescending(alert => alert.Timestamp)
            .Take(Math.Max(1, _options.MaxAlerts))
            .ToList();
    }
}
