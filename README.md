<div align="center">

# 🌿 AgroData Engine

**Plataforma fullstack de inteligência de preços de commodities agrícolas.**

Do pipeline de ingestão ao dashboard em tempo real — Clean Architecture em .NET 10,
data engine em Python tipado e frontend React 19.

[![CI · Backend](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/ci-backend.yml/badge.svg)](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/ci-backend.yml)
[![CI · Frontend](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/ci-frontend.yml/badge.svg)](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/ci-frontend.yml)
[![CI · Data Engine](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/ci-data-engine.yml/badge.svg)](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/ci-data-engine.yml)
[![CI · Docs](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/ci-docs.yml/badge.svg)](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/ci-docs.yml)
[![Security](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/security.yml/badge.svg)](https://github.com/evertonldesouza/AgroData_Engine/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-00d68f.svg)](./LICENSE)

[**Dashboard**](https://evertonldesouza.github.io/AgroData_Engine/) ·
[**API (Swagger)**](https://agro-data-engine.onrender.com/swagger) ·
[**Health**](https://agro-data-engine.onrender.com/health) ·
[Documentação](./docs/README.md) ·
[Arquitetura](./docs/arquitetura.md) ·
[API](./docs/api.md) ·
[ADRs](./docs/adr/)

<img src="./docs/screenshots/dashboard.png" alt="Dashboard do AgroData Engine" width="100%" />

</div>

---

## O problema

Produtores e analistas acompanham commodities agrícolas em planilhas e portais diferentes:
preço sem histórico comparável, variação calculada à mão e nenhuma visão de tendência.
O AgroData Engine resolve isso com **um único fluxo auditável**: um pipeline coleta as
cotações reais do **CEPEA/ESALQ** de 9 commodities (soja, milho, café, açúcar, boi gordo,
algodão, trigo, laranja e etanol), grava em PostgreSQL, a API expõe histórico e tendências,
e o dashboard mostra preço, variação e série temporal com a origem de cada número.

| Camada | Responsabilidade | Stack |
| --- | --- | --- |
| **Data engine** | Coleta, validação, cálculo de médias móveis | Python 3.12 · SQLAlchemy · pandas · pydantic |
| **API** | Leitura, agregação, contrato REST | .NET 10 · Clean Architecture · EF Core |
| **Dashboard** | Visualização e monitoramento | React 19 · Vite · Tailwind CSS v4 |
| **Infra** | Banco, CI/CD, deploy | PostgreSQL · Docker · GitHub Actions · Render |

## Destaques de engenharia

- **Clean Architecture de verdade** — quatro camadas com dependências apontando para dentro
  (`Domain ← Application ← Infrastructure ← API`) e regras de negócio puras em
  [`TrendCalculator`](./src/backend/AgroData.Application/Common/TrendCalculator.cs), testáveis sem banco.
- **API pronta para produção** — Problem Details (RFC 9457), exception handler global, health
  checks de *liveness* e *readiness*, rate limiting por IP, compressão de resposta, CORS
  configurável, OpenAPI público em `/swagger` e **cache HTTP com `ETag`/`304`** (o polling do
  dashboard deixa de custar uma consulta por cliente — [ADR 0006](./docs/adr/0006-http-caching-and-conditional-get.md)).
- **Data engine tipado e resiliente** — `mypy --strict`, configuração validada com
  `pydantic-settings`, retry com backoff no coletor HTTP **e na escrita no banco**,
  isolamento de erro por símbolo, janela de deduplicação e relatório estruturado de cada
  execução. Inclui o **coletor CEPEA/ESALQ** (parser de HTML verificável offline com
  `agrodata verify-source`).
- **Frontend honesto** — o gráfico consome `/history` do banco (não inventa pontos a partir do
  polling), com backoff exponencial, pausa em aba oculta, cancelamento de requisições,
  *lazy loading* do Recharts e *error boundary*. **Painel de alertas** de variação (severidade
  ordenada) e **exportação CSV** de qualquer commodity, direto do endpoint.
- **Observabilidade pragmática** — `/metrics` no formato Prometheus (latência em histograma,
  contadores por rota e status, requisições em voo) e `X-Response-Time-Ms` em toda resposta,
  sem adicionar dependência ([ADR 0007](./docs/adr/0007-prometheus-metrics-in-process.md)).
- **Segurança no CI** — CodeQL para C#, TypeScript e Python, `dotnet list package --vulnerable`,
  `npm audit` e `pip-audit`, além de varredura semanal agendada.
- **265 testes automatizados** — 103 no backend (xUnit + Moq + `WebApplicationFactory` sobre SQLite),
  75 no data engine (94% de cobertura) e 87 no frontend (98% das linhas de `lib/` e `api/`).
- **CI/CD completo e documentado** — um workflow por domínio (backend com testes + build da
  imagem Docker, frontend com lint/test/build, data engine com ruff/mypy/pytest), documentos
  verificados por CI, ingestão horária, Dependabot por ecossistema e deploy automático do
  dashboard na branch `gh-pages` (GitHub Pages). O que é gate e como reverter está em
  [`docs/ci-cd.md`](./docs/ci-cd.md).
- **Padrões escritos, não tácitos** — convenções de código, estratégia de teste, controles de
  segurança e processo de CI/CD têm documento próprio, checklist de PR e verificação
  automática (`python scripts/check_docs.py`). Documentação é critério de aceite, não
  cortesia ([ADR 0008](./docs/adr/0008-documentacao-como-criterio-de-aceite.md)).

## Padrões e documentação

O padrão adotado é simples: **cada tipo de decisão tem um documento com dono** e a
documentação passa por CI como o código ([ADR 0008](./docs/adr/0008-documentacao-como-criterio-de-aceite.md)).

| Documento | O que fixa |
| --- | --- |
| [Padrões de código](./docs/padroes-codigo.md) | convenções de C#, Python, React e SQL; o que não fazer |
| [Testes](./docs/testes.md) | pirâmide por módulo, cobertura exigida, o que cada mudança precisa testar |
| [Segurança](./docs/seguranca.md) | modelo de ameaça, controles implementados (com caminho no código) e checklist de PR |
| [CI/CD](./docs/ci-cd.md) | workflows, required checks, merge/release, deploy e rollback |
| [API](./docs/api.md) | contrato HTTP completo: rotas, erros, cache, CSV, alertas, métricas |
| [Arquitetura](./docs/arquitetura.md) | camadas, fluxo de uma requisição, modelo de dados |
| [Identidade e autoria](./docs/identidade-e-autoria.md) | como o histórico garante que o commit é seu |
| [ADRs](./docs/adr/README.md) | por que cada decisão estrutural foi tomada |
| [Índice da documentação](./docs/README.md) | onde documentar o quê |

O `CI · Docs` reprova link quebrado, página fora do índice e ADR sem entrada na tabela; e
avisa quando `src/` muda sem nenhum documento acompanhar.

## Arquitetura

```mermaid
flowchart LR
    subgraph Actions["GitHub Actions · cron horário"]
        DE["Data Engine<br/>Python"]
    end

    subgraph DB["PostgreSQL (Supabase)"]
        T[("Commodities<br/>Id · Symbol · Price<br/>Timestamp · Source")]
    end

    subgraph API[".NET 10 API"]
        C["Controllers"] --> S["Application<br/>use cases"]
        S --> D["Domain<br/>entities + contracts"]
        R["Infrastructure<br/>EF Core"] -.implementa.-> D
        S --> R
    end

    FE["React 19 Dashboard<br/>GitHub Pages"]

    DE -- "INSERT (SQLAlchemy)" --> T
    T -- "SELECT (EF Core)" --> R
    FE -- "GET /api/commodities" --> C
    FE -- "GET /api/commodities/history" --> C
    C -- "GET /health/ready" -.-> T
```

Detalhes de camadas, fluxo de uma requisição e modelo de dados em
[`docs/arquitetura.md`](./docs/arquitetura.md).

## API

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/api/commodities` | Snapshot por commodity: preço, anterior, variação, tendência e sparkline |
| `GET` | `/api/commodities/history?symbol=SOJA&points=60` | Série histórica + média móvel de 7 pontos |
| `GET` | `/api/commodities/{id}` | Cotação individual |
| `GET` | `/api/commodities/export?symbol=SOJA&points=500` | Série histórica em CSV (download) |
| `GET` | `/api/alerts` | Movimentos acima do limite, por severidade |
| `GET` | `/api/analytics/volatility?symbol=CAFE&days=500` | Volatilidade diária e anualizada (×√252), com n |
| `GET` | `/api/analytics/seasonality?symbol=CAFE` | Retorno mensal por mês-calendário (mês sem amostra = `null`) |
| `GET` | `/api/analytics/correlation?symbol=CAFE&days=500` | Pearson com USD/BRL; `null` + motivo com amostra pequena |
| `GET` | `/metrics` | Métricas de requisição (formato Prometheus) |
| `GET` | `/health` · `/health/live` · `/health/ready` | Status agregado, liveness e readiness |
| `GET` | `/swagger` | Documentação interativa (OpenAPI) |

```jsonc
// GET /api/commodities
[
  {
    "id": 241,
    "symbol": "SOJA",
    "price": 136.42,
    "previousPrice": 134.21,
    "delta": 2.21,
    "deltaPercent": 1.65,
    "trend": "up",
    "timestamp": "2026-10-22T14:02:00Z",
    "source": "ESALQ/CEPEA",
    "history": [130.1, 132.4, 134.21, 136.42]
  }
]
```

`GET /api/commodities` e `/history` respondem `304 Not Modified` quando o `If-None-Match`
confere com o `ETag` atual — o dashboard aproveita isso (`Cache-Control: public, max-age=20`).
Contrato completo, cache, CSV, alertas, métricas, erros e versionamento em
[`docs/api.md`](./docs/api.md).

## Rodando localmente

Pré-requisitos: Docker, .NET 10 SDK, Node 20+ e Python 3.11+.

```bash
# 1. Banco + API em containers
cp .env.example .env
docker compose up -d --build
# API:      http://localhost:5072/swagger
# Health:   http://localhost:5072/health

# 2. Popular o banco com cotações
cd src/data-engine
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
export DATABASE_URL="postgresql://admin:mysecretpassword@localhost:5432/agro_data_engine"
agrodata init-db && agrodata collect

# 3. Dashboard
cd ../../src/frontend
npm install && npm run dev
# http://localhost:5173
```

Sem Docker? Rode a API com `dotnet run --project src/backend/AgroData.API` e suba o
PostgreSQL com `docker compose up -d database`.

## Qualidade

```bash
# Backend (.NET)
dotnet test src/backend/AgroData.Tests

# Data engine (Python)
cd src/data-engine && pytest && ruff check . && mypy agrodata

# Frontend (React)
cd src/frontend && npm run lint && npm run test && npm run build

# Documentação (links, índice, ADRs)
python scripts/check_docs.py
```

| Suíte | Ferramentas | Casos | Gate |
| --- | --- | --- | --- |
| Backend | xUnit · Moq · SQLite · `WebApplicationFactory` | 103 | cobertura coletada (sem limite numérico) |
| Data engine | pytest · `pytest-cov` | 75 | cobertura ≥ 80% (hoje 94%) |
| Frontend | Vitest · `renderToStaticMarkup` · v8 coverage | 87 | linhas e funções ≥ 80% (hoje 98%) |
| Documentação | `scripts/check_docs.py` | todo `*.md` | links, índice e ADRs válidos |

Cada conjunto roda em um workflow próprio, acionado apenas quando a pasta correspondente
muda; o backend também constrói a imagem Docker a cada mudança, garantindo que o deploy no
Render continue funcionando. Detalhes e justificativa de cada gate em
[`docs/testes.md`](./docs/testes.md) e [`docs/ci-cd.md`](./docs/ci-cd.md).

## Decisões de engenharia

Trade-offs documentados como ADRs — o "porquê" importa mais que o "o quê":

- [ADR 0001](./docs/adr/0001-clean-architecture.md) — quatro camadas e a direção das dependências
- [ADR 0002](./docs/adr/0002-shared-postgres-schema.md) — um schema, dois runtimes (Python + .NET)
- [ADR 0003](./docs/adr/0003-per-symbol-queries.md) — consultas por símbolo em vez de window function
- [ADR 0004](./docs/adr/0004-public-read-only-api.md) — API pública somente leitura, sem JWT
- [ADR 0005](./docs/adr/0005-polling-over-websockets.md) — polling com backoff em vez de WebSocket
- [ADR 0006](./docs/adr/0006-http-caching-and-conditional-get.md) — cache em processo + `ETag`/`304`
- [ADR 0007](./docs/adr/0007-prometheus-metrics-in-process.md) — métricas Prometheus sem OpenTelemetry
- [ADR 0008](./docs/adr/0008-documentacao-como-criterio-de-aceite.md) — documentação como critério de aceite, verificada por CI

## Estrutura do repositório

```text
.
├── src/
│   ├── backend/                 # .NET 10 — 4 projetos + testes
│   │   ├── AgroData.Domain/         # entidades, enums, contratos
│   │   ├── AgroData.Application/    # DTOs, use cases, regras de preço
│   │   ├── AgroData.Infrastructure/ # EF Core, repositórios, migrations
│   │   ├── AgroData.API/            # controllers, middleware, health checks
│   │   └── AgroData.Tests/          # unitários, integração e API
│   ├── data-engine/             # pacote Python instalável (`agrodata`)
│   └── frontend/                # React 19 + Vite + Tailwind v4
├── docs/                        # índices, padrões, API, arquitetura, ADRs
│   ├── README.md                    # onde documentar o quê + definição de pronto
│   ├── padroes-codigo.md · testes.md · seguranca.md · ci-cd.md
│   ├── api.md · arquitetura.md · product-context.md
│   └── adr/                         # decisões estruturais (0001–0008)
├── scripts/                    # check_docs.py (docs no CI) · guard_identity.py (autoria)
├── .githooks/commit-msg         # hook versionado: barra coautoria de ferramenta
├── .github/workflows/           # CI por domínio + docs + segurança + deploy + ingestão
├── Dockerfile · docker-compose.yml · render.yaml
└── README.md
```

## Roadmap

- [ ] Autenticação JWT + RBAC para endpoints administrativos ([ADR 0004](./docs/adr/0004-public-read-only-api.md))
- [ ] Gate numérico de cobertura no backend (hoje a cobertura é só coletada — ver [testes.md](./docs/testes.md))
- [x] Coletor real de cotações — CEPEA/ESALQ em produção com 9 commodities ([ADR 0010](./docs/adr/0010-cepea-fonte-de-producao.md))
- [x] Alertas de variação com limiar por commodity e histórico de disparos no dashboard — falta o envio ativo
- [x] Fase B — backfill de séries completas, dólar PTAX e analytics (volatilidade, sazonalidade, correlação com o dólar) ([ADR 0011](./docs/adr/0011-dolar-e-analytics.md)); clima/CONAB ficam para a fase seguinte
- [ ] Notificação de alertas por e-mail/Telegram a partir do pipeline
- [ ] Séries de médias móveis persistidas no warehouse (hoje calculadas on-the-fly)
- [ ] Coletor OpenTelemetry → Grafana (hoje: `/metrics` compatível com Prometheus)
- [x] Documentação padronizada e verificada no CI (`docs/`, ADR 0008)

## English summary

**AgroData Engine** is a full-stack commodity price intelligence platform for the
Brazilian agribusiness market. A typed Python ingestion engine collects prices into
PostgreSQL, a .NET 10 API built with Clean Architecture exposes them with trend
analytics, and a React 19 dashboard renders real historical series with polling,
backoff and accessibility in mind. Read endpoints serve `ETag`/`304` and a short-lived
server cache, prices can be exported as CSV, threshold alerts are surfaced in the UI,
and `/metrics` exposes Prometheus-compatible counters and latency histograms. The
repository ships with 265 automated tests, seven CI workflows (per module, docs, CodeQL
and dependency audits), Docker/Render deployment, and written standards for code, tests,
security and CI/CD — enforced by CI, because documentation nobody checks rots.

---

<div align="center">

Desenvolvido por **Everton L. de Souza** · [MIT](./LICENSE)

</div>
