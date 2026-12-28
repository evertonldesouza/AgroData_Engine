# Desenho — Fase B: profundidade analítica sobre dados reais

- **Data:** 2026-12-28
- **Status:** aguardando aprovação do mantenedor
- **Depende de:** fase A concluída (CEPEA real em produção, 9 commodities — [desenho A](./2026-12-27-expansao-agrodata-design.md), [ADR 0010](../../adr/0010-cepea-fonte-de-producao.md))
- **Contexto de produto:** [product-context.md](../../product-context.md)

## Intenção e porquê

A fase A ligou a fonte real e ampliou a cobertura: hoje o AgroData responde
"quanto está agora" e "para onde foi nos últimos pontos". A direção B
acordada no brainstorming é dar **profundidade** — transformar o acumulado
de cotações em análises que um produtor/analista realmente usa:

- **Histórico longo** (anos, não semanas) para dar contexto de safra;
- **Volatilidade** para dimensionar o risco do preço de hoje;
- **Sazonalidade** para mostrar o padrão mensal de cada commodity;
- **Correlação com o dólar** — a variável que mais move o agro brasileiro.

É a mudança de "vitrine de preços" para "plataforma de inteligência de
mercado" — e é o que diferencia o projeto no portfólio: análise, não só
ingestão.

## Objetivos

1. **Backfill de histórico longo**: popular o warehouse com a série completa
   do CEPEA (para café, **desde 1996** — as páginas "Série de preços" têm o
   histórico diário inteiro em uma página), de forma idempotente e sob
   demanda, por commodity.
2. **Dólar no warehouse**: cotação PTAX/BCB diária gravada como série própria
   (sem migração de schema — ver decisão 2), para alimentar correlação.
3. **Analytics na API** (somente leitura, on-the-fly + cache — mesma
   filosofia de recomputar do projeto): volatilidade, sazonalidade e
   correlação por commodity.
4. **Dashboard**: painel "Análises" com as três visões, consumindo os novos
   endpoints.
5. **Documentação como critério de aceite**: ADR 0011 (dólar no warehouse +
   abordagem de analytics), `api.md`, `product-context.md`, README, CHANGELOG.

## Não-objetivos (desta fase)

- **Autenticação/escrita** ([ADR 0004](../../adr/0004-public-read-only-api.md) continua valendo).
- **Clima/INMET** e **estimativas CONAB** — ficam para "B-próxima": fontes
  com risco próprio (arquivos XLSX/PDF, cadência de safra) e merecem spike e
  desenho próprios. Entram no roadmap como próximos passos, não neste desenho.
- **Previsão/ML** — nada de "prever preço"; só estatística descritiva honesta.
- **Notificações push** — segue fora (dashboards já mostram alertas).
- **Materialização de agregados em tabela** — recomputar é barato nestes
  volumes (mesma decisão do histórico de alertas, [ADR 0010](../../adr/0010-cepea-fonte-de-producao.md)).

## Anti-objetivos (o que seria fracasso)

- Correlação exibida sem mostrar **quantos dias alinhados** a sustentam
  (estatística sem n é desonestidade com máscara).
- Backfill que grava preço com timestamp inventado ou duplicado — dedupe por
  `(símbolo, data)` é obrigatório e idempotência é testada.
- Volatilidade anualizada sem explicar a convenção (√252) no painel.
- Dólar vazando nas superfícies de commodity (cartões, gráfico principal,
  alertas) como se fosse commodity — filtro obrigatório.

## Restrições

- **Série de preços CEPEA**: página única com o histórico inteiro, formato
  numérico **diferente** do indicador diário (ponto como decimal:
  `123.09`), datas únicas (etanol segue semanal, com intervalo). Parser
  novo e separado, com fixture por formato; `verify-source` cobre ambos.
- **PTAX/BCB (Olinda)**: API pública OData sem chave; **inacessível tanto do
  sandbox quanto do leitor de páginas desta sessão** — a validação real
  acontece por dry-run no Actions (padrão da fase A), com plano de fallback
  documentado na implementação (a própria série CEPEA traz coluna "US$",
  que permite derivar o FX implícito por commodity como último recurso).
- **Volumes**: ~7 mil linhas de café (1996–2026) × 9 commodities ≈ dezenas
  de milhares de linhas novas — inserção em lotes, um workflow manual
  dedicado (não no cron horário).
- **Alinhamento de calendários**: feriados do mercado físico e do câmbio
  diferem; correlação usa **junção interna por data** e expõe o n resultante.
- **Cap de 500 pontos** do `/history` existente não muda; as análises
  consultam o warehouse diretamente (sem passar por esse limite).
- **Infra atual** (Render + Pages + Actions) não muda.

## Abordagens consideradas

### B — Backfill + dólar + analytics on-the-fly + painel ✅ proposta

