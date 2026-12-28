# Contexto do produto

## Problema

O mercado de commodities agrícolas é acompanhado por ferramentas fragmentadas:
portais com paywall, planilhas de corretora e grupos de mensagem. O produtor vê o preço
do dia, mas não vê a série, a variação ou a tendência com rastreabilidade.

## Proposta

Uma plataforma enxuta que responde três perguntas em uma tela:

1. **Quanto está agora?** — preço mais recente por commodity.
2. **Para onde está indo?** — variação absoluta/percentual e média móvel.
3. **De onde veio esse número?** — histórico e origem (`Source`) de cada cotação.

## Públicos

| Público | O que usa | O que espera |
| --- | --- | --- |
| Produtor rural | cartões de preço, variação | leitura em segundos, no celular |
| Analista de mercado | gráfico histórico, tabela de leituras | série confiável, exportável no futuro |
| Avaliador técnico (recrutador/dev) | `/swagger`, README, código | arquitetura clara, testes, trade-offs documentados |

## Escopo atual (v3.4)

- Ingestão horária do **CEPEA/ESALQ real** com 9 commodities (soja, milho,
  café, açúcar, boi gordo, algodão, trigo, laranja e etanol) — cadência
  efetiva diária em dias úteis ([ADR 0010](./adr/0010-cepea-fonte-de-producao.md)).
- **Histórico longo**: backfill das séries completas do CEPEA (café desde
  1996) por comando idempotente com workflow manual.
- **Dólar PTAX** diário no warehouse (`USD/BRL`, fechamento) — fora das
  superfícies de commodity, legível em `/history`
  ([ADR 0011](./adr/0011-dolar-e-analytics.md)).
- **Analytics** na API: volatilidade (×√252), sazonalidade mensal e correlação
  com o dólar, sempre com o n explícito e resposta `null` + motivo quando o
  número não se sustenta.
- API REST somente leitura com tendência, média móvel, metadados por
  commodity (`/meta`) e histórico de disparos de alerta (`/alerts/history`).
- Alertas de variação com limiar global e por commodity, painel de severidade
  e exportação CSV por símbolo.
- Dashboard com polling, gráfico histórico real, tabela de leituras, painel
  "Análises" e unidades/decimais corretos por commodity.
- CI/CD por domínio, Docker, deploy em Render + GitHub Pages.

## Fora de escopo (por ora)

- Autenticação e escrita via API ([ADR 0004](./adr/0004-public-read-only-api.md)).
- Notificações push (e-mail/Telegram) — os alertas vivem no dashboard.
- Clima/INMET e CONAB — próxima direção analítica
  ([ADR 0011](./adr/0011-dolar-e-analytics.md) deixa o contrato pronto para
  uma segunda série).

## Métricas de sucesso

- Dashboard carrega em < 2 s em 3G rápido (bundle inicial ~74 kB gzip).
- Pipeline horário com taxa de sucesso ≥ 99% e erro isolado por símbolo.
- Zero regressões nos três conjuntos de testes a cada merge.
