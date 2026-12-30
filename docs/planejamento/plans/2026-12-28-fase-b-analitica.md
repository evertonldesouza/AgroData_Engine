# Plano — Fase B: backfill, PTAX e analytics

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Histórico longo no warehouse (CEPEA série completa), dólar PTAX diário, três endpoints de analytics (volatilidade, sazonalidade, correlação) e painel "Análises" no dashboard.

**Architecture:** Parser novo para as páginas "Série de preços" (formato ponto-decimal), comando `backfill` idempotente disparado por workflow manual dedicado, coletor PTAX gravando `USD/BRL` na tabela `Commodities` existente (filtrado fora das superfícies de commodity), analytics como funções puras em C# servidas on-the-fly com cache.

**Tech Stack:** Python 3.12 + pandas (engine), .NET 9 + EF Core (API), React + Vite + vitest (frontend), GitHub Actions.

**Spec:** [docs/planejamento/specs/2026-12-28-fase-b-analitica-design.md](../specs/2026-12-28-fase-b-analitica-design.md)

## Global Constraints

- API somente leitura ([ADR 0004](../../adr/0004-public-read-only-api.md)); nenhum endpoint escreve.
- Honestidade estatística: n sempre presente na resposta; `correlation` volta `null` com motivo abaixo do mínimo.
- Honestidade de parse: linha com número ambíguo (um ponto seguido de exatamente 3 dígitos, ex. `1.737`) é **pulada e logada** — nunca adivinhar.
- Dólar nunca aparece como commodity: filtro por `CommodityCatalog` em snapshots/alertas (testado).
- Backfill idempotente por `(símbolo, data)`; inserção em lotes; relatório JSON.
- Backend não roda no sandbox (sem dotnet) — verificação real é o CI do PR; engine e frontend rodam localmente.
- Commits com a identidade do mantenedor; 10 checks obrigatórios + `check_docs.py` verdes.

## Review Focus

1. **Número ambíguo na série** (`1.737` — milhar ou decimal?) → pulado com log, nunca gravado. *Teste:* Task 1.
2. **Linha sem preço ou data inválida na série** → pulada, sem inventar timestamp. *Teste:* Task 1.
3. **Dólar vazando como commodity** → seed `USD/BRL` não gera snapshot nem alerta. *Teste:* Task 7.
4. **Correlação com amostra pequena** → `null` + motivo, n explícito. *Teste:* Task 8.
5. **Backfill interrompido** → segunda execução completa sem duplicar. *Teste:* Task 3.

---

### Task 1: Parser de série CEPEA (`cepea_series.py`)

**Files:** Create `src/data-engine/agrodata/collectors/cepea_series.py`, `tests/fixtures/cepea_series_cafe.html`, `tests/fixtures/cepea_series_etanol.html`; Test `tests/test_cepea_series.py`.

**Interfaces (produces):** `parse_series_number(text: str) -> float | None` (ponto-decimal; rejeita dois pontos; um ponto + 3 dígitos = ambíguo → `None`; inteiro puro ok); `parse_series_page(html: str, symbol: str) -> list[PriceSample]` (todas as linhas com data válida e preço; etanol semanal usa a data final do intervalo; `source="ESALQ/CEPEA"`); `CEPEA_SERIES_FALLBACK_URLS: dict[str, str]` (importado de `config.CEPEA_SERIES`).

- [x] Testes primeiro (red): número ok (`123.09`→123.09, `1737`→1737, `3.1175`→3.1175); ambíguo (`1.737`→None, `1.737.00`→None); página → lista de amostras em ordem do arquivo; linha sem preço pulada; fixture etanol semanal → datas de fim de intervalo; página vazia → lista vazia. Run `pytest tests/test_cepea_series.py` → fail por import.
- [x] Implementar módulo (green): regex `_SERIES_NUMBER = re.compile(r"^\d+\.\d{2,4}$|^\d+$")` e regra de dois pontos; `_DATE.search` (reuso do padrão do `cepea.py`).
- [x] Suíte completa + gates (`ruff check .`, `ruff format --check .`, `mypy agrodata`, `pytest`) → pass, cobertura ≥ 80.
- [x] Commit: `feat(engine): parser das paginas de serie do CEPEA`

### Task 2: Mapa de séries + descoberta dos 9 ids

**Files:** Modify `config.py` (`CEPEA_SERIES: dict[str, str]`), Modify `.github/workflows/backfill.yml` (criado na Task 4 — antecipa validação), Test `tests/test_config.py`.

**Interfaces (produces):** `CEPEA_SERIES` com os 9 slugs `series/{commodity}.aspx?id={id}` (café `id=23`, etanol `id=103` conhecidos; os outros 7 descobertos do link "Série de preços" de cada página de indicador).

- [x] Descobrir os 7 ids das páginas reais (leitor externo ou curl no Actions) e fixar o mapa.
- [x] Teste: `set(DEFAULT_SYMBOLS) <= set(CEPEA_SERIES)`; todas as URLs em `cepea.org.br/br/indicador/series/`.
- [x] Commit: `feat(engine): mapa das paginas de serie por commodity`

