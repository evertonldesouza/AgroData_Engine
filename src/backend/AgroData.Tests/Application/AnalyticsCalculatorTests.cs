using AgroData.Application.Analytics;
using AgroData.Application.DTOs;

namespace AgroData.Tests.Application;

public sealed class AnalyticsCalculatorTests
{
    private static readonly DateTime FirstDay = new(2026, 1, 1, 12, 0, 0, DateTimeKind.Utc);

    private static PricePointResponse Point(int year, int month, int day, double price) =>
        new(new DateTime(year, month, day, 12, 0, 0, DateTimeKind.Utc), price);

    private static IReadOnlyList<PricePointResponse> DailySeries(
        Func<int, double> priceOf, int count) =>
        Enumerable
            .Range(0, count)
            .Select(index => new PricePointResponse(FirstDay.AddDays(index), priceOf(index)))
            .ToList();

    [Fact]
    public void DailyReturns_uses_the_last_quote_of_each_day()
    {
        var series = new List<PricePointResponse>
        {
            new(new DateTime(2026, 1, 1, 9, 0, 0, DateTimeKind.Utc), 99.0),
            new(new DateTime(2026, 1, 1, 15, 0, 0, DateTimeKind.Utc), 102.0),
            Point(2026, 1, 2, 104.0),
        };

        var returns = AnalyticsCalculator.DailyReturns(series);

        var single = Assert.Single(returns);
        // The day of a return is the CALENDAR day (the join key of the
        // correlation), so it carries no time-of-day component.
        Assert.Equal(new DateTime(2026, 1, 2, 0, 0, 0, DateTimeKind.Utc), single.Day);
        Assert.Equal(104.0 / 102.0 - 1.0, single.Return, 12);
    }

    [Fact]
    public void Volatility_is_zero_for_constant_returns()
    {
        // Doubling prices give exactly +100% every day — a return series with
        // zero variance.
        var series = DailySeries(index => 8.0 * (1 << index), 4);

        var response = AnalyticsCalculator.Volatility("SOJA", series, days: 5);

        Assert.NotNull(response);
        Assert.Equal(0.0, response.DailyPercent, 10);
        Assert.Equal(0.0, response.AnnualizedPercent, 10);
        Assert.Equal(3, response.Samples);
    }

    [Fact]
    public void Volatility_matches_the_sample_sigma_of_known_returns()
    {
        // 100 → 110 → 99: returns +10% and −10%, mean zero.
        var series = new List<PricePointResponse>
        {
            Point(2026, 1, 1, 100.0),
            Point(2026, 1, 2, 110.0),
            Point(2026, 1, 3, 99.0),
        };

        var response = AnalyticsCalculator.Volatility("SOJA", series, days: 5);

        Assert.NotNull(response);
        Assert.Equal(2, response.Samples);
        Assert.Equal(Math.Sqrt(0.02) * 100.0, response.DailyPercent, 10);
        Assert.Equal(Math.Sqrt(0.02) * Math.Sqrt(252.0) * 100.0, response.AnnualizedPercent, 10);
    }

    [Fact]
    public void Volatility_returns_null_with_fewer_than_two_returns()
    {
        Assert.Null(AnalyticsCalculator.Volatility("SOJA", [Point(2026, 1, 1, 100.0)], 5));
        Assert.Null(AnalyticsCalculator.Volatility(
            "SOJA", [Point(2026, 1, 1, 100.0), Point(2026, 1, 2, 101.0)], 5));
    }

    [Fact]
    public void Volatility_clamps_the_window()
    {
        var series = DailySeries(index => 10.0 + index, 12);

        // days=0 clamps to 5: five daily points inside the window, four returns.
        var shortWindow = AnalyticsCalculator.Volatility("SOJA", series, days: 0);
        Assert.NotNull(shortWindow);
        Assert.Equal(4, shortWindow.Samples);

        // days=10_000 clamps to 500: the whole series fits, eleven returns.
        var longWindow = AnalyticsCalculator.Volatility("SOJA", series, days: 10_000);
        Assert.NotNull(longWindow);
        Assert.Equal(11, longWindow.Samples);
    }

