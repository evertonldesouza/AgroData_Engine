# 0010 — CEPEA/ESALQ como fonte de produção com 9 commodities

- **Status:** aceito
- **Data:** 2026-12-27
- **Desenho aprovado:** [specs/2026-12-27-expansao-agrodata-design.md](../planejamento/specs/2026-12-27-expansao-agrodata-design.md)

## Contexto

O projeto nascia "fake por padrão": `DATA_SOURCE=simulated` era o default do
código e do workflow de ingestão, com apenas soja e milho. O coletor CEPEA
existia (parser offline-testável, URL por símbolo) mas nunca foi ligado em
produção. Alertas, exportação CSV e gráfico comparado já existiam — faltava
dado real e amplitude, não sistema novo.

## Decisão

1. **CEPEA/ESALQ é a fonte de produção.** O workflow de ingestão
   (`.github/workflows/data-pipeline.yml`) roda com `DATA_SOURCE=cepea`; o
   simulado continua disponível como override explícito para desenvolvimento
   e testes. O default do código também passou a ser `cepea` — o projeto não
   nasce mais simulado.
2. **Rótulo honesto por coletor.** `Settings.source_label` virou opcional;
   sem override, cada coletor grava seu rótulo próprio
   (`DEFAULT_SOURCE_LABELS`): `ESALQ/CEPEA`, `AgroData API` ou
   `Simulated Market Data`. Uma cotação real nunca é gravada como simulada.
3. **Nove commodities**, com URLs verificadas contra as páginas reais do
   CEPEA (dry-run no Actions como prova): soja, milho, café (`cafe.aspx`),
   açúcar, boi gordo, algodão (`algodao.aspx`), trigo, laranja/citros
   (`citros.aspx`) e etanol (`etanol.aspx`).
4. **Parser aceita faixas semanais.** O indicador de etanol é semanal e
   publica a data como intervalo (`21 - 23/12/2026`); o parser ancora na
   data completa dentro da célula e usa a data **final** do intervalo.
5. **Metadados na API.** Nome de exibição, unidade e casas decimais vivem no
   catálogo estático (`CommodityCatalog`) e são servidos em
   `GET /api/commodities/meta`; o dashboard mantém fallback offline
   espelhado (`lib/symbols.js`). Unidades verificadas nas páginas reais
   (laranja é **caixa de 40,8 kg**; etanol cotado com **4 decimais**).
6. **Histórico de alertas recalculado, não persistido.** O desenho mencionava
   uma tabela de eventos; a implementação recalcula os disparos sobre o
   histórico de cotações (`GET /api/alerts/history?days=N`), pelo mesmo
   princípio já registrado no `AlertService`: o evento "disparou" é 100%
   derivável dos pares de cotações consecutivas, recomputar custa
   microssegundos e os limiares vigentes passam a valer retroativamente.
   Persistir exigiria migração EF não exercida pelos testes (que usam
   `EnsureCreated`) e duplicaria thresholds entre Python e C#.
7. **Dedupe diário.** O indicador do CEPEA muda em dias úteis; a janela de
   deduplicação da ingestão horária sobe de 30 min para **24 h**, tornando
   as execuções fora do horário de publicação no-op.

## Alternativas descartadas

- **Manter dados simulados** — mata o propósito de portfólio: qualquer
  avaliador reconhece um demo em segundos.
- **API comercial (CBOT, B3, provedores pagos)** — custa dinheiro, exige
  chave e contrato restritivo; o CEPEA é público e referência nacional.
- **Persistir eventos de alerta em tabela** — write path novo, migração
  manual de schema (sem cobertura de teste) e cópia da regra de limiar em
  dois runtimes, para dados deriváveis em microssegundos.
- **Coleção de anos de histórico (backfill)** — pertence à fase B
  (analítica), definida como direção futura no desenho.

## Consequências

- **Cadência efetiva diária em dias úteis** — o pipeline continua horário,
  mas o indicador muda uma vez por dia; fins de semana e feriados não geram
  linhas novas. Documentado no README e no `docs/api.md`.
- **O site pode mudar ou bloquear** — a falha continua isolada por símbolo;
  cada commodity tem fixture de parser; `agrodata verify-source --html`
  diagnostica mudança de layout sem rede nem banco.
- **Licença dos dados: CEPEA (CC BY-NC 4.0)** — uso não comercial com
  atribuição; o projeto de portfólio se encaixa, e a atribuição fica visível
  no README e nos metadados (`Source: ESALQ/CEPEA`).
- **Expansão de cobertura é aditiva** — novas commodities são uma linha em
  `CEPEA_URLS`, uma entrada no catálogo (C# e JS) e uma fixture de parser.
