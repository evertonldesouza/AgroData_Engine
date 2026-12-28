namespace AgroData.Application.DTOs;

/// <summary>Display metadata of a tracked commodity.</summary>
/// <param name="Symbol">Ticker, e.g. <c>SOJA</c>.</param>
/// <param name="DisplayName">Human-readable name, e.g. <c>Soja</c>.</param>
/// <param name="Unit">Quotation unit, e.g. <c>BRL / saca 60 kg</c>.</param>
/// <param name="Decimals">Decimal places the market quotes this commodity with.</param>
public sealed record CommodityMetaResponse(
    string Symbol,
    string DisplayName,
    string Unit,
    int Decimals);
