using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using AgroData.Application.DTOs;
using AgroData.Tests.TestSupport;

namespace AgroData.Tests.Api;

public sealed class AnalyticsEndpointTests : IClassFixture<ApiFactory>
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase) },
    };

    private readonly HttpClient _client;

    public AnalyticsEndpointTests(ApiFactory factory)
    {
        factory.Seed();
        factory.SeedAnalyticsSeries();
        _client = factory.CreateClient();
    }

    [Fact]
    public async Task Volatility_reports_the_daily_and_annualized_sigma()
    {
        using var response = await _client.GetAsync("/api/analytics/volatility?symbol=SOJA&days=5");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var payload = await response.Content.ReadFromJsonAsync<VolatilityResponse>(Json);

        Assert.NotNull(payload);
        Assert.Equal("SOJA", payload.Symbol);
        Assert.Equal(2, payload.Samples);

        // Seed: 130 → 135 → 140 on three consecutive days.
        var firstReturn = (135.0 / 130.0) - 1.0;
        var secondReturn = (140.0 / 135.0) - 1.0;
        var mean = (firstReturn + secondReturn) / 2.0;
        var sigma = Math.Sqrt(
            ((firstReturn - mean) * (firstReturn - mean))
            + ((secondReturn - mean) * (secondReturn - mean)));

        Assert.Equal(sigma * 100.0, payload.DailyPercent, 10);
        Assert.Equal(sigma * Math.Sqrt(252.0) * 100.0, payload.AnnualizedPercent, 10);
        Assert.Contains("max-age=60", response.Headers.CacheControl!.ToString());
    }

    [Fact]
    public async Task Volatility_returns_404_without_a_return_series()
    {
        // ACUCAR holds monthly quotes: within a 5-day window there is no return.
        using var response = await _client.GetAsync("/api/analytics/volatility?symbol=ACUCAR&days=5");

        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task Volatility_rejects_an_out_of_range_window()
    {
        using var zero = await _client.GetAsync("/api/analytics/volatility?symbol=SOJA&days=0");
        using var over = await _client.GetAsync("/api/analytics/volatility?symbol=SOJA&days=501");

        Assert.Equal(HttpStatusCode.BadRequest, zero.StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, over.StatusCode);
    }

    [Fact]
    public async Task Volatility_requires_a_symbol()
    {
        using var response = await _client.GetAsync("/api/analytics/volatility");

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task Seasonality_reports_the_monthly_statistics()
    {
        using var response = await _client.GetAsync("/api/analytics/seasonality?symbol=ACUCAR");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var payload = await response.Content.ReadFromJsonAsync<SeasonalityResponse>(Json);

        Assert.NotNull(payload);
        Assert.Equal("ACUCAR", payload.Symbol);
        Assert.Equal(12, payload.Months.Count);
        Assert.All(payload.Months, month => Assert.NotNull(month));
        Assert.Equal(2, payload.Months[0]!.Samples); // January: 2025 + 2026
        Assert.Equal(3, payload.Months[8]!.Samples); // September: 2024 + 2025 + 2026
        Assert.Equal(1.0, payload.Months[8]!.AvgPercent, 4);
    }

    [Fact]
    public async Task Seasonality_returns_404_for_a_single_month_of_data()
    {
        // SOJA has three quotes inside a single month — no monthly return exists.
        using var response = await _client.GetAsync("/api/analytics/seasonality?symbol=SOJA");

        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task Seasonality_requires_a_symbol()
    {
        using var response = await _client.GetAsync("/api/analytics/seasonality");

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task Correlation_reports_the_coefficient_with_the_sample_count()
    {
        using var response = await _client.GetAsync("/api/analytics/correlation?symbol=MILHO&days=500");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var payload = await response.Content.ReadFromJsonAsync<CorrelationResponse>(Json);

        Assert.NotNull(payload);
        Assert.Equal("MILHO", payload.Symbol);
        Assert.Equal(39, payload.Samples);
        Assert.Equal(30, payload.MinimumSamples);
        Assert.NotNull(payload.Correlation);
        Assert.Null(payload.Reason);
        Assert.True(payload.Correlation > 0.9);
    }

    [Fact]
    public async Task Correlation_is_null_with_a_reason_when_the_overlap_is_small()
    {
        using var response = await _client.GetAsync("/api/analytics/correlation?symbol=SOJA&days=500");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var payload = await response.Content.ReadFromJsonAsync<CorrelationResponse>(Json);

        Assert.NotNull(payload);
        Assert.Null(payload.Correlation);
        Assert.Equal(2, payload.Samples);
        Assert.Equal(30, payload.MinimumSamples);
        Assert.Contains("at least 30", payload.Reason, StringComparison.Ordinal);
    }

    [Fact]
    public async Task Correlation_applies_the_window()
    {
        // 40 daily quotes exist, but a 5-day window holds only four returns.
        using var response = await _client.GetAsync("/api/analytics/correlation?symbol=MILHO&days=5");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var payload = await response.Content.ReadFromJsonAsync<CorrelationResponse>(Json);

        Assert.NotNull(payload);
        Assert.Equal(4, payload.Samples);
        Assert.Null(payload.Correlation);
    }

    [Fact]
    public async Task Correlation_returns_404_for_an_unknown_symbol()
    {
        using var response = await _client.GetAsync("/api/analytics/correlation?symbol=CAFE&days=5");

        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task Correlation_rejects_an_out_of_range_window()
    {
        using var response = await _client.GetAsync("/api/analytics/correlation?symbol=SOJA&days=0");

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }
}
