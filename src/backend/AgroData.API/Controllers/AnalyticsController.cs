using AgroData.API.Configuration;
using AgroData.API.Http;
using AgroData.Application.Analytics;
using AgroData.Application.Caching;
using AgroData.Application.DTOs;
using AgroData.Application.Interfaces;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.Extensions.Options;

namespace AgroData.API.Controllers;

/// <summary>
/// Statistical answers over the stored price series: volatility, seasonality
/// and the correlation with the USD/BRL exchange rate (ADR 0011).
/// </summary>
[ApiController]
[Route("api/analytics")]
[EnableRateLimiting(ApiPolicies.PublicApi)]
public sealed class AnalyticsController : ControllerBase
{
    private const int DefaultWindowDays = AnalyticsCalculator.MaxWindowDays;

    private readonly ICommodityService _service;
    private readonly CachingOptions _caching;

    /// <summary>Initialises a new controller.</summary>
    /// <param name="service">Application service.</param>
    /// <param name="caching">Cache configuration, also used for HTTP cache directives.</param>
    public AnalyticsController(ICommodityService service, IOptions<CachingOptions> caching)
    {
        ArgumentNullException.ThrowIfNull(caching);

        _service = service;
        _caching = caching.Value;
    }

    /// <summary>Returns the annualised volatility of a symbol.</summary>
    /// <remarks>
    /// Standard deviation of the daily simple returns inside the window, scaled
    /// by √252 trading days for the annual figure. The window is anchored on
    /// the newest quote of the series, so backfilled histories behave like
    /// live ones.
    /// </remarks>
    /// <param name="symbol">Ticker, e.g. <c>SOJA</c>.</param>
    /// <param name="days">Observation window in days (5–500).</param>
    /// <param name="cancellationToken">Cancellation token.</param>
    /// <response code="200">Daily and annualised volatility, with the sample count.</response>
    /// <response code="400">The symbol is missing or the window is out of range.</response>
    /// <response code="404">The symbol has too few quotes for a return series.</response>
    /// <response code="429">Too many requests.</response>
    [HttpGet("volatility")]
    [ProducesResponseType<VolatilityResponse>(StatusCodes.Status200OK)]
    [ProducesResponseType<ValidationProblemDetails>(StatusCodes.Status400BadRequest)]
    [ProducesResponseType<ProblemDetails>(StatusCodes.Status404NotFound)]
    [ProducesResponseType<ProblemDetails>(StatusCodes.Status429TooManyRequests)]
    public async Task<ActionResult<VolatilityResponse>> GetVolatility(
        [FromQuery] string? symbol,
        [FromQuery] int days = DefaultWindowDays,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(symbol))
        {
            ModelState.AddModelError(nameof(symbol), "The symbol query parameter is required.");
            return ValidationProblem(ModelState);
        }

        if (!IsWindowValid(days))
        {
            return ValidationProblem(ModelState);
        }

        var response = await _service
            .GetVolatilityAsync(symbol, days, cancellationToken)
            .ConfigureAwait(false);
        if (response is null)
        {
            return NotFoundProblem(symbol);
        }

