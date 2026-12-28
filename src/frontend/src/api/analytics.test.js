import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  fetchCorrelation,
  fetchSeasonality,
  fetchVolatility,
  normalizeCorrelation,
  normalizeSeasonality,
  normalizeVolatility,
} from './analytics'
import { requestJson } from './client'

vi.mock('./client', async (importOriginal) => {
  const actual = await importOriginal()
  return { ...actual, requestJson: vi.fn() }
})

const mockedRequest = vi.mocked(requestJson)

beforeEach(() => {
  mockedRequest.mockReset()
})

describe('normalizeVolatility', () => {
  it('maps the API payload to the UI model', () => {
    const volatility = normalizeVolatility({
      symbol: 'soja',
      dailyPercent: 0.1425,
      annualizedPercent: 2.2626,
      samples: 2,
    })

    expect(volatility).toEqual({
      symbol: 'SOJA',
      dailyPercent: 0.1425,
      annualizedPercent: 2.2626,
      samples: 2,
    })
  })

  it('degrades missing numbers to null and zero', () => {
    const volatility = normalizeVolatility(undefined)

    expect(volatility.symbol).toBe('')
    expect(volatility.dailyPercent).toBeNull()
    expect(volatility.annualizedPercent).toBeNull()
    expect(volatility.samples).toBe(0)
  })
})

describe('normalizeSeasonality', () => {
  it('keeps the null months and maps the observed ones', () => {
    const seasonality = normalizeSeasonality({
      symbol: 'cafe',
      months: [
        null,
        { month: 2, avgPercent: 1.25, medianPercent: 1.1, samples: 3 },
        { month: 13, avgPercent: 'não é número', medianPercent: 2, samples: 1 },
      ],
    })

    expect(seasonality.symbol).toBe('CAFE')
    expect(seasonality.months[0]).toBeNull()
    expect(seasonality.months[1]).toEqual({
      month: 2,
      avgPercent: 1.25,
      medianPercent: 1.1,
      samples: 3,
    })
    expect(seasonality.months[2]).toBeNull()
  })

  it('degrades a missing month list to an empty one', () => {
    expect(normalizeSeasonality(undefined).months).toEqual([])
  })
})

describe('normalizeCorrelation', () => {
  it('maps a published coefficient', () => {
    expect(
      normalizeCorrelation({ symbol: 'SOJA', correlation: 0.42, samples: 39, minimumSamples: 30 }),
    ).toEqual({
      symbol: 'SOJA',
      correlation: 0.42,
      samples: 39,
      minimumSamples: 30,
      reason: null,
    })
  })

  it('keeps the null correlation and the reason', () => {
    const correlation = normalizeCorrelation({
      symbol: 'SOJA',
      correlation: null,
      samples: 2,
      minimumSamples: 30,
      reason: 'Only 2 overlapping daily returns',
    })

    expect(correlation.correlation).toBeNull()
    expect(correlation.reason).toBe('Only 2 overlapping daily returns')
  })

  it('degrades missing values without crashing', () => {
    const correlation = normalizeCorrelation(undefined)

    expect(correlation.correlation).toBeNull()
    expect(correlation.samples).toBe(0)
    expect(correlation.minimumSamples).toBe(30)
    expect(correlation.reason).toBeNull()
  })
})

describe('fetchers', () => {
  it('fetchVolatility calls the right URL and normalises the payload', async () => {
    mockedRequest.mockResolvedValue({ symbol: 'soja', dailyPercent: 1.5, annualizedPercent: 23.8, samples: 500 })

    const volatility = await fetchVolatility('soja', 90)

    expect(mockedRequest).toHaveBeenCalledWith('/api/analytics/volatility?symbol=SOJA&days=90', undefined)
    expect(volatility.symbol).toBe('SOJA')
    expect(volatility.samples).toBe(500)
  })

  it('fetchSeasonality calls the URL without days', async () => {
    mockedRequest.mockResolvedValue({ symbol: 'CAFE', months: [null] })

    await fetchSeasonality('cafe', { signal: 'sig' })

    expect(mockedRequest).toHaveBeenCalledWith('/api/analytics/seasonality?symbol=CAFE', { signal: 'sig' })
  })

  it('fetchCorrelation calls the right URL', async () => {
    mockedRequest.mockResolvedValue({ symbol: 'MILHO', correlation: 0.7, samples: 39, minimumSamples: 30 })

    await fetchCorrelation('milho', 500)

    expect(mockedRequest).toHaveBeenCalledWith('/api/analytics/correlation?symbol=MILHO&days=500', undefined)
  })

  it('degrades an unexpected payload instead of crashing', async () => {
    mockedRequest.mockResolvedValue(undefined)

    const volatility = await fetchVolatility('SOJA')

    expect(volatility.dailyPercent).toBeNull()
    expect(volatility.samples).toBe(0)
  })
})
