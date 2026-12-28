import { useEffect, useRef, useState } from 'react'
import { fetchCorrelation, fetchSeasonality, fetchVolatility } from '../api/analytics'

const EMPTY = { volatility: null, seasonality: null, correlation: null }

const IDLE_STATE = { ...EMPTY, symbol: null, status: 'idle' }

/**
 * Fetches the three analytics answers for one symbol.
 *
 * Analytics are a secondary signal: a failure in one endpoint must never blank
 * the whole panel, so each request degrades to `null` on its own. Only an
 * aborted request (unmount or symbol change) propagates and is ignored.
 *
 * The state is never written synchronously inside the effect: the hook derives
 * the visible status from the symbol the answers belong to, so switching the
 * symbol shows "loading" instead of the previous symbol's numbers.
 */
export function useAnalytics(symbol, { days = 500 } = {}) {
  const [state, setState] = useState(IDLE_STATE)
  const isMounted = useRef(false)

  useEffect(() => {
    isMounted.current = true
    const controller = new AbortController()

    const run = async () => {
      if (!symbol) {
        return IDLE_STATE
      }

      const guarded = (promise) =>
        promise.catch((error) => {
          if (error?.name === 'AbortError') throw error
          return null
        })

      try {
        const [volatility, seasonality, correlation] = await Promise.all([
          guarded(fetchVolatility(symbol, days, { signal: controller.signal })),
          guarded(fetchSeasonality(symbol, { signal: controller.signal })),
          guarded(fetchCorrelation(symbol, days, { signal: controller.signal })),
        ])
        return { symbol, volatility, seasonality, correlation, status: 'ready' }
      } catch (error) {
        if (error?.name === 'AbortError') return null
        return { ...EMPTY, symbol, status: 'error' }
      }
    }

    void run().then((next) => {
      if (next && isMounted.current) setState(next)
    })

    return () => {
      isMounted.current = false
      controller.abort()
    }
  }, [symbol, days])

  const isCurrent = state.symbol === symbol
  const status = isCurrent ? state.status : symbol ? 'loading' : 'idle'

  return {
    volatility: isCurrent ? state.volatility : null,
    seasonality: isCurrent ? state.seasonality : null,
    correlation: isCurrent ? state.correlation : null,
    status,
  }
}
