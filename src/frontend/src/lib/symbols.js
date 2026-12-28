/** Visual identity of each tracked commodity. */

const PALETTE = [
  { color: '#00d68f', tint: 'rgba(0, 214, 143, 0.12)' },
  { color: '#f5a524', tint: 'rgba(245, 165, 36, 0.12)' },
  { color: '#60a5fa', tint: 'rgba(96, 165, 250, 0.12)' },
  { color: '#c084fc', tint: 'rgba(192, 132, 252, 0.12)' },
  { color: '#4ade80', tint: 'rgba(74, 222, 128, 0.12)' },
  { color: '#f472b6', tint: 'rgba(244, 114, 182, 0.12)' },
  { color: '#fb7185', tint: 'rgba(251, 113, 133, 0.12)' },
  { color: '#38bdf8', tint: 'rgba(56, 189, 248, 0.12)' },
  { color: '#a3e635', tint: 'rgba(163, 230, 53, 0.12)' },
]

// Offline mirror of the API catalog (GET /api/commodities/meta, backed by
// CommodityCatalog). The endpoint is the source of truth; this copy keeps the
// dashboard honest when it loads before (or without) the metadata response.
// Any change there must be applied here.
const KNOWN = {
  SOJA: { label: 'Soja', unit: 'BRL / saca 60 kg', decimals: 2, ...PALETTE[0] },
  MILHO: { label: 'Milho', unit: 'BRL / saca 60 kg', decimals: 2, ...PALETTE[1] },
  CAFE: { label: 'Café', unit: 'BRL / saca 60 kg', decimals: 2, ...PALETTE[2] },
  ACUCAR: { label: 'Açúcar', unit: 'BRL / saca 50 kg', decimals: 2, ...PALETTE[3] },
  BOI: { label: 'Boi Gordo', unit: 'BRL / arroba 15 kg', decimals: 2, ...PALETTE[4] },
  ALGODAO: { label: 'Algodão', unit: 'centavos BRL / libra-peso', decimals: 2, ...PALETTE[5] },
  TRIGO: { label: 'Trigo', unit: 'BRL / tonelada', decimals: 2, ...PALETTE[6] },
  LARANJA: { label: 'Laranja', unit: 'BRL / caixa 40,8 kg', decimals: 2, ...PALETTE[7] },
  ETANOL: { label: 'Etanol', unit: 'BRL / litro', decimals: 4, ...PALETTE[8] },
}

const hash = (value) =>
  [...value].reduce((total, character) => (total * 31 + character.charCodeAt(0)) % 997, 7)

/**
 * Merges catalog metadata from `GET /api/commodities/meta` into the known map
 * (case-insensitive). Known entries keep their palette colour; new ones get a
 * deterministic slot. Unknown fields fall back to the same defaults the
 * offline catalog uses.
 */
export function setKnownMeta(list) {
  if (!Array.isArray(list)) return
  for (const entry of list) {
    const key = String(entry?.symbol ?? '').toUpperCase()
    if (!key) continue

    const label = String(entry?.displayName ?? '') || key
    const unit = String(entry?.unit ?? '') || 'BRL / unidade'
    const decimals = Number.isFinite(Number(entry?.decimals)) ? Number(entry.decimals) : 2
    const existing = KNOWN[key]

    KNOWN[key] = existing
      ? { ...existing, label, unit, decimals }
      : { label, unit, decimals, ...PALETTE[hash(key) % PALETTE.length] }
  }
}

/**
 * Returns the label, unit, decimal places and colours of a symbol. Unknown
 * symbols get a deterministic colour so new commodities render without a code
 * change.
 */
export function symbolMeta(symbol) {
  const key = String(symbol ?? '').toUpperCase()
  const known = KNOWN[key]
  if (known) return { symbol: key, ...known }

  const { color, tint } = PALETTE[hash(key) % PALETTE.length]
  return { symbol: key, label: key || '—', unit: 'BRL / unidade', decimals: 2, color, tint }
}

export const TREND_STYLES = {
  up: {
    label: 'Alta',
    text: 'text-[var(--color-up)]',
    chip: 'bg-[var(--color-up-soft)] text-[var(--color-up)]',
    stroke: 'var(--color-up)',
  },
  down: {
    label: 'Baixa',
    text: 'text-[var(--color-down)]',
    chip: 'bg-[var(--color-down-soft)] text-[var(--color-down)]',
    stroke: 'var(--color-down)',
  },
  flat: {
    label: 'Estável',
    text: 'text-zinc-400',
    chip: 'bg-white/5 text-zinc-400',
    stroke: '#71717a',
  },
}

export function trendStyle(trend) {
  return TREND_STYLES[trend] ?? TREND_STYLES.flat
}