    [Fact]
    public void Seasonality_aggregates_monthly_returns_by_calendar_month()
    {
        // 26 months of +1% monthly growth, starting in August 2024.
        var monthlyStart = new DateTime(2024, 8, 1, 12, 0, 0, DateTimeKind.Utc);
        var series = new List<PricePointResponse>();
        var price = 100.0;
        for (var index = 0; index < 26; index++)
        {
            series.Add(new PricePointResponse(monthlyStart.AddMonths(index), price));
            price *= 1.01;
        }

        var response = AnalyticsCalculator.Seasonality("ACUCAR", series);

        Assert.NotNull(response);
        Assert.Equal(12, response.Months.Count);
        Assert.All(response.Months, month => Assert.NotNull(month));
        Assert.Equal(2, response.Months[0]!.Samples); // January: 2025 and 2026
        Assert.Equal(3, response.Months[8]!.Samples); // September: 2024, 2025 and 2026
        Assert.Equal(2, response.Months[11]!.Samples); // December: 2024 and 2025
        Assert.Equal(1.0, response.Months[0]!.AvgPercent, 4);
        Assert.Equal(1.0, response.Months[0]!.MedianPercent, 4);
    }

    [Fact]
    public void Seasonality_marks_months_without_observations_as_null()
    {
        var series = new List<PricePointResponse>
        {
            Point(2024, 1, 15, 100.0),
            Point(2024, 2, 15, 110.0),
            Point(2024, 4, 15, 120.0), // March is missing: April has no return
        };

        var response = AnalyticsCalculator.Seasonality("ACUCAR", series);

        Assert.NotNull(response);
        Assert.Null(response.Months[0]);
        Assert.Null(response.Months[2]);
        Assert.Null(response.Months[3]);

        var february = response.Months[1];
        Assert.NotNull(february);
        Assert.Equal(1, february.Samples);
        Assert.Equal(10.0, february.AvgPercent, 10);
    }

    [Fact]
    public void Seasonality_returns_null_for_a_single_month_of_data()
    {
        var series = new List<PricePointResponse>
        {
            Point(2026, 10, 1, 100.0),
            Point(2026, 10, 2, 101.0),
        };

        Assert.Null(AnalyticsCalculator.Seasonality("SOJA", series));
    }

    [Fact]
    public void Correlation_is_plus_one_for_identical_return_shapes()
    {
        // The dollar series is the commodity series scaled by a power of two:
        // the division is exact in binary, so every daily return is the SAME
        // double in both series and the Pearson coefficient is exactly one.
        // (Scaling by 1.01 iteratively would round both series independently:
        // the returns become bit-identical constants and the "constant series"
        // guard would correctly refuse the calculation.)
        var commodity = DailySeries(index => 100.0 + index, 40);
        var dollar = DailySeries(index => (100.0 + index) / 16.0, 40);

        var response = AnalyticsCalculator.Correlation("SOJA", commodity, dollar, days: 500);

        Assert.NotNull(response.Correlation);
        Assert.Null(response.Reason);
        Assert.Equal(39, response.Samples);
        Assert.Equal(30, response.MinimumSamples);
        Assert.Equal(1.0, response.Correlation.Value, 10);
    }

    [Fact]
    public void Correlation_is_null_below_the_minimum_samples()
    {
        var commodity = DailySeries(index => 100.0 + index, 10);
        var dollar = DailySeries(index => 4.0 + (index * 0.01), 10);

        var response = AnalyticsCalculator.Correlation("SOJA", commodity, dollar, days: 500);

        Assert.Null(response.Correlation);
        Assert.Equal(9, response.Samples);
        Assert.Equal(30, response.MinimumSamples);
        Assert.Contains("at least 30", response.Reason, StringComparison.Ordinal);
    }

    [Fact]
    public void Correlation_is_null_when_a_series_is_constant()
    {
        var commodity = DailySeries(index => 100.0 + index, 40);
        var dollar = DailySeries(_ => 4.0, 40);

        var response = AnalyticsCalculator.Correlation("SOJA", commodity, dollar, days: 500);

        Assert.Null(response.Correlation);
        Assert.Equal(39, response.Samples);
        Assert.Contains("constant", response.Reason, StringComparison.Ordinal);
    }

    [Fact]
    public void Correlation_applies_the_window()
    {
        var commodity = DailySeries(index => 100.0 + index, 40);
        var dollar = DailySeries(index => 4.0 + (index * 0.01), 40);

        // Five days inside a 40-day series: only four overlapping returns.
        var response = AnalyticsCalculator.Correlation("SOJA", commodity, dollar, days: 5);

        Assert.Null(response.Correlation);
        Assert.Equal(4, response.Samples);
    }

    [Fact]
    public void Correlation_reports_an_empty_overlap_when_a_series_is_missing()
    {
        var commodity = DailySeries(index => 100.0 + index, 10);

        var response = AnalyticsCalculator.Correlation("SOJA", commodity, [], days: 500);

        Assert.Null(response.Correlation);
        Assert.Equal(0, response.Samples);
        Assert.Equal("One of the series has no quotes.", response.Reason);
    }
}
