import { useEffect, useRef } from 'react'
import { fetchCommodityMeta } from '../api/commodities'
import { setKnownMeta } from '../lib/symbols'

/**
 * Loads the commodity catalog once and merges it into the dashboard's symbol
 * metadata (`setKnownMeta`).
 *
 * Metadata is static catalog data that only changes with a release, so there
 * is no polling — and a failure is swallowed: the offline fallback in
 * `lib/symbols.js` holds the same values and keeps rendering honest.
 */
export function useCommodityMeta() {
  const loaded = useRef(false)

  useEffect(() => {
    if (loaded.current) return
    loaded.current = true

    const controller = new AbortController()

    fetchCommodityMeta({ signal: controller.signal })
      .then((meta) => {
        if (controller.signal.aborted) return
        setKnownMeta(meta)
      })
      .catch(() => {
        // Rendering is already covered by the offline catalog.
      })

    return () => controller.abort()
  }, [])
}
