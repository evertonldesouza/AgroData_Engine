import { useEffect, useRef, useState } from 'react'
import { fetchAlertHistory } from '../api/alerts'

const HISTORY_INTERVAL_MS = 60_000
const HISTORY_DAYS = 7

/**
 * Polls `GET /api/alerts/history?days=7` for the recent alert events.
 *
 * Like the active alerts, this is a secondary signal: failures are swallowed
 * into an empty list and retried on the next tick — a broken history must
 * never break the dashboard.
 */
export function useAlertHistory({ days = HISTORY_DAYS, intervalMs = HISTORY_INTERVAL_MS } = {}) {
  const [history, setHistory] = useState([])
  const [status, setStatus] = useState('loading')
  const isMounted = useRef(false)

  useEffect(() => {
    isMounted.current = true
    const controller = new AbortController()

    const sync = async () => {
      try {
        const data = await fetchAlertHistory(days, { signal: controller.signal })
        if (!isMounted.current) return
        setHistory(data)
        setStatus('ready')
      } catch {
        // Secondary signal: the next tick retries; nothing else to do.
      }
    }

    sync()
    const timer = setInterval(sync, intervalMs)

    return () => {
      isMounted.current = false
      clearInterval(timer)
      controller.abort()
    }
  }, [days, intervalMs])

  return { history, status }
}
