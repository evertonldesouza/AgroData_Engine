# 0011 — Dólar PTAX fora das superfícies de commodity e analytics honestos

- **Status:** aceito
- **Data:** 2026-12-28
- **Desenho aprovado:** [specs/2026-12-28-fase-b-analitica-design.md](../planejamento/specs/2026-12-28-fase-b-analitica-design.md)

## Contexto

A fase B adiciona três coisas: histórico longo (backfill das séries
"de preços" do CEPEA, café desde 1996), dólar PTAX diário no warehouse e
profundidade analítica (volatilidade, sazonalidade, correlação com o dólar).
Três tensões aparecem de imediato:

1. **O dólar não é commodity**, mas o lugar natural dele é a tabela
   `Commodities` que já existe — criar tabela nova (e migração EF) só para
   USD/BRL custaria mais do que resolve.
2. **Analytics on-the-fly ou persistidos?** O warehouse cresce para ~8 mil
   linhas por símbolo; recomputar volatilidade custa microssegundos.
3. **Honestidade estatística.** Uma correlação calculada com 5 retornos
   sobrepostos é ruído com aparência de número; um mês sem observações não
   pode virar zero fabricado; um valor de série como `1.737` pode ser milhar
   ou decimal — adivinhar é a pior opção.

## Decisão

1. **PTAX na mesma tabela, filtrado fora das superfícies de commodity.**
   USD/BRL grava com `Symbol="USD/BRL"` e `Source="PTAX/BCB"` na tabela
   `Commodities` — sem migração, sem tabela nova. O filtro vive no
   **serviço** (`CommodityCatalog.IsTracked` em `GetLatestPricesAsync`), não
   no repository: snapshots e alertas nunca apresentam uma moeda como
   commodity, mas `/history` e `/api/analytics/*` continuam servindo o
   símbolo. O coletor grava apenas o **fechamento** do dia (última cotação do
   boletim do BCB); o workflow `collect-fx` roda nos dias úteis às 14:00 UTC
   (11:00 de Brasília), com rerun no mesmo dia virando no-op (uma linha por
   dia).
2. **Analytics como funções puras, servidas on-the-fly.** `AnalyticsCalculator`
   (C#, sem relógio nem I/O) recebe a série e responde; o serviço busca a
   série **sem cap** pelo novo `GetSeriesAsync` (o `/history` continua
   limitado a 500 pontos, que é janela de gráfico). Nada é persistido — os
   endpoints respondem com o mesmo cache HTTP do histórico (`ETag` +
   `max-age=60`). A janela dos endpoints é ancorada na **cotação mais nova do
   dado**, não no relógio: séries backfilladas podem terminar semanas antes de
   "hoje", e ancorar no dado mantém a métrica significativa e os testes
   determinísticos.
3. **Honestidade estatística como contrato.** Toda resposta de analytics
   carrega `samples` (o n que sustenta o número). A correlação (Pearson,
   retornos diários sobrepostos commodity × USD/BRL) volta `null` com `reason`
   quando o overlap é menor que 30 retornos ou quando uma das séries é
   constante; a sazonalidade (retorno mensal agregado por mês-calendário) usa
   `null` nos meses sem observações; volatilidade exige ao menos dois retornos
   diários. O painel "Análises" mostra o **n** junto de cada número.
4. **Número ambíguo da série é pulado, não adivinhado.** Nas páginas de série
   do CEPEA, um ponto seguido de exatamente três dígitos (`1.737`) pode ser
   milhar ou decimal: a linha é pulada e logada. Exceção documentada:
   `0.239` é sempre decimal (agrupamento de milhar não começa com `0.`) — o
   etanol real depende disso.
5. **Painel no dashboard, não no engine.** Os três endpoints novos servem os
   números; o cálculo não vira passo do pipeline Python nem componente do
   frontend.

## Consequências

- Sem migração: USD/BRL reaproveita `Commodities`; uma tabela `FxRates`
  dedicada viraria peso morto para um símbolo.
- O filtro no serviço significa que `GetRecentAsync` ainda carrega as linhas
  de USD/BRL (até 24) — custo irrisório, e o repository continua genérico.
- Analytics recomputam a cada request (com cache HTTP de 60 s): com séries
  uncapped de ~8 mil pontos, o custo segue sendo microssegundos; se um dia
  pesar, o lugar do cache em processo é o decorator — não o banco.
- Correlação publicada é sempre uma declaração defensável: quando o n não
  sustenta, a API responde o motivo em vez de um coeficiente.
- Clima/INMET e CONAB ficam para a fase seguinte; a forma dos endpoints já
  aceita um segundo par de séries sem mudança de contrato.

## Atualização (2026-12-28, pós-implantação)

O primeiro run do `collect-fx` no Actions falhou: o Olinda responde **403
ao IP do runner** — também com User-Agent de navegador, ou seja, bloqueio
de origem (WAF), não de assinatura. A decisão de endpoint muda sem mudar a
decisão de fonte: a mesma PTAX oficial existe na API aberta de dados do
BCB (`api.bcb.gov.br`, série SGS **10813** — "Dólar/ptax dólar americano
venda", um valor de fechamento por dia), que aceita chamadas de
datacenter. O coletor passa a ler a SGS; `symbol`, `source="PTAX/BCB"` e o
contrato de armazenamento ficam inalterados.