        return Cached(
            response,
            EntityTags.ForAnalytics(
                "volatility", response.Symbol, response.Samples,
                response.DailyPercent, response.AnnualizedPercent));
    }

    /// <summary>Returns the monthly-return seasonality of a symbol.</summary>
    /// <remarks>
    /// The monthly return compares the last quote of a month with the last
    /// quote of the previous calendar month, aggregated per calendar month over
    /// the whole stored history. Months without observations are <c>null</c>.
    /// </remarks>
    /// <param name="symbol">Ticker, e.g. <c>CAFE</c>.</param>
    /// <param name="cancellationToken">Cancellation token.</param>
    /// <response code="200">Twelve month slots, January to December.</response>
    /// <response code="400">The symbol is missing.</response>
    /// <response code="404">The symbol has no quotes or a single month of data.</response>
    /// <response code="429">Too many requests.</response>
    [HttpGet("seasonality")]
    [ProducesResponseType<SeasonalityResponse>(StatusCodes.Status200OK)]
    [ProducesResponseType<ValidationProblemDetails>(StatusCodes.Status400BadRequest)]
    [ProducesResponseType<ProblemDetails>(StatusCodes.Status404NotFound)]
    [ProducesResponseType<ProblemDetails>(StatusCodes.Status429TooManyRequests)]
    public async Task<ActionResult<SeasonalityResponse>> GetSeasonality(
        [FromQuery] string? symbol,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(symbol))
        {
            ModelState.AddModelError(nameof(symbol), "The symbol query parameter is required.");
            return ValidationProblem(ModelState);
        }

        var response = await _service
            .GetSeasonalityAsync(symbol, cancellationToken)
            .ConfigureAwait(false);
        if (response is null)
        {
            return NotFoundProblem(symbol);
        }

        var values = response.Months
            .OfType<MonthStat>()
            .SelectMany(month => new[] { month.AvgPercent, month.MedianPercent })
            .ToArray();

        return Cached(
            response,
            EntityTags.ForAnalytics(
                "seasonality",
                response.Symbol,
                response.Months.Count(month => month is not null),
                values));
    }

    /// <summary>Returns the correlation of a commodity with the USD/BRL exchange rate.</summary>
    /// <remarks>
    /// Pearson coefficient between the daily returns of both series, joined by
    /// calendar day. With fewer than 30 overlapping returns (or a constant
    /// series) the coefficient is <c>null</c> and the answer explains why —
    /// the API never publishes a number it cannot defend.
    /// </remarks>
    /// <param name="symbol">Ticker, e.g. <c>CAFE</c>.</param>
    /// <param name="days">Observation window in days (5–500).</param>
    /// <param name="cancellationToken">Cancellation token.</param>
    /// <response code="200">The coefficient, or <c>null</c> with a reason.</response>
    /// <response code="400">The symbol is missing or the window is out of range.</response>
    /// <response code="404">The symbol has no quotes.</response>
    /// <response code="429">Too many requests.</response>
    [HttpGet("correlation")]
    [ProducesResponseType<CorrelationResponse>(StatusCodes.Status200OK)]
    [ProducesResponseType<ValidationProblemDetails>(StatusCodes.Status400BadRequest)]
    [ProducesResponseType<ProblemDetails>(StatusCodes.Status404NotFound)]
    [ProducesResponseType<ProblemDetails>(StatusCodes.Status429TooManyRequests)]
    public async Task<ActionResult<CorrelationResponse>> GetCorrelation(
        [FromQuery] string? symbol,
        [FromQuery] int days = DefaultWindowDays,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(symbol))
        {
            ModelState.AddModelError(nameof(symbol), "The symbol query parameter is required.");
            return ValidationProblem(ModelState);
        }

        if (!IsWindowValid(days))
        {
            return ValidationProblem(ModelState);
        }

        var response = await _service
            .GetCorrelationAsync(symbol, days, cancellationToken)
            .ConfigureAwait(false);
        if (response is null)
        {
            return NotFoundProblem(symbol);
        }

        return Cached(
            response,
            EntityTags.ForAnalytics(
                "correlation",
                response.Symbol,
                response.Samples,
                response.Correlation ?? double.NaN));
    }

    private bool IsWindowValid(int days)
    {
        if (days < AnalyticsCalculator.MinWindowDays || days > AnalyticsCalculator.MaxWindowDays)
        {
            ModelState.AddModelError(
                nameof(days),
                $"days must be between {AnalyticsCalculator.MinWindowDays} "
                + $"and {AnalyticsCalculator.MaxWindowDays}.");
        }

        return ModelState.IsValid;
    }

    private ActionResult<T> Cached<T>(T payload, string entityTag)
        where T : class
    {
        if (!_caching.Enabled)
        {
            Response.Headers.ETag = entityTag;
            ConditionalGet.DisableCaching(HttpContext);
            return Ok(payload);
        }

        return ConditionalGet.IsNotModified(
                HttpContext,
                entityTag,
                lastModified: null,
                TimeSpan.FromSeconds(_caching.HistorySeconds))
            ? StatusCode(StatusCodes.Status304NotModified)
            : Ok(payload);
    }

    private ActionResult NotFoundProblem(string symbol) =>
        Problem(
            title: "Analytics not available",
            detail: $"No usable quote series was found for symbol '{symbol}'.",
            statusCode: StatusCodes.Status404NotFound);
}
