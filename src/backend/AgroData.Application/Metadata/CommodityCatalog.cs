using AgroData.Application.DTOs;

namespace AgroData.Application.Metadata;

/// <summary>
/// Single source of truth for the display metadata of every tracked commodity.
/// </summary>
/// <remarks>
/// Mirrors the engine catalog (<c>DEFAULT_SYMBOLS</c>/<c>CEPEA_URLS</c> in
/// <c>agrodata/config.py</c>): nine CEPEA/ESALQ commodities with their
/// quotation unit and decimal places. The dashboard keeps an offline fallback
/// with the same values, so any change here must be applied there too — the
/// contract test on <c>/api/commodities/meta</c> pins them.
/// </remarks>
public static class CommodityCatalog
{
    /// <summary>Every tracked commodity, unsorted (the endpoint sorts by symbol).</summary>
    public static IReadOnlyList<CommodityMetaResponse> All { get; } =
    [
        new("SOJA", "Soja", "BRL / saca 60 kg", 2),
        new("MILHO", "Milho", "BRL / saca 60 kg", 2),
        new("CAFE", "Café", "BRL / saca 60 kg", 2),
        new("ACUCAR", "Açúcar", "BRL / saca 50 kg", 2),
        new("BOI", "Boi Gordo", "BRL / arroba 15 kg", 2),
        // The CEPEA cotton indicator is published in BRL *centavos* per
        // libra-peso (461.56 centavos ≈ R$ 4.62/lb).
        new("ALGODAO", "Algodão", "centavos BRL / libra-peso", 2),
        new("TRIGO", "Trigo", "BRL / tonelada", 2),
        new("LARANJA", "Laranja", "BRL / caixa 40,8 kg", 2),
        new("ETANOL", "Etanol", "BRL / litro", 4),
    ];

    /// <summary>
    /// Symbols that are commodities. <c>USD/BRL</c> lives in the same warehouse
    /// table but is an exchange rate (ADR 0011): it is readable through the
    /// history endpoints and analytics, yet never a commodity snapshot.
    /// </summary>
    public static IReadOnlyList<string> Symbols { get; } =
        All.Select(meta => meta.Symbol).ToList();

    private static readonly HashSet<string> TrackedSymbols =
        new(All.Select(meta => meta.Symbol), StringComparer.OrdinalIgnoreCase);

    /// <summary>True when <paramref name="symbol"/> is a tracked commodity.</summary>
    public static bool IsTracked(string symbol) =>
        !string.IsNullOrWhiteSpace(symbol) && TrackedSymbols.Contains(symbol);
}