**Catálogo real descoberto** (link "Série de preços" de cada página de indicador):

| Símbolo | id da série | Observação |
| --- | --- | --- |
| CAFE | 23 | histórico desde 02/09/1996 |
| ETANOL | 103 | semanal, datas **únicas** com 3–4 decimais (ex. `0.239`) |
| SOJA | 92 | |
| MILHO | 77 | |
| ACUCAR | 53 | |
| BOI | 2 | slug `boi-gordo.aspx` |
| ALGODAO | 54 | cotado em centavos BRL / libra-peso |
| TRIGO | 178 | PR = 1ª tabela (a 2ª é Rio Grande do Sul) |
| LARANJA | — | **sem série pública** (link ausente em `citros.aspx`); fora do backfill por decisão documentada |

### Task 3: Comando `agrodata backfill` idempotente

**Files:** Create `src/data-engine/agrodata/backfill.py`; Modify `agrodata/cli.py`, `agrodata/collectors/cepea_series.py` (fetch com session); Test `tests/test_backfill.py`.

**Interfaces (produces):** `BackfillReport(started_at, finished_at, inserted, skipped, errors, samples)` com `as_dict()` (padrão `PipelineReport`); `run_backfill(settings, session_factory, *, symbols=None, dry_run=False) -> BackfillReport` — por símbolo: baixa a página de série, `parse_series_page`, consulta datas existentes (`select CommodityPrice.timestamp where symbol`), insere **apenas datas ausentes** em lotes de 500; CLI `backfill [--symbols X,Y|--all] [--dry-run] [--json]`.

- [x] Testes (red): insere só o faltante (seed 2 datas, série com 5 → inserted=3); idempotente (segunda execução inserted=0); dry-run grava nada; símbolo sem página → erro isolado no relatório.
- [x] Implementar (green) com retry/transients reusados de `db.py`.
- [x] Commit: `feat(engine): comando backfill idempotente por simbolo`

### Task 4: Workflow `backfill.yml` + `verify-source --series`

**Files:** Create `.github/workflows/backfill.yml`; Modify `agrodata/cli.py` (`verify-source --series`), `agrodata/collectors/cepea_series.py` (`parse_file_series(path, symbol)`).

- [x] Workflow `workflow_dispatch` (inputs: `symbols` default vazio = todos, `dry_run` bool), `concurrency: backfill`, relatório no `$GITHUB_STEP_SUMMARY`. Não entra no cron.
- [x] Dry-run de prova no Actions com os 9 símbolos (annotations de erro como no collect) — evidência de que as 9 séries parseiam; café ≥ 5.000 linhas.
- [x] Commit: `ci(ingestao): workflow manual de backfill com relatorio`

### Task 5: Coletor PTAX (`collectors/ptax.py`)

**Files:** Create `src/data-engine/agrodata/collectors/ptax.py`, `tests/fixtures/ptax.json`; Test `tests/test_ptax.py`.

**Interfaces (produces):** `parse_ptax(payload: dict) -> list[PriceSample]` (Olinda JSON `value[]`: `cotacaoData "2026-12-22 13:05:03.357"`, `cotacaoVenda`; **última cotação de cada dia**; `symbol="USD/BRL"`, `source="PTAX/BCB"`); `PtaxCollector(days: int, session)` (`name="ptax"`, monta URL Olinda com dataInicial/final `dd-MM-yyyy`, `$format=json`).

- [x] Testes (red): fixture com 2 cotações no mesmo dia → 1 amostra (a última); dias ordenados; payload vazio → lista vazia; coletor com fake session → amostras com símbolo/source corretos.
- [x] Implementar (green). Commit: `feat(engine): coletor PTAX do BCB`

### Task 6: `collect-fx` no CLI e no pipeline horário

**Files:** Modify `agrodata/cli.py` (subcomando `collect-fx [--days 7] [--json]`), `.github/workflows/data-pipeline.yml` (step adicional), Test `tests/test_cli.py`.

**Interfaces (produces):** `run_fx_pipeline(settings, collector, session_factory, *, dedupe_window_seconds=86400) -> PipelineReport` (reusa `run_pipeline` com `symbols=("USD/BRL",)`); step no workflow **após** o collect de commodities, com dry-run de validação do Olinda (se bloqueado, registrar fallback US$ implícito da série CEPEA e aplicar com decisão documentada).

- [x] Teste CLI (red→green): `collect-fx` chama pipeline com símbolo USD/BRL e relatório JSON.
- [x] Dry-run no Actions valida o PTAX real (annotations de erro).
- [x] Commit: `ci(ingestao): dolar PTAX diario junto ao collect horario`

### Task 7: API — filtro de catálogo + série longa no repository

