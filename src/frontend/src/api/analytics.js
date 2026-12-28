import { requestJson } from './client'

/**
 * Analytics answers from `GET /api/analytics/*` (ADR 0011).
 *
 * The endpoints are newer than the dashboard (which can be redeployed first),
 * so every field is defensive: an unexpected shape degrades to `null`/zero
 * values instead of crashing a render. A missing statistic is `null` — never a
 * fabricated zero.
 */

const DEFAULT_DAYS = 500

const upper = (value) => String(value ?? '').trim().toUpperCase()

const analyticsUrl = (path, { symbol, days } = {}) => {
  const query = new URLSearchParams({ symbol: upper(symbol) })
  if (days !== undefined) query.set('days', String(days))
  return `${path}?${query}`
}

/** Maps the `GET /api/analytics/volatility` payload to the UI model. */
export function normalizeVolatility(raw) {
  const daily = Number(raw?.dailyPercent)
  const annualized = Number(raw?.annualizedPercent)
  const samples = Number(raw?.samples)

  return {
    symbol: upper(raw?.symbol),
    dailyPercent: Number.isFinite(daily) ? daily : null,
    annualizedPercent: Number.isFinite(annualized) ? annualized : null,
    samples: Number.isInteger(samples) && samples > 0 ? samples : 0,
  }
}

/** Maps the `GET /api/analytics/seasonality` payload to the UI model. */
export function normalizeSeasonality(raw) {
  const months = Array.isArray(raw?.months) ? raw.months : []

  return {
    symbol: upper(raw?.symbol),
    months: months.map((month) => {
      if (!month) return null
      const avg = Number(month.avgPercent)
      const median = Number(month.medianPercent)
      const samples = Number(month.samples)
      const index = Number(month.month)
      if (!Number.isFinite(avg) || !Number.isFinite(median)) return null
      return {
        month: Number.isInteger(index) && index >= 1 && index <= 12 ? index : 0,
        avgPercent: avg,
        medianPercent: median,
        samples: Number.isInteger(samples) && samples > 0 ? samples : 0,
      }
    }),
  }
}

/** Maps the `GET /api/analytics/correlation` payload to the UI model. */
export function normalizeCorrelation(raw) {
  const value = Number(raw?.correlation)
  const samples = Number(raw?.samples)
  const minimum = Number(raw?.minimumSamples)

  return {
    symbol: upper(raw?.symbol),
    correlation: raw?.correlation !== null && Number.isFinite(value) ? value : null,
    samples: Number.isInteger(samples) && samples >= 0 ? samples : 0,
    minimumSamples: Number.isInteger(minimum) && minimum > 0 ? minimum : 30,
    reason: raw?.reason ? String(raw.reason) : null,
  }
}

/** Volatility of one symbol inside the observation window. */
export async function fetchVolatility(symbol, days = DEFAULT_DAYS, options) {
  const payload = await requestJson(analyticsUrl('/api/analytics/volatility', { symbol, days }), options)
  return normalizeVolatility(payload)
}

/** Monthly-return seasonality over the whole stored history. */
export async function fetchSeasonality(symbol, options) {
  const payload = await requestJson(analyticsUrl('/api/analytics/seasonality', { symbol }), options)
  return normalizeSeasonality(payload)
}

/** Pearson correlation between the commodity daily returns and USD/BRL. */
export async function fetchCorrelation(symbol, days = DEFAULT_DAYS, options) {
  const payload = await requestJson(analyticsUrl('/api/analytics/correlation', { symbol, days }), options)
  return normalizeCorrelation(payload)
}
