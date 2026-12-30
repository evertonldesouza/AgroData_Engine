# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e
versionamento [SemVer](https://semver.org/lang/pt-BR/).

## [3.4.1] — 2026-12-28

Correções da Fase B reveladas pelo diagnóstico em produção: o backfill tinha
rodado "verde" sem inserir nada, e o warehouse carregava dados simulados da
fase A misturados às cotações reais.

### Corrigido

- **Coletor de séries lê o workbook real**: o endpoint
  `cepea.org.br/br/indicador/series/{commodity}.aspx?id={id}` responde um
  **workbook Excel 5.0 (OLE2/BIFF5)** — nunca uma tabela HTML. O parser antigo
  procurava `<tr>` e devolvia 0 amostras; agora `parse_series_workbook`
  (python-calamine) lê o arquivo binário tipado, o que elimina também a
  ambiguidade de decimais (`1.737`) que o parser HTML tinha que pular.
- **Backfill honesto**: payload que não é um workbook (ou série com zero
  amostras) vira **erro no relatório e exit 1** — um run verde com zero
  linhas inseridas não é mais possível. Fixtures agora são workbooks reais
  capturados do CEPEA (café completo desde 02/09/1996 = 7.548 linhas).
- **Purga de fonte no warehouse**: comando `agrodata purge --source` (com
  `--dry-run`) e workflow `purge-simulated.yml` para remover as ~1,7 mil
  linhas "Simulated Market Data" herdadas da fase A — dados constantes que
  contaminavam volatilidade e correlação.
- **PTAX via SGS 10813**: o endpoint Olinda do BCB responde 403 a IPs de
  datacenter (bloqueio de origem no WAF), o que fez o primeiro `collect-fx`
  falhar no Actions. O coletor passa a ler a mesma cotação oficial na API
  aberta do BCB (série SGS 10813, fechamento venda diário); `USD/BRL` com
  `source="PTAX/BCB"` inalterado.

## [3.4.0] — 2026-12-28

Fase B: profundidade analítica — backfill de séries completas (café desde 1996), dólar PTAX no warehouse e volatilidade/sazonalidade/correlação na API e no dashboard.

### Adicionado

- **Backfill de séries completas**: parser das páginas "Série de preços" do
  CEPEA (formato ponto-decimal), comando `agrodata backfill` idempotente por
  `(símbolo, data)` com inserção em lotes e relatório JSON, e workflow manual
  `backfill.yml` com resumo no Actions. Café voltou a 1996; Laranja Indústria
  não tem série pública e fica de fora (documentado).
- **Dólar PTAX no warehouse**: coletor do endpoint Olinda do BCB gravando o
  **fechamento** diário de `USD/BRL` (`Source="PTAX/BCB"`) na tabela
  `Commodities` — sem migração; comando `agrodata collect-fx` e workflow
  agendado nos dias úteis (11:00 Brasília). O dólar **nunca aparece como
  commodity**: filtrado por `CommodityCatalog` fora de snapshots e alertas,
  legível em `/history` ([ADR 0011](docs/adr/0011-dolar-e-analytics.md)).
- **Analytics na API**: `GET /api/analytics/volatility` (σ dos retornos
  diários ×√252, janela 5–500 dias ancorada no dado), `/seasonality` (retorno
  mensal por mês-calendário; mês sem amostra = `null`) e `/correlation`
  (Pearson commodity × USD/BRL; abaixo de 30 retornos sobrepostos volta
  `null` com motivo). Toda resposta carrega `samples` — o n que sustenta o
  número.
- **Painel "Análises" no dashboard**: seletor de commodity, volatilidade com
  nota "anualizada ×√252", barras mensais com n visível por mês e correlação
  com estado "amostra insuficiente".
- [ADR 0011](docs/adr/0011-dolar-e-analytics.md): a decisão completa.

### Corrigido

- Unidade do algodão no catálogo (API e dashboard): o indicador CEPEA é
  publicado em **centavos BRL / libra-peso** — antes exibiria 100×.
- Regra numérica da série do etanol: datas semanais **únicas** (não faixas) e
  valores como `0.239` lidos como decimais (agrupamento de milhar nunca
  começa com `0.`).

## [3.3.0] — 2026-12-27

Dados reais: o AgroData deixa de ser demo — CEPEA/ESALQ em produção, 9 commodities, alertas por commodity e histórico de disparos.

### Adicionado

- **Fonte de produção real**: ingestão horária coletando do CEPEA/ESALQ
  (`DATA_SOURCE=cepea`); simulado vira override explícito de dev/teste.
  Cada coletor grava seu rótulo próprio (`ESALQ/CEPEA` etc.) — cotação real
  nunca é armazenada como simulada.
- **9 commodities**: soja, milho, café, açúcar, boi gordo, algodão, trigo,
  laranja (citros) e etanol — slugs verificados contra as páginas reais e
  fixture de parser por commodity; etanol semanal aceito pelo parser (faixa
  de datas, usa a data final).
- **`GET /api/commodities/meta`**: catálogo de metadados (nome, unidade e
  casas decimais por commodity) com cache de 1 dia; o dashboard usa os
  valores com fallback offline espelhado.
- **Limiares de alerta por commodity**: `Alerts:SymbolThresholds` no
  `appsettings.json` (ex.: `"BOI": 0.5`), com o limiar global como padrão.
- **`GET /api/alerts/history?days=N`**: histórico de disparos recalculado
  sobre o histórico de cotações (1–90 dias, mais recente primeiro) —
  "o que disparou esta semana?" sem tabela nova.
- **Painel do dashboard**: seção "Disparos recentes" e unidades/decimais
  corretos por commodity (caixa de 40,8 kg da laranja, 4 decimais do etanol).
- **Ingestão**: deduplicação diária (janela de 24 h) e erros de coleta
  publicados como annotations do check do Actions.
- [ADR 0010](docs/adr/0010-cepea-fonte-de-producao.md): a decisão completa.

### Notas

- Cadência efetiva: **diária em dias úteis** (o indicador do CEPEA muda uma
  vez por dia; a ingestão horária continua e as execuções extras viram no-op).
- Dados CEPEA sob [CC BY-NC 4.0](https://cepea.esalq.usp.br/br/licenca-de-uso-de-dados.aspx)
  (uso não comercial com atribuição).

## [3.2.4] — 2026-11-23

Metodologia [Superpowers](https://github.com/obra/superpowers) versionada no projeto.

### Adicionado

- **`skills/`**: espelho das 15 skills do Superpowers v7.1.0 (MIT, com
  `LICENSE` e README de origem/atualização) — brainstorm, planos, TDD,
  debugging, revisão e verificação antes de concluir.
- **`AGENTS.md` — "Metodologia de trabalho"**: mapa tarefa → skill, anúncio
  obrigatório de uso e precedência (instruções do projeto vêm antes das skills).
- **[`docs/superpowers.md`](./docs/superpowers.md)**: mecanismo, atualização do
  upstream e instalação opcional por harness.
- **[ADR 0009](docs/adr/0009-superpowers-vendorizado.md)**: por que vendorizar em
  `skills/` em vez de plugin por máquina ou submodule.
- **`.github/codeql/codeql-config.yml`**: `paths-ignore` para `skills/` — o
  CodeQL audita só código próprio (`src/`, `scripts/`); o espelho do upstream
  (MIT) é auditado por ele.

## [3.2.3] — 2026-11-23

Proteção de identidade que vale para **todos** os projetos, não só este.

### Adicionado

- **`install --global`**: grava `~/.githooks/commit-msg`, copia a guarda para
  `~/.local/share/guard-identity/` e define `core.hooksPath` global. A partir daí todo
  `git commit` de qualquer repositório da máquina passa pela guarda, inclusive projetos
  clonados depois — sem precisar de arquivo algum dentro deles.
- **`doctor`**: diz se a proteção está ativa no repositório e o que falta; detecta o caso
  em que um `core.hooksPath` local sem guarda anula o global.
- **`scan <pastas>`**: audita todos os repositórios de uma árvore de uma vez.
- **`self-test`**: prova, em repositório descartável, que um trailer de ferramenta é
  reprovado e que prosa citando trailer é aprovada. Roda no CI.
- **`check-msg`**: a regra do hook passa a viver no script; o `commit-msg` só chama.
  `doctor` compara o hook versionado com `HOOK_SCRIPT` e acusa divergência.
- **`identity-guard.yml` com `workflow_call`**: outro projeto usa a mesma regra com
  `uses: evertonldesouza/AgroData_Engine/.github/workflows/identity-guard.yml@main`,
  baixando a guarda central quando não houver cópia local.

### Corrigido

- `install` apontava `core.hooksPath` para uma pasta `.githooks/` sem `commit-msg`,
  deixando a proteção inerte e o `doctor` mentindo "ok". Agora exige o hook; sem ele, cai
  no hook global e remove o `hooksPath` local que atrapalharia.
- Caminhos globais não expandiam `~` (a guarda subiu com `Path("~/.githooks")`, relativo).

## [3.2.2] — 2026-11-23

Proteção contra assinatura de ferramenta no histórico — no repositório e em qualquer
outro projeto.

### Adicionado

- **`scripts/guard_identity.py`** — três comandos: `install` (remove hooks locais de
  mensagem e aponta `core.hooksPath` para `.githooks/`, aceitando `--repo` para aplicar
  em outros projetos), `check` (audita autor, committer e trailers por intervalo de
  commits) e `strip-trailer` (filtro para reescrita).
- **`.githooks/commit-msg`** versionado: reprova commit com `Co-authored-by` de
  ferramenta, sem nunca alterar a mensagem. Ativado por `core.hooksPath`, o que também
  faz o git ignorar qualquer hook instalado em `.git/hooks/`.
- **Workflow `Guard · identidade`** (`identity-guard.yml`): required check que audita os
  commits do PR (`origin/main..HEAD`) e o histórico inteiro no push da `main`.
- **Listas versionadas**: `.github/identity-denylist.txt` e
  `.github/identity-allowlist.txt` (coautoria legítima entra por decisão revisada).
- **[`docs/identidade-e-autoria.md`](./docs/identidade-e-autoria.md)**: as três camadas,
  configuração global (`core.hooksPath` em `~/.gitconfig`) e como limpar trailer já
  publicado.

### Corrigido

- Trailer `Co-authored-by: arena-agent` removido do histórico da `main` (commit de
  squash do PR #44 herdou o trailer de um hook local). A árvore de arquivos permaneceu
  idêntica; só a mensagem mudou.

## [3.2.1] — 2026-11-23

Correção de gatilho que impediria a proteção de branch de funcionar.

### Corrigido

- **`pull_request` sem filtro de caminho** nos workflows `ci-backend`, `ci-frontend`,
  `ci-data-engine` e `ci-docs`. Com `paths:`, um check obrigatório não roda em PRs que
  não tocam aquela pasta e o GitHub o mantém em `Expected — waiting for status`, o que
  **bloqueia o merge para sempre**. O filtro continua no `push` em `main`, onde economiza
  runner de verdade.
- `merge_group` declarado nos workflows que são required checks, para a merge queue
  poder satisfazer as exigências.

### Alterado

- [`docs/ci-cd.md`](./docs/ci-cd.md) passa a listar os **nove checks obrigatórios** com o
  workflow de origem, o passo a passo da configuração (Rulesets) e o teste que prova que
  a proteção está ativa (um push direto precisa ser recusado).

## [3.2.0] — 2026-11-01

Rodada de **padronização e documentação verificada**. Sem mudança de contrato: a API
responde exatamente o mesmo; o que muda é a garantia de que o "porquê" fica registrado.

### Adicionado

- **Documentação com dono único** — [`docs/README.md`](./docs/README.md) indexa os
  documentos, responde "onde documentar o quê" e define a definição de pronto; novas
  páginas de [padrões de código](./docs/padroes-codigo.md), [testes](./docs/testes.md),
  [segurança](./docs/seguranca.md) e [CI/CD](./docs/ci-cd.md).
- **`CI · Docs`** — workflow que roda `scripts/check_docs.py`: documento obrigatório
  ausente, página fora do índice, ADR sem entrada na tabela, link relativo quebrado e
  cerca de código sem par reprovam o PR. Emite aviso quando `src/` muda sem documento.
- **ADR 0008** — documentação como critério de aceite, com as alternativas descartadas
  (wiki, doc gerada do código, bloqueio total) e os limites do check.
- **Versão do dashboard injetada no build** (`__APP_VERSION__` a partir do
  `package.json`), fim do `v3.0` escrito à mão na UI.

### Alterado

- **README** revisado: seção "Padrões e documentação" com a tabela de documentos, tabela
  de qualidade com o gate de cada suíte, ADRs 0006–0008 na lista, estrutura do repositório
  e roadmap atualizados; badges de `CI · Docs` e `Security`.
- **`docs/arquitetura.md`** alinhado ao código: camada de cache no ciclo de uma
  requisição, coletor CEPEA e retry de escrita no data engine, alertas e exportação CSV no
  frontend, `/metrics` na operação, bundle inicial e limites conhecidos corrigidos.
- **`CONTRIBUTING.md`, `AGENTS.md` e `SECURITY.md`** passam a apontar para o documento
  certo em vez de repetir regra solta.
- Versão **3.2.0** sincronizada em `package.json`, `pyproject.toml` e no fallback do
  pacote Python.

### Segurança

- Nenhum controle novo; o inventário existente (CORS, rate limit, imagem non-root,
  CodeQL, auditoria de dependências) agora está em [`docs/seguranca.md`](./docs/seguranca.md)
  com o caminho do código e o teste que o cobre.

## [3.1.0] — 2026-10-24

Rodada de robustez de produção, produto e observabilidade. Sem mudanças incompatíveis:
todos os endpoints novos são aditivos e o banco permanece igual.

### Adicionado

- **API:** `ETag` forte derivado do conteúdo, `Last-Modified`, `Cache-Control` e
  `304 Not Modified` em `/api/commodities` e `/history`; cache em processo com TTL e
  *single-flight* (`Caching:{Enabled,SnapshotSeconds,HistorySeconds}`); rota
  `GET /api/commodities/{id}`; `GET /api/commodities/export` (CSV com ponto decimal e
  timestamps UTC); `GET /api/alerts` (limiares `Alerts:{ThresholdPercent,SeverePercent,MaxAlerts}`).
- **Observabilidade:** `GET /metrics` no formato Prometheus (contadores por rota/status,
  histograma de latência, requisições em voo) e header `X-Response-Time-Ms` em toda resposta.
- **Data engine:** coletor **CEPEA/ESALQ** (`DATA_SOURCE=cepea`, parser de tabela HTML),
  comando `agrodata verify-source --html <arquivo>` para validar o parser offline; retry com
  backoff na escrita no banco (`DB_CONNECT_ATTEMPTS`, `DB_RETRY_BACKOFF_SECONDS`).
- **Frontend:** painel e badge de alertas de variação; botão de exportação CSV por commodity;
  poller dedicado de alertas com degradação silenciosa.
- **CI/Segurança:** workflow `security.yml` com CodeQL (C#, TypeScript, Python),
  `dotnet list package --vulnerable`, `npm audit --omit=dev` e `pip-audit`, incluindo execução
  semanal agendada.
- **Docs:** ADRs 0006 (cache/`ETag`) e 0007 (métricas Prometheus).

### Alterado

- `GET /api/commodities` e `/history` passam a responder com validadores HTTP; com
  `Caching:Enabled=false` o servidor responde `max-age=0, must-revalidate`.
- `data-pipeline.yml`: o `agrodata check` é informativo (`continue-on-error`) e publica o
  resumo da configuração no *step summary* — o retry do pipeline é quem decide o resultado.
- Dependências de teste alinhadas em 10.0.13 (`Microsoft.AspNetCore.Mvc.Testing`,
  `Microsoft.EntityFrameworkCore.Sqlite`).

### Corrigido

- `PipelineReport.inserted` contava amostras mesmo quando a escrita falhava; agora só conta
  o que foi efetivamente persistido.
- Relatório de falhas de teste no CI do backend passa a publicar as mensagens no resumo do job.

## [3.0.0] — 2026-10-22

Reescrita estrutural dos três módulos, mantendo a compatibilidade do banco.

### Adicionado

- **API:** endpoint `/api/commodities/history` com média móvel; health checks de
  liveness/readiness; Problem Details (RFC 9457) e exception handler global; rate limiting
  por IP; compressão de resposta; CORS configurável; índices `IX_Commodities_Symbol` e
  `IX_Commodities_Symbol_Timestamp` (nova migration).
- **Data engine:** pacote `agrodata` instalável com CLI (`collect`, `analyze`, `init-db`,
  `check`, `version`); configuração validada com pydantic; coletor HTTP com retry/backoff;
  deduplicação opcional; relatório estruturado de execução; 41 testes com 93% de cobertura.
- **Frontend:** gráfico com histórico real da API (não mais derivado do polling); seleção
  de intervalo; tabela de leituras; normalizador compatível com o contrato anterior;
  lazy loading do Recharts; error boundary; testes com Vitest.
- **Infra:** Dockerfile multi-stage com usuário não-root e healthcheck; docker-compose com
  healthcheck do banco; workflows de CI por domínio; deploy do dashboard via Pages;
  Dependabot; `Directory.Build.props` + Central Package Management; ADRs e documentação da API.

### Alterado

- `GET /api/commodities` agora retorna `previousPrice`, `delta`, `deltaPercent`,
  `trend` (`up`/`down`/`flat`) e `history`.
- Política de CORS lê `Cors:AllowedOrigins` (mantendo `FRONTEND_URL` como fallback).
- Consulta de snapshot passou a garantir as N cotações mais recentes **por símbolo**
  (antes, um símbolo movimentado podia excluir outro do resultado).

### Removido

- Scripts avulsos em `src/scripts/` (substituídos pelo pacote `agrodata`).
- DTO `CommodityResponse` (substituído por `CommoditySnapshotResponse`).
- Workflows `data-engine.yml`, `deploy-frontend.yml` e `dotnet-tests.yml`
  (substituídos por workflows por domínio).