**Files:** Modify `CommodityService.cs` (filtra por `CommodityCatalog`), `ICommodityRepository.cs`/`CommodityRepository.cs` (novo `GetSeriesAsync(string symbol, DateTime fromDate, CancellationToken)` sem cap de 500), Test `CommodityServiceTests.cs`, `CommoditiesEndpointTests.cs` (seed `USD/BRL`).

**Interfaces (produces):** `IReadOnlyList<PricePointResponse> GetSeriesAsync(string symbol, DateTime fromDate, ...)` — série completa cronológica; snapshots e alertas excluem símbolos fora de `CommodityCatalog` (expor `CommodityCatalog.Symbols` estático).

- [x] Testes (red): seed `USD/BRL` → `GET /api/commodities` sem USD/BRL; `GET /api/alerts` sem alerta de USD/BRL; `GetSeriesAsync` retorna série além de 500 pontos (seed 600).
- [x] Implementar (green) — filtro no serviço, não no repository (histórico por símbolo continua acessível, inclusive USD/BRL via `/history`).
- [x] Commit: `feat(api): dolar fora das superficies de commodity e serie longa no repository`

### Task 8: API — endpoints de analytics

**Files:** Create `AgroData.Application/Analytics/AnalyticsCalculator.cs`, DTOs `VolatilityResponse.cs`/`SeasonalityResponse.cs`/`CorrelationResponse.cs`, `AgroData.API/Controllers/AnalyticsController.cs`; Modify `ICommodityService` (métodos de analytics delegando ao calculator + repository); Test `AnalyticsCalculatorTests.cs`, `AnalyticsEndpointTests.cs`.

**Interfaces (produces):**
- `VolatilityResponse(Symbol, double DailyPercent, double AnnualizedPercent, int Samples)` — σ dos retornos diários simples ×100 e ×√252×100; janela `days` clamp 5–500.
- `SeasonalityResponse(Symbol, IReadOnlyList<MonthStat?> Months)` com `MonthStat(int Month, double AvgPercent, double MedianPercent, int Samples)` — retorno mensal (último vs. último do mês anterior) agregado por mês; mês sem amostra = `null`.
- `CorrelationResponse(Symbol, double? Correlation, int Samples, int MinimumSamples, string? Reason)` — Pearson commodity × USD/BRL, junção interna por data; `Samples < MinimumSamples(30)` → `Correlation=null` + motivo.
- Rotas: `GET /api/analytics/volatility|seasonality|correlation` (`symbol` obrigatório; cache igual history 60 s; 400 sem símbolo; 404 sem dados).

- [x] Testes de regra (red): retornos de série conhecida; σ=0 para passos constantes; sazonalidade com 2 anos sintéticos; Pearson = +1 para variáveis perfeitamente correlacionadas; amostra < 30 → null+motivo.
- [x] Testes de endpoint (red): seed sintético → 200 com campos esperados; `days=0` → 400.
- [x] Implementar (green) — funções puras + controller fino no padrão existente.
- [x] Commit: `feat(api): volatilidade, sazonalidade e correlacao em /api/analytics`

### Task 9: Dashboard — painel "Análises"

**Files:** Create `src/frontend/src/api/analytics.js`, `src/frontend/src/hooks/useAnalytics.js`, `src/frontend/src/components/AnalyticsPanel.jsx`; Modify `App.jsx`; Test `api/alerts.test.js` padrão replicado (`analytics.test.js`), `components.test.jsx`.

**Interfaces (produces):** `fetchVolatility(symbol, days)`, `fetchSeasonality(symbol)`, `fetchCorrelation(symbol, days)` (defensivos, padrão `normalize*`); `useAnalytics(symbol)` → `{ volatility, seasonality, correlation, status }`; `AnalyticsPanel` com seletor de símbolo (dos snapshots), volatilidade com nota "anualizada ×√252", gráfico de barras mensais (n visível por mês), correlação com n e estado "amostra insuficiente".

- [x] Testes (red): normalização dos payloads; painel renderiza as três seções; `correlation: null` → "amostra insuficiente"; vazio → estados padrão.
- [x] Implementar (green); `npm run lint && npm run test && npm run build` pass.
- [x] Commit: `feat(dashboard): painel de analises com volatilidade, sazonalidade e correlacao`

### Task 10: Documentação, PR final e pós-merge

**Files:** Create `docs/adr/0011-dolar-e-analytics.md`; Modify `docs/api.md` (3 endpoints + USD/BRL no `/history`), `docs/product-context.md`, `README.md` (roadmap), `docs/adr/README.md` (0011, rodapé 0012), `CHANGELOG.md` (3.4.0), `docs/planejamento/plans/…` (tabela do catálogo com ids reais).

- [x] Executar backfill de verdade no Actions (9 símbolos) e registrar o relatório no PR (prova).
- [x] `check_docs.py` verde; CI completo no PR; `gh pr merge <n> --squash`; pós-merge `Guard · identidade` verde; apagar branch remota.
- [x] Commit: `docs: fase B em producao — analytics com dados reais`
