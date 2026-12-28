import { Activity, CalendarRange, Sigma } from 'lucide-react'
import { formatPercent } from '../lib/format'
import { symbolMeta } from '../lib/symbols'

const MONTH_LABELS = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']

/**
 * Formats a correlation coefficient (-1..1) without inventing a unit:
 * `0.42` -> `+0,42`.
 */
function formatCoefficient(value) {
  if (!Number.isFinite(value)) return '—'
  const formatted = Math.abs(value).toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
  if (value === 0) return formatted
  return `${value > 0 ? '+' : '-'}${formatted}`
}

function SectionTitle({ icon: Icon, title, note }) {
  return (
    <div className="flex items-center gap-2">
      <Icon className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
      <h3 className="text-sm font-semibold text-white">{title}</h3>
      <span className="font-mono text-[9px] uppercase tracking-widest text-zinc-600">{note}</span>
    </div>
  )
}

function MonthBars({ months = [] }) {
  const observed = months.filter((month) => month && Number.isFinite(month.avgPercent))
  const strongest = observed.reduce((max, month) => Math.max(max, Math.abs(month.avgPercent)), 0)

  return (
    <div className="flex items-end justify-between gap-1" data-testid="seasonality-bars">
      {months.map((month, index) => {
        if (!month) {
          return (
            <div key={index} className="flex w-full flex-col items-center gap-1">
              <div
                className="h-10 w-full rounded-sm border border-dashed border-white/10"
                title="sem amostra neste mês"
              />
              <span className="font-mono text-[9px] text-zinc-600">{MONTH_LABELS[index]}</span>
            </div>
          )
        }

        const height = strongest > 0 ? Math.max(4, Math.round((Math.abs(month.avgPercent) / strongest) * 40)) : 4
        return (
          <div key={index} className="flex w-full flex-col items-center gap-1">
            <div
              className={`w-full rounded-sm ${month.avgPercent >= 0 ? 'bg-emerald-500/70' : 'bg-rose-500/70'}`}
              style={{ height: `${height}px` }}
              title={`${MONTH_LABELS[index]}: média ${month.avgPercent.toFixed(2)}%`}
            />
            <span
              className="font-mono text-[8px] leading-none text-zinc-500"
              data-testid="seasonality-sample-count"
            >
              n={month.samples}
            </span>
            <span className="font-mono text-[9px] text-zinc-600">{MONTH_LABELS[index]}</span>
          </div>
        )
      })}
    </div>
  )
}

/**
 * The "Análises" panel: volatility, monthly seasonality and the correlation
 * with the USD/BRL exchange rate.
 *
 * Data flows in through props (the app binds `useAnalytics`), so the panel is
 * a pure view: easy to render on the server for tests and impossible to fetch
 * behind its own back.
 */
export default function AnalyticsPanel({
  symbols = [],
  symbol = null,
  analytics = null,
  onSymbolChange = () => {},
}) {
  const status = analytics?.status ?? 'idle'
  const volatility = analytics?.volatility
  const seasonality = analytics?.seasonality
  const correlation = analytics?.correlation
  const isEmpty = symbols.length === 0
  const meta = symbolMeta(symbol)

  const message =
    isEmpty || status === 'idle'
      ? 'sem dados disponíveis'
      : status === 'loading'
        ? 'calculando…'
        : status === 'error'
          ? 'não foi possível calcular agora'
          : null

  return (
    <section
      aria-labelledby="analytics-title"
      className="rounded-[2rem] border border-white/10 bg-zinc-900/30 p-6 shadow-2xl backdrop-blur-2xl md:p-8"
    >
      <div className="mb-5 flex flex-wrap items-baseline justify-between gap-3">
        <div>
          <h2 id="analytics-title" className="text-lg font-bold text-white">
            Análises
          </h2>
          <p className="mt-1 text-xs text-zinc-500">
            Volatilidade, sazonalidade e relação com o dólar (PTAX)
          </p>
        </div>
        {isEmpty ? null : (
          <label className="flex items-center gap-2 text-xs text-zinc-400">
            <span className="sr-only">Commodity analisada</span>
            <select
              value={symbol ?? ''}
              onChange={(event) => onSymbolChange(event.target.value)}
              data-testid="analytics-symbol-select"
              className="rounded-lg border border-white/10 bg-zinc-950/60 px-2 py-1 text-xs text-zinc-200 outline-none focus:border-emerald-500/50"
            >
              {symbols.map((item) => {
                const itemMeta = symbolMeta(item)
                return (
                  <option key={item} value={item}>
                    {itemMeta.label}
                  </option>
                )
              })}
            </select>
          </label>
        )}
      </div>

      {message ? (
        <p className="rounded-xl border border-dashed border-white/10 px-4 py-6 text-center font-mono text-[11px] uppercase tracking-widest text-zinc-600">
          {message}
        </p>
      ) : (
        <div className="grid gap-5 md:grid-cols-3">
          <div className="rounded-xl border border-white/5 bg-zinc-950/40 p-4" data-testid="analytics-volatility">
            <SectionTitle icon={Activity} title="Volatilidade" note="últimos dias" />
            <p className="mt-3 text-2xl font-bold text-white">
              {volatility?.dailyPercent === null || volatility?.dailyPercent === undefined
                ? '—'
                : formatPercent(volatility.dailyPercent, { signed: false })}
            </p>
            <p className="mt-1 text-xs text-zinc-500">
              anualizada ×√252:{' '}
              <span className="font-semibold text-zinc-300">
                {volatility?.annualizedPercent === null || volatility?.annualizedPercent === undefined
                  ? '—'
                  : formatPercent(volatility.annualizedPercent, { signed: false })}
              </span>
            </p>
            <p className="mt-2 font-mono text-[9px] uppercase tracking-widest text-zinc-600">
              n = {volatility?.samples ?? 0} retornos diários
            </p>
          </div>

          <div className="rounded-xl border border-white/5 bg-zinc-950/40 p-4" data-testid="analytics-seasonality">
            <SectionTitle icon={CalendarRange} title="Sazonalidade" note="retorno mensal" />
            {seasonality?.months?.length ? (
              <div className="mt-3">
                <MonthBars months={seasonality.months} />
              </div>
            ) : (
              <p className="mt-3 text-xs text-zinc-500">sem amostras mensais</p>
            )}
          </div>

          <div className="rounded-xl border border-white/5 bg-zinc-950/40 p-4" data-testid="analytics-correlation">
            <SectionTitle icon={Sigma} title={`Correlação c/ ${meta.label}`} note="USD/BRL" />
            {correlation?.correlation === null || correlation?.correlation === undefined ? (
              <div className="mt-3">
                <p className="text-sm font-semibold text-amber-400" data-testid="correlation-insufficient">
                  amostra insuficiente
                </p>
                <p className="mt-1 font-mono text-[9px] uppercase tracking-widest text-zinc-600">
                  n = {correlation?.samples ?? 0} · mínimo {correlation?.minimumSamples ?? 30}
                </p>
              </div>
            ) : (
              <div className="mt-3">
                <p className="text-2xl font-bold text-white">{formatCoefficient(correlation.correlation)}</p>
                <p className="mt-1 font-mono text-[9px] uppercase tracking-widest text-zinc-600">
                  n = {correlation.samples} retornos sobrepostos
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  )
}
