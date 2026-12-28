import { describe, expect, it } from 'vitest'
import { setKnownMeta, symbolMeta, trendStyle } from './symbols'

describe('symbolMeta', () => {
  it('returns the known identity of a commodity', () => {
    expect(symbolMeta('soja')).toMatchObject({
      symbol: 'SOJA',
      label: 'Soja',
      unit: 'BRL / saca 60 kg',
      color: '#00d68f',
    })
  })

  it('knows all nine CEPEA commodities with their units', () => {
    const expected = {
      SOJA: ['Soja', 'BRL / saca 60 kg', 2],
      MILHO: ['Milho', 'BRL / saca 60 kg', 2],
      CAFE: ['Café', 'BRL / saca 60 kg', 2],
      ACUCAR: ['Açúcar', 'BRL / saca 50 kg', 2],
      BOI: ['Boi Gordo', 'BRL / arroba 15 kg', 2],
      ALGODAO: ['Algodão', 'centavos BRL / libra-peso', 2],
      TRIGO: ['Trigo', 'BRL / tonelada', 2],
      LARANJA: ['Laranja', 'BRL / caixa 40,8 kg', 2],
      ETANOL: ['Etanol', 'BRL / litro', 4],
    }
    for (const [symbol, [label, unit, decimals]] of Object.entries(expected)) {
      expect(symbolMeta(symbol)).toMatchObject({ label, unit, decimals })
    }
  })

  it('merges metadata from the API catalog over the offline fallback', () => {
    setKnownMeta([{ symbol: 'xpto', displayName: 'Teste', unit: 'BRL / teste', decimals: 1 }])

    expect(symbolMeta('XPTO')).toMatchObject({
      symbol: 'XPTO',
      label: 'Teste',
      unit: 'BRL / teste',
      decimals: 1,
    })
  })

  it('assigns a deterministic colour to unknown symbols', () => {
    const first = symbolMeta('quixo')
    const second = symbolMeta('QUIXO')

    expect(first.color).toBe(second.color)
    expect(first.label).toBe('QUIXO')
    expect(first.decimals).toBe(2)
  })

  it('copes with empty input', () => {
    expect(symbolMeta(undefined).label).toBe('—')
  })
})

describe('trendStyle', () => {
  it('maps trends to styles', () => {
    expect(trendStyle('up').label).toBe('Alta')
    expect(trendStyle('down').label).toBe('Baixa')
    expect(trendStyle('unknown').label).toBe('Estável')
  })
})
