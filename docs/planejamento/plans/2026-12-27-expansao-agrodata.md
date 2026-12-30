# Plano — Expansão do AgroData: dados reais e cobertura de commodities

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produção coletando do CEPEA/ESALQ real com 9 commodities, metadados (nome/unidade/decimais) expostos pela API, limiares de alerta por commodity e histórico de alertas no dashboard.

**Architecture:** O coletor CEPEA existente é ativado por configuração (`DATA_SOURCE=cepea` no workflow de ingestão) e recebe as 7 URLs novas; o catálogo de metadados mora na API (C#, estático) e é servido em rota própria; o histórico de alertas é recalculado sobre o histórico de cotações (mesma filosofia `AlertService`: recomputar, não persistir); o frontend consome metadados e histórico com fallback offline.

**Tech Stack:** Python 3.12 + SQLAlchemy/tenacity (engine), .NET 9 + EF Core (API), React + Vite + vitest (frontend), GitHub Actions (ingestão horária).

**Spec:** [docs/planejamento/specs/2026-12-27-expansao-agrodata-design.md](../specs/2026-12-27-expansao-agrodata-design.md)

## Decisões que este plano trava (dos pontos em aberto da spec)

- **`DATA_SOURCE` padrão do código → `cepea`** (simulado passa a exigir override explícito em dev/CI de engine).
- **Metadados via API** — catálogo estático em `AgroData.Application`, exposto em `GET api/commodities/meta`; o frontend mantém `symbols.js` como fallback offline com os mesmos valores.
- **Fonte de verdade do rótulo:** `settings.source_label` vira opcional e cada coletor tem rótulo padrão próprio (corrige o bug atual de `cepea` gravar "Simulated Market Data").
- **Dedupe diário:** a janela sobe para **86400 s no workflow** (código do engine não muda; `_is_duplicate` já compara preço dentro da janela).
- **Histórico de alertas recalculado** — *não* persistido. O código tem uma decisão explícita (`AlertService.cs`, remarks) de não persistir alertas; o evento "disparou" é 100% derivável dos pares de cotações consecutivas, e uma tabela nova exigiria migração EF não exercida pelos testes (que usam `EnsureCreated`) e thresholds duplicados entre Python e C#. A spec lista persistir como mecanismo; a funcionalidade entregue ("o que disparou nesta semana?") é idêntica. Registrar a troca no ADR 0010.
- **Ordem das commodities: todas de uma vez**, mas com URLs verificadas por dry-run no Actions antes do flip de produção (Task 8).

## Global Constraints

- A API continua **somente leitura** (ADR 0004): nenhuma rota de escrita, nenhum parâmetro que grave.
- **Rotulagem honesta:** com `DATA_SOURCE=cepea`, o `Source` gravado é `ESALQ/CEPEA`; nunca apresentar simulado como real.
- **Isolamento por símbolo:** falha de coleta de uma commodity não pode afetar as demais (comportamento existente de `pipeline.py`, sem regressão).
- **Contrato aditivo:** nenhum campo/rota existente muda de nome ou tipo; novos campos/rotas apenas.
- **Fonte única de metadados:** nome/unidade/decimais só existem no catálogo da API e no fallback espelhado de `symbols.js`; nada de unidade hardcodada em componente.
- Cobertura do engine mantida ≥ 80%; os **10 checks obrigatórios** e o `check_docs.py` precisam continuar verdes.
- Commits com a identidade do mantenedor (guarda de identidade do projeto ativa).

**Nota de verificação:** o sandbox não tem dotnet — backend **não roda localmente**; o CI do PR é a verificação real. Para não dobrar o custo de CI por task, backend envia teste + implementação no mesmo push (o teste vem primeiro no diff, e a ordem vermelho→verde local é respeitada nas suítes que rodam no sandbox: engine e frontend). O CI vermelho de verdade aparece quando um teste expõe um bug — aí conserta-se e re-pusha.

## Catálogo fechado (valores exatos usados em todas as tasks)

| Symbol | URL CEPEA (base `https://www.cepea.esalq.usp.br/br/indicador/`) | Label | Unidade | Decimais |
| --- | --- | --- | --- | --- |
| SOJA | `soja.aspx` | Soja | `BRL / saca 60 kg` | 2 |
| MILHO | `milho.aspx` | Milho | `BRL / saca 60 kg` | 2 |
| CAFE | `cafe.aspx` | Café | `BRL / saca 60 kg` | 2 |
| ACUCAR | `acucar.aspx` | Açúcar | `BRL / saca 50 kg` | 2 |
| BOI | `boi-gordo.aspx` | Boi Gordo | `BRL / arroba 15 kg` | 2 |
| ALGODAO | `algodao.aspx` | Algodão | `BRL / libra` | 2 |
| TRIGO | `trigo.aspx` | Trigo | `BRL / tonelada` | 2 |
| LARANJA | `citros.aspx` | Laranja | `BRL / caixa 40,8 kg` | 2 |
| ETANOL | `etanol.aspx` (semanal) | Etanol | `BRL / litro` | 4 |

Verificado contra as páginas reais durante a Task 8 (dry-run no Actions com os 9 símbolos, todos coletados): os slugs iniciais do plano (`cafe-arabica.aspx`, `algodao-pluma.aspx`, `laranja.aspx`) não existiam — o menu do CEPEA aponta `cafe.aspx`, `algodao.aspx` e `citros.aspx`. O indicador de etanol é **semanal** (data publicada como intervalo, ex. `21 - 23/12/2026`): o parser usa a data final do intervalo. Unidades/decimais corrigidos pela página real: laranja é caixa de **40,8 kg** e etanol cotado com **4 decimais**.

Preços sintéticos das fixtures novas (data `22/10/2026`, mesma estrutura de `cepea_soja.html`): CAFE `678,50`; ACUCAR `71,25`; BOI `342,10`; ALGODAO `158,34`; TRIGO `1.245,00`; LARANJA `288,75`; ETANOL `2,851`.

## Review Focus

Os cinco modos de falha mais prováveis para quem usa o sistema, cada um com teste na task dona:

1. **Fim de semana/feriado (cotação repetida)** — o usuário espera que a ingestão horária não duplique a cotação do dia: com janela de 24 h, repetir o mesmo preço é no-op. *Teste:* Task 8 valida o flag no workflow; `pipeline.py` já cobre duplicatas em testes existentes (sem mudança).
2. **Página do CEPEA muda de layout** — o usuário espera erro isolado no símbolo afetado e nenhuma gravação inventada. *Teste:* Task 2, fixture sem tabela e fixture sem linha precificada → `parse_page` retorna `None`.
3. **Valor inválido na tabela (`—`, zero, data impossível)** — o usuário espera que a linha seja ignorada, nunca gravada como 0 ou data quebrada. *Teste:* Task 2, fixture com `32/13/2026` e preço `—` → linha pulada.
4. **Símbolo que o frontend não conhece** (API com dado mais novo que o deploy do dashboard) — o usuário espera renderização determinística sem crash. *Teste:* Task 6, `symbolMeta('XPTO')` usa fallback determinístico mesmo após `setKnownMeta`.
5. **API `/meta` indisponível ou mais antiga que o dashboard** — o usuário espera que o dashboard use os valores offline do fallback. *Teste:* Task 6, sem `setKnownMeta` o `symbolMeta` retorna os valores de `KNOWN`.

---

### Task 1: Engine — catálogo de 9 commodities, fonte padrão real e rótulo honesto

**Files:**
- Modify: `src/data-engine/agrodata/config.py`
- Modify: `src/data-engine/agrodata/collectors/__init__.py`
- Test: `src/data-engine/tests/test_config.py`, `src/data-engine/tests/test_collectors.py`

**Interfaces:**
- Consumes: nada (primeira task).
- Produces: `DEFAULT_SYMBOLS: tuple[str, ...]` com os 9 símbolos da tabela; `CEPEA_URLS: dict[str, str]` com as 9 URLs; `Settings.data_source` default `"cepea"`; `Settings.source_label: str | None = None`; `DEFAULT_SOURCE_LABELS: dict[str, str] = {"simulated": "Simulated Market Data", "http": "AgroData API", "cepea": "ESALQ/CEPEA"}` em `config.py`; `build_collector(settings)` passa `source_label=settings.source_label or DEFAULT_SOURCE_LABELS[settings.data_source]`.

- [ ] **Step 1: Escrever os testes que falham** — em `test_config.py`: `test_default_symbols_have_nine_commodities` (assert `DEFAULT_SYMBOLS == ("SOJA","MILHO","CAFE","ACUCAR","BOI","ALGODAO","TRIGO","LARANJA","ETANOL")`); `test_cepea_urls_cover_all_defaults` (assert `set(DEFAULT_SYMBOLS) <= set(CEPEA_URLS)`); `test_default_source_is_cepea` (`Settings` sem `DATA_SOURCE` → `data_source == "cepea"`); `test_source_label_defaults_by_collector` (`Settings()` → `source_label is None`). Em `test_collectors.py`: `test_build_collector_resolves_default_label` — `Settings(database_url="postgresql://u:p@h:5432/d")` (com `data_source` default) → `build_collector(settings).collect` grava `source == "ESALQ/CEPEA"` (use um `requests_mock`/monkeypatch de sessão como os testes existentes de coletor fazem) e `Settings(data_source="simulated", ...)` → `source == "Simulated Market Data"`.

- [ ] **Step 2: Rodar e ver falhar** — Run: `cd src/data-engine && python -m pytest tests/test_config.py tests/test_collectors.py -q`. Expected: FAIL nos testes novos.

- [ ] **Step 3: Implementar em `config.py` e `collectors/__init__.py`** — expandir `DEFAULT_SYMBOLS` e `CEPEA_URLS` conforme a tabela; trocar o default de `data_source` para `"cepea"`; `source_label: str | None = None` (descrição atualizada: "None = rótulo padrão do coletor"); em `build_collector`, resolver o rótulo com `DEFAULT_SOURCE_LABELS` e passá-lo como string concreta para os três coletores (remover o `source_label` default do parâmetro do `SimulatedCollector`/`CepeaCollector`? Não — os defaults dos coletores ficam intactos para uso direto; `build_collector` só deixa de passar "Simulated Market Data" para o cepea).

- [ ] **Step 4: Rodar e ver passar** — Run: `cd src/data-engine && ruff check . && ruff format --check . && mypy agrodata && python -m pytest tests/ -q`. Expected: PASS total (o default novo pode quebrar asserts antigos de `test_config` que fixam `simulated` — atualizá-los neste passo, mantendo um teste que fixe `cepea`).

- [ ] **Step 5: Commit** — `feat(engine): catalogo de 9 commodities com fonte CEPEA como padrao`

### Task 2: Engine — fixtures e parser das 7 commodities novas

**Files:**
- Create: `src/data-engine/tests/fixtures/cepea_cafe.html`, `cepea_acucar.html`, `cepea_boi.html`, `cepea_algodao.html`, `cepea_trigo.html`, `cepea_laranja.html`, `cepea_etanol.html`
- Modify: `src/data-engine/tests/test_cepea.py`

**Interfaces:**
- Consumes: `parse_page(html, symbol)` e `CEPEA_FALLBACK_URLS` de `collectors/cepea.py` (sem mudança de assinatura).
- Produces: cobertura de parse por commodity; nada exportado novo.

- [ ] **Step 1: Escrever os testes que falham (antes das fixtures existirem)** — em `test_cepea.py`, parametrizado `test_parse_page_reads_each_new_commodity[(symbol, fixture, expected_price)]` com os pares exatos do plano (`CAFE/678.50`, `ACUCAR/71.25`, `BOI/342.10`, `ALGODAO/158.34`, `TRIGO/1245.00`, `LARANJA/288.75`, `ETANOL/2.851`), cada um com `datetime(2026, 10, 22, tzinfo=UTC)`. Mais três testes-pino de robustez: `test_parse_page_returns_none_without_a_table` (HTML sem `<table>`), `test_parse_page_returns_only_one_sample_for_the_soja_fixture` (o parser para na linha mais recente), `test_parse_page_ignores_impossible_dates` (fixture inline com `<td>32/13/2026</td><td>100,00</td>` → `None`).

- [ ] **Step 2: Rodar e ver falhar** — Run: `python -m pytest tests/test_cepea.py -q`. Expected: FAIL nos parametrizados (fixtures não existem); os pinos de robustez podem já passar — se algum falhar, é bug real do parser e se conserta em `cepea.py` neste plano.

- [ ] **Step 3: Criar as 7 fixtures** — copiar `tests/fixtures/cepea_soja.html` para `cepea_<symbol-lower>.html`, trocando apenas: título/`summary` (ex.: "Indicador do café"), a primeira célula de preço (`<strong>` da linha `22/10/2026`) pelos valores da tabela de fixtures do plano, e a célula `1.380,00` de 3 linhas atrás por um valor com o mesmo padrão da commodity (ex.: café `1.410,00`). Estrutura de colunas e datas idênticas à da soja.

- [ ] **Step 4: Rodar e ver passar** — Run: `python -m pytest tests/test_cepea.py -q` e depois os gates do CI de engine: `ruff check . && ruff format --check . && mypy agrodata && python -m pytest tests/ -q`. Expected: PASS (cobertura ≥ 80 é enforcement da config de teste, os pinos novos só acrescentam caso de teste).

- [ ] **Step 5: Commit** — `test(engine): fixtures e parse das 7 commodities CEPEA novas`

### Task 3: API — catálogo de metadados e `GET api/commodities/meta`

**Files:**
- Create: `src/backend/AgroData.Application/DTOs/CommodityMetaResponse.cs`, `src/backend/AgroData.Application/Metadata/CommodityCatalog.cs`
- Modify: `src/backend/AgroData.API/Controllers/CommoditiesController.cs`
- Test: `src/backend/AgroData.Tests/Api/CommoditiesEndpointTests.cs`

**Interfaces:**
- Consumes: nada da engine.
- Produces: `record CommodityMetaResponse(string Symbol, string DisplayName, string Unit, int Decimals)`; `static class CommodityCatalog { public static IReadOnlyList<CommodityMetaResponse> All { get; } }` com as 9 entradas exatas da tabela do plano; rota `GET api/commodities/meta` → `200 OK` com `IReadOnlyList<CommodityMetaResponse>` e header `Cache-Control: public, max-age=86400`.

- [ ] **Step 1: Escrever o teste** — em `CommoditiesEndpointTests.cs`: `GET /api/commodities/meta` retorna 200, 9 itens, ordenado por símbolo, e o item `SOJA` tem `displayName == "Soja"`, `unit == "BRL / saca 60 kg"`, `decimals == 2`; item `ETANOL` tem `decimals == 3`. (Padrão dos testes existentes: `ApiFactory` + client JSON.)

- [ ] **Step 2: Implementar** — DTO e catálogo com os valores exatos da tabela; endpoint `[HttpGet("meta")]` no controller, sem ETag (dado estático), `Response.Headers.CacheControl = "public, max-age=86400"`, retorno ordenado por `Symbol` (ordinal).

- [ ] **Step 3: Commit + push** — `feat(api): catalogo de metadados das commodities em GET /meta`

- [ ] **Step 4: Abrir o PR de acompanhamento** — criar PR do branch (uma única PR da rodada, atualizada a cada task) e `gh pr checks <n> --watch`. Expected: build backend, testes e CodeQL verdes — o CI é a verificação real desta task (sem dotnet no sandbox). **Todos os passos "CI" das tasks seguintes usam este PR.**

### Task 4: API — limiares de alerta por commodity

**Files:**
- Modify: `src/backend/AgroData.Application/Alerts/AlertOptions.cs`, `src/backend/AgroData.Application/Alerts/AlertEvaluator.cs`, `src/backend/AgroData.API/appsettings.json`
- Test: `src/backend/AgroData.Tests/Application/AlertEvaluatorTests.cs`

**Interfaces:**
- Consumes: `AlertOptions` e `AlertEvaluator.Evaluate(snapshots, options)` (existentes).
- Produces: `AlertOptions.SymbolThresholds: Dictionary<string, double>` (default vazio, bound de `Alerts:SymbolThresholds`); `AlertEvaluator.ThresholdFor(string symbol, AlertOptions options) -> double` (override por símbolo, senão `ThresholdPercent`); `Evaluate` usa `ThresholdFor` por snapshot. Severidade (`SeverePercent`) continua global.

- [ ] **Step 1: Escrever os testes que falham** — (a) `test_symbol_threshold_override_triggers_earlier`: opções com `ThresholdPercent = 1.5` e `SymbolThresholds = { ["BOI"] = 0.5 }`; snapshot BOI com `DeltaPercent = 0.7` vira alerta; snapshot SOJA com o mesmo delta não vira. (b) `test_unknown_symbol_uses_global_threshold`: símbolo ausente do dicionário com delta `1.0` não vira alerta (global 1.5). (c) `test_symbol_thresholds_bound_from_config`: `ApiFactory` com configuração em memória `Alerts:SymbolThresholds:BOI = 0.5` → endpoint `api/alerts` dispara para BOI com movimento de 0.7%.

- [ ] **Step 2: Implementar** — `SymbolThresholds` em `AlertOptions` (com comentário sobre casing: chave = símbolo uppercase); `ThresholdFor` público para reuso do histórico (Task 5); `Evaluate` substitui o `threshold` fixo por `ThresholdFor(snapshot.Symbol, options)` por snapshot; `appsettings.json` ganha `"SymbolThresholds": {}` dentro de `Alerts` (documentação viva de que a seção existe).

- [ ] **Step 3: CI verde** — commit (`feat(alertas): limiares por commodity configuraveis`), push e `gh pr checks <n> --watch`. Expected: PASS.

### Task 5: API — histórico de alertas recalculado e `GET api/alerts/history`

**Files:**
- Modify: `src/backend/AgroData.Application/Alerts/AlertEvaluator.cs`, `src/backend/AgroData.Application/Alerts/AlertService.cs` (interface + implementação), `src/backend/AgroData.API/Controllers/AlertsController.cs`
- Test: `src/backend/AgroData.Tests/Application/AlertEvaluatorTests.cs`, `src/backend/AgroData.Tests/Api/AlertsAndExportEndpointTests.cs`

**Interfaces:**
- Consumes: `ICommodityService.GetLatestPricesAsync` (símbolos com cotação) e `GetHistoryAsync(symbol, points)` → `CommodityHistoryResponse` (`Points` cronológico, `PricePointResponse(Timestamp, Price)`); `ThresholdFor` da Task 4; `PriceAlert` (DTO existente, campos `Symbol, Kind, Severity, Price, ReferencePrice, ChangePercent, Timestamp, Message`).
- Produces: `AlertEvaluator.EvaluateHistory(IReadOnlyList<PricePointResponse> points, string symbol, AlertOptions options) -> IReadOnlyList<PriceAlert>` — para cada par consecutivo, `change% = (b.Price - a.Price) / a.Price * 100`; dispara quando `|change%| >= ThresholdFor(symbol, options)`; `Timestamp` do par é o do ponto mais novo; severidade por `SeverePercent` global; mensagem com o mesmo template de `Build` em cultura invariante (ex.: `SOJA subiu 2.10% (136.42 → 139.29).`); `IAlertService.GetAlertHistoryAsync(int days, CancellationToken) -> IReadOnlyList<PriceAlert>` — por símbolo, pega `min(days * 24, 500)` pontos; rota `GET api/alerts/history?days=7` (clamp 1–90, default 7), header de cache igual ao de alertas ativos.

- [ ] **Step 1: Escrever os testes que falham** — no avaliador: (a) série de 3 pontos com salto de +2% no meio → 1 alerta `PriceSpike` com `Timestamp` do ponto novo; (b) série plana → vazio; (c) queda de -4% com `SeverePercent=3` → severidade `Critical`; (d) `SymbolThresholds` de Task 4 respeitado (BOI 0.5). No endpoint: `GET /api/alerts/history?days=30` com seed de cotações que cruzam o limiar → 200, itens ordenados por timestamp desc, forma idêntica a `PriceAlert`; `days=0` → 400 (ValidationProblem).

- [ ] **Step 2: Implementar** — `EvaluateHistory` como função pura no `AlertEvaluator` (reuso do template de mensagem: extrair o `Build` atual para aceitar preço/referência/timestamp explícitos); `AlertService` ganha `GetAlertHistoryAsync` (limitar ao `MaxAlerts` depois de ordenar); controller com o clamp e os XML-docs no padrão do arquivo (remark: "histórico é recalculado sobre as cotações e reflete os limiares atuais, não os vigentes na época").

- [ ] **Step 3: CI verde** — commit (`feat(alertas): historico de disparos recalculado com GET /history`), push e `gh pr checks <n> --watch`. Expected: PASS.

### Task 6: Frontend — metadados da API, 9 commodities e decimais corretos

**Files:**
- Modify: `src/frontend/src/api/commodities.js`, `src/frontend/src/lib/symbols.js`, `src/frontend/src/lib/format.js`, `src/frontend/src/components/TickerCard.jsx`, `src/frontend/src/App.jsx`
- Create: `src/frontend/src/hooks/useCommodityMeta.js`
- Test: `src/frontend/src/lib/symbols.test.js`, `src/frontend/src/lib/format.test.js`

**Interfaces:**
- Consumes: `requestJson` de `api/client.js`; `GET api/commodities/meta` (Task 3); `symbolMeta(symbol)` usado por `TickerCard`/`MarketChart` (sem mudar essas chamadas).
- Produces: `fetchCommodityMeta(options) -> [{symbol, displayName, unit, decimals}]`; `setKnownMeta(list)` em `symbols.js` (merge case-insensitive sobre `KNOWN`); `symbolMeta(symbol)` com ordem dinâmico → `KNOWN` → fallback determinístico, agora incluindo `decimals` (default 2) em todos os caminhos; `PALETTE` estendido para 9 cores (adicionar `#4ade80`, `#f472b6`, `#fb7185`, `#38bdf8`, `#a3e635` com tints `rgba(r, g, b, 0.12)`); `KNOWN` estendido com os 9 pares label/unit/decimais da tabela do plano e cor explícita `PALETTE[i]` na ordem da tabela; `formatCurrency(value, digits = 2)` com cache de formatador por `digits`; `useCommodityMeta()` — fetch único no mount, chama `setKnownMeta`, engole erro (fallback offline).

- [ ] **Step 1: Escrever os testes que falham** — `symbols.test.js`: `test_set_known_meta_overrides_fallback` (`setKnownMeta([{symbol: 'xpto', displayName: 'Teste', unit: 'BRL / teste', decimals: 1}])` → `symbolMeta('XPTO').label === 'Teste'`, `decimals === 1`); `test_known_nine_commodities_have_units` (para cada símbolo da tabela: label e unit exatos); `test_fallback_still_deterministic_without_meta` (símbolo desconhecido mantém cor estável e `decimals === 2`). `format.test.js`: `formatCurrency(2.851, 3) === 'R$ 2,851'` e `formatCurrency(2.851) === 'R$ 2,85'`.

- [ ] **Step 2: Rodar e ver falhar** — Run: `cd src/frontend && npm run test`. Expected: FAIL nos testes novos.

- [ ] **Step 3: Implementar** — mudanças conforme Interfaces; `TickerCard` troca a formatação do preço para `formatCurrency(snapshot.price, meta.decimals ?? 2)`; `App.jsx` chama `useCommodityMeta()` uma vez; `api/commodities.js` ganha `fetchCommodityMeta` (campos defensive como `fetchSnapshots` faz).

- [ ] **Step 4: Rodar a suíte toda** — Run: `npm run lint && npm run test && npm run build`. Expected: PASS, suíte anterior + novos.

- [ ] **Step 5: Commit** — `feat(dashboard): metadados de 9 commodities com unidade e decimais reais`

### Task 7: Frontend — histórico de disparos no painel de alertas

**Files:**
- Modify: `src/frontend/src/api/alerts.js`, `src/frontend/src/components/AlertPanel.jsx`, `src/frontend/src/App.jsx`
- Create: `src/frontend/src/hooks/useAlertHistory.js`
- Test: `src/frontend/src/api/alerts.test.js`, `src/frontend/src/components/components.test.jsx`

**Interfaces:**
- Consumes: `normalizeAlert(raw)` (payload de `PriceAlert` é o mesmo shape) e `fetchAlerts` existentes; `GET api/alerts/history?days=7` (Task 5); `RelativeTime` para timestamps.
- Produces: `fetchAlertHistory(days = 7, options)` → `normalizeAlert` em cada item; `useAlertHistory({ days = 7 } = {})` → `{ history, status }`, fetch no mount e a cada 60 s, engole erro como `useAlerts`; `AlertPanel` ganha seção "Disparos recentes" — lista compacta (símbolo, mensagem, `RelativeTime`), badge com contagem, vazia por padrão quando 0 itens, estados loading/erro já no padrão do painel.

- [ ] **Step 1: Escrever os testes que falham** — `alerts.test.js`: `test_fetch_alert_history_normalizes_payload` (payload fake → campos normalizados, `days` vai como query param). `components.test.jsx`: painel com `history` de 1 item renderiza a mensagem e o símbolo; com `[]` renderiza o texto "Nenhum disparo nos últimos 7 dias."; com fetch rejeitado não quebra o painel principal.

- [ ] **Step 2: Rodar e ver falhar** — Run: `cd src/frontend && npm run test`. Expected: FAIL nos novos.

- [ ] **Step 3: Implementar** — hook e API client conforme Interfaces; `AlertPanel` recebe `history`/`status` (props ou hook interno — seguir o padrão atual do painel) e renderiza a seção abaixo dos alertas ativos; `App.jsx` monta o hook junto de `useAlerts`.

- [ ] **Step 4: Rodar a suíte toda** — Run: `npm run lint && npm run test && npm run build`. Expected: PASS.

- [ ] **Step 5: Commit** — `feat(dashboard): historico de disparos de alerta no painel`

### Task 8: Ops — workflow de ingestão na fonte real + verificação das URLs

**Files:**
- Modify: `.github/workflows/data-pipeline.yml`

**Interfaces:**
- Consumes: engine das Tasks 1–2 (9 símbolos/URLs); inputs `symbols` e `dry_run` já existentes no workflow.
- Produces: produção coletando de `DATA_SOURCE=cepea` com dedupe de 24 h; evidência de que as 7 URLs novas respondem com tabela parseável.

- [ ] **Step 1: Trocar o workflow** — no step "Run pipeline": `DATA_SOURCE: cepea` e `--dedupe-window 86400` (no lugar de 1800). Manter `LOG_JSON`, `--json` e os inputs de dispatch como estão.

- [ ] **Step 2: Commit** — `ci(ingestao): fonte CEPEA real com deduplicacao diaria`

- [ ] **Step 3: Verificar as 7 URLs novas com dry-run** — `gh workflow run data-pipeline.yml --ref <branch> -f dry_run=true -f symbols=CAFE,ACUCAR,BOI,ALGODAO,TRIGO,LARANJA,ETANOL`; aguardar (`gh run watch`); ler o step summary (`agrodata check --json`) e o JSON do collect. Expected: `errors: []` e 7 amostras coletadas (dry-run não grava). Se um símbolo vier com erro de rede/404, trocar o slug em `config.py` por um alternativo da lista do plano (com commit `fix(engine): slug do CEPEA para <symbol>`) e repetir o dispatch.

- [ ] **Step 4: CI verde no PR** — push final da task e watch. Expected: PASS (o CI de engine roda com `DATA_SOURCE` explícito de teste, não depende do flip).

### Task 9: Documentação como critério de aceite

**Files:**
- Create: `docs/adr/0010-cepea-fonte-de-producao.md`
- Modify: `docs/product-context.md`, `docs/api.md`, `README.md`, `docs/adr/README.md`, `CHANGELOG.md`

**Interfaces:**
- Consumes: tudo que as Tasks 1–8 entregarem (documentar o que existe, não o que se planeja).
- Produces: documentação validada pelo `check_docs.py` e o ADR da decisão estrutural.

- [ ] **Step 1: ADR 0010** — decisão: CEPEA real como fonte de produção (simulado como fallback de dev/teste); catálogo de metadados na API; histórico de alertas recalculado em vez de persistido (registrar por que a spec mencionava persistir e por que a implementação recomputou); alternativas descartadas. Padrão dos ADRs existentes (contexto, decisão, consequências).

- [ ] **Step 2: `docs/api.md`** — documentar `GET /api/commodities/meta` (9 itens, cache 86400), `GET /api/alerts/history` (parâmetro `days`, clamp, semântica de recálculo), a seção `Alerts:SymbolThresholds` e a nota de cadência diária em dias úteis.

- [ ] **Step 3: `product-context.md` + `README.md`** — sair do estado "simulado/stale": fonte real CEPEA/ESALQ, 9 commodities com unidades, alertas com limiar por commodity e histórico, exportação CSV, cadência diária; roadmap do README atualizado (direção B como próximo passo, C fora de escopo).

- [ ] **Step 4: `docs/adr/README.md` + `CHANGELOG.md`** — linha do 0010 no índice de ADRs; entrada `## [3.3.0] — 2026-12-27` com o resumo visível ao usuário.

- [ ] **Step 5: Validar** — Run: `python3 scripts/check_docs.py`. Expected: "documentação ok" com a contagem maior que 29 arquivos. Commit: `docs: expansao em producao — CEPEA real, 9 commodities, alertas por commodity`

### Task 10: PR final, merge e verificação pós-merge

**Files:** nenhuma mudança de código; operação de git/gh.

- [ ] **Step 1: Revisão da branch inteira** — `gh pr diff <n>` lido de ponta a ponta contra a spec; rodar as suítes locais possíveis (engine + frontend) uma última vez: `python -m pytest` em `src/data-engine`, `npm test -- --run` em `src/frontend`.

- [ ] **Step 2: Checks do PR** — Run: `gh pr checks <n> --watch`. Expected: os **10 checks obrigatórios** verdes (incl. `Guard · identidade`), CodeQL incluído.

- [ ] **Step 3: Merge** — `gh pr merge <n> --squash` (comando simples, sem pipes/redirecionamentos).

- [ ] **Step 4: Pós-merge** — `git fetch origin && git reset --hard origin/main`; confirmar que o commit de merge está no HEAD; aguardar os runs disparados pelo push na `main`: `Guard · identidade`, `CI · Docs` e `Security` verdes; apagar o branch remoto (`git push origin --delete arena/...`).

- [ ] **Step 5: Fechamento** — apresentar `docs/product-context.md` atualizado; conferir os critérios de aceite da spec um a um (fonte real visível na produção acontece na próxima execução horária do Actions).