É a sequência com menor risco e maior valor: dado longo primeiro (sustenta
sazonalidade), dólar segundo (sustenta correlação), endpoints após (podem
ser testados com fixture), painel por último (consome contrato pronto).

### Alternativa 1 — Analytics no engine Python expostos via API HTTP ❌

Calcular no engine e o backend C# consultar o engine. Rejeitada: cria uma
dependência de runtime entre os dois serviços, contra o desenho atual onde a
API lê o banco direto; o engine já escreve, a leitura é papel da API.

### Alternativa 2 — Tabela própria de câmbio (`FxRates`) ❌

Rejeitada pelos mesmos motivos do ADR 0010 não persistir eventos: migração
EF fora da cobertura dos testes (`EnsureCreated`) e um segundo caminho de
consulta para o mesmo shape de dado `(Symbol, Price, Timestamp, Source)`.

### Alternativa 3 — Analytics no frontend (JS) ❌

Rejeitada: duplicaria regra estatística fora do backend, escondida do
`/swagger`, e descarregaria séries inteiras ao cliente.

## O que já existe (achado do reconhecimento)

| Capacidade | Estado hoje | Onde |
| --- | --- | --- |
| Módulo de analytics no engine | Média móvel, tendência, `build_frame` (pandas) pronto | `src/data-engine/agrodata/analytics.py` |
| Série completa do CEPEA | Página única por commodity com todo o histórico diário (café desde 02/09/1996, colunas Data / R$ / US$), slug `series/{commodity}.aspx?id={id}`; ids conhecidos: café `23`, etanol `103` | `cepea.org.br/br/indicador/series/...` |
| Parser de faixa semanal | Aceito desde a fase A (etanol) | `collectors/cepea.py` |
| Deduplicação por janela | `_is_duplicate` (timestamp+preço) e cap por linha | `pipeline.py` |
| CLI com subcomandos | `collect`, `check`, `verify-source` | `agrodata/cli.py` |
| Cache de leitura e padrão de endpoint | TTL + `Cache-Control` + ETag | `CachingOptions`, controllers |
| Workflow manual dedicado | `workflow_dispatch` com inputs já existe no pipeline | `data-pipeline.yml` |
| Tabela genérica `Commodities` | `(Symbol, Price, Timestamp, Source)` — comporta série de câmbio sem migração | `models.py` |

## O desenho (em fases, nesta ordem)

### B1 — Backfill de histórico longo (engine + workflow)

1. **Parser de série** em `collectors/cepea.py` (ou módulo irmão
   `cepea_series.py`): extrai todas as linhas `(data, preço)` da página de
   série, com formato de número próprio (ponto decimal, sem separador de
   milhar — validado contra as páginas reais), regra de honestidade igual à
   do indicador (nunca adivinhar preço; linha sem preço é pulada; etanol
   semanal usa a data final). Fixture sintética por formato, como hoje.
2. **Mapa de séries** em `config.py`: `CEPEA_SERIES = {SYMBOL: url}` — os 9
   ids são descobertos do link "Série de preços" de cada página de indicador
   e **validados por dry-run no Actions** (dois ids já conhecidos: café 23,
   etanol 103).
3. **Comando `agrodata backfill --symbol X [--all]`**: baixa a página da
   série, parseia, consulta as datas já presentes no warehouse para o
   símbolo e insere **apenas as ausentes** em lotes (chunked), com relatório
   JSON (`inserted/skipped/errors`) no mesmo formato do collect. Idempotente:
   rodar duas vezes = segunda sem inserção.
4. **Workflow `workflow_dispatch` dedicado** (`.github/workflows/backfill.yml`),
   input `symbol`/`all` + `dry_run`, relatório no step summary. Não entra no
   cron horário.
5. `verify-source` ganha `--series` para diagnosticar página de série offline.

### B2 — Dólar PTAX no warehouse (engine)

1. **Coletor PTAX** (`collectors/ptax.py`): endpoint Olinda
   `CotacaoDolarPeriodo(dataInicial,dataFinalCotacao)` com janela de N dias,
   grava **uma linha por dia útil** (última cotação do dia, `cotacaoVenda`)
   com `Symbol="USD/BRL"` e `Source="PTAX/BCB"`; fixture JSON; parser puro
   offline-testável; janela dedupe idêntica à de commodities.
2. **Decisão de schema (ADR 0011)**: reutilizar `Commodities` para a série
   de câmbio (alternativa `FxRates` rejeitada — ver Abordagens).
3. **Filtro por catálogo**: snapshots, gráfico, cartões, alertas e exportação
   consideram **commodity = símbolo presente em `CommodityCatalog`**
   (C#) — `USD/BRL` não aparece como cartão nem dispara alerta; a série de
   câmbio fica legível pelo endpoint de histórico existente
   (`GET /api/commodities/history?symbol=USD/BRL`) e alimenta a correlação.
4. **Ingestão**: o workflow horário ganha step `agrodata collect-fx` (mesmo
   banco, dedupe 24 h). Dry-run no Actions valida o Olinda; se bloqueado,
   aplicar o fallback documentado (US$ implícito da série CEPEA) com prova.

### B3 — Analytics na API (C#, somente leitura)

Todos sob `/api/analytics/*`, cacheados, documentados no `api.md`, com
DTOs no padrão e testes de endpoint + regra:

1. **`GET /api/analytics/volatility?symbol=&days=30`** — desvio-padrão dos
   retornos diários simples da janela (clamp 5–500), resposta com
   `dailyPercent`, `annualizedPercent` (×√252, convenção no XML-doc) e
   `samples`. Regra pura testável (padrão `TrendCalculator`).
2. **`GET /api/analytics/seasonality?symbol=`** — média e mediana do retorno
   **mensal** (último dia útil vs. último do mês anterior) por mês do ano,
   agregada sobre todo o histórico do símbolo, com `samples` por mês; meses
   sem dado voltam `null` (não zero).
3. **`GET /api/analytics/correlation?symbol=&days=365`** — Pearson entre os
   retornos diários da commodity e do `USD/BRL`, com junção interna por
   data; resposta inclui `correlation`, `samples` (dias alinhados) e
   `minimumSamples` (abaixo de ~30, `correlation` volta `null` com motivo —
   honestidade estatística). Para o etanol (série semanal) a amostra alinhada
   tende a ser pequena: o `null` com motivo é o comportamento esperado, não
   uma regressão.
4. Repository: consultas de janela longa por símbolo (`GetSeriesAsync(symbol,
   fromDate)`) sem passar pelo cap de 500.

### B4 — Painel "Análises" no dashboard

1. Hook `useAnalytics` + clientes em `api/analytics.js` (defensivos, padrão
   existente).
2. **`AnalyticsPanel.jsx`**: seletor de commodity + três visões — barras de
   volatilidade (com convenção √252 visível), gráfico mensal de sazonalidade
   (com n por mês), dispersão/linha dupla de correlação com n exibido e
   estado "amostra insuficiente" quando `correlation` vem `null`.
3. Estados loading/erro/empty no padrão dos componentes atuais; testes em
   `components.test.jsx` + testes de lib.

## Decisões em aberto (para o construtor)

- **Ids das 7 séries restantes** — descobrir dos links das páginas e provar
  por dry-run (como os slugs da fase A).
- **Formato numérico exato das séries** (ponto decimal; separador de milhar
  em valores altos?) — confirmar com página real antes de fixar o parser.
- **Endpoint PTAX** — validar shape/parametrização de datas por dry-run; se
  Olinda bloquear runners, acionar fallback documentado.
- **Janela padrão da correlação** (365 dias?) e limiar de amostra mínima.
- **Visual do painel** (barras vs. tabela; dispersão vs. linha dupla) — a
  critério do construtor dentro do design system atual.

## Riscos e mitigações

| Risco | Mitigação |
| --- | --- |
| Formato numérico da série quebrado/ambíguo (ex. `1.737`) | Parser dedicado com testes de ambiguidade; honestidade: linha dúbia é pulada e logada; fixture por formato |
| Olinda indisponível/bloqueado para runners | Dry-run de validação; fallback documentado (US$ implícito da série CEPEA) com decisão registrada |
| Backfill parcial (run interrompido) | Idempotência por `(símbolo, data)` — rodar de novo completa; relatório JSON mostra o que falta |
| Correlação enganosa com poucos dias | `minimumSamples` com retorno `null` + motivo; n sempre visível no painel |
| Dólar vira "cartão" por engano | Filtro por `CommodityCatalog` nos endpoints de commodity, com teste |
| Página de série mudar | `verify-source --series` offline + fixture; falha isolada por símbolo |

## Critérios de aceite

- [ ] Backfill executado com prova (relatório JSON) e café com série desde os anos 1990 no warehouse
- [ ] `USD/BRL` diário (PTAX) no warehouse; **nenhum** cartão/alerta de commodity inclui dólar (teste)
- [ ] Três endpoints de analytics respondendo com dados reais e documentados no `api.md`
- [ ] Painel "Análises" com volatilidade, sazonalidade e correlação no dashboard
- [ ] Sem regressão nos três conjuntos de testes; cobertura mantida; 10 checks verdes
- [ ] `check_docs.py` verde; ADR 0011, `api.md`, `product-context.md`, README e CHANGELOG atualizados
- [ ] Pós-merge: `Guard · identidade` verde na `main` (zero coautoria de terceiros)
