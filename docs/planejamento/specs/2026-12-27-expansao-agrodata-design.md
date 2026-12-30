# Desenho — Expansão do AgroData: dados reais e cobertura de commodities

- **Data:** 2026-12-27
- **Status:** aguardando aprovação do mantenedor
- **Direção escolhida:** A agora, B depois (conversa de brainstorming em 2026-12-27)
- **Contexto de produto:** [product-context.md](../../product-context.md)

## Intenção e porquê

O AgroData hoje é um projeto de engenharia bem construído, mas com dois
sinais de "demo": os dados são **simulados** por padrão e a cobertura é de
**apenas duas commodities** (soja e milho). Para o mantenedor, isso não
agrega valor suficiente como peça de portfólio — com IA, qualquer um monta
algo parecido em uma tarde.

O reconhecimento do código mostrou que o problema **não é falta de
sistema**: alertas, exportação CSV, gráfico multi-série, coletor CEPEA
completo e isolamento de erro por símbolo **já existem**. O que falta é
**dado real** e **amplitude**. A expansão, portanto, é majoritariamente
*ativar o que já foi construído* e adicionar commodities — não construir
sistemas novos do zero.

## Objetivos

1. **Fonte de produção real:** o coletor CEPEA/ESALQ passa a ser a fonte
   padrão em produção; o simulado fica restrito a desenvolvimento e testes.
2. **Cobertura ampla:** sair de 2 para **8–9 commodities** publicadas pelo
   CEPEA (soja, milho, café, açúcar, boi gordo, algodão, trigo, laranja,
   etanol).
3. **Metadados por commodity:** nome de exibição, unidade de cotação
   (R$/saca, R$/kg, R$/@…) e casas decimais, fluindo do data engine até o
   dashboard — sem hardcode espalhado.
4. **Dashboard honesto em escala:** todos os cartões, o gráfico comparado e
   os alertas funcionam com N commodities, com a unidade correta de cada uma.
5. **Documentação como critério de aceite:** `product-context.md`, README,
   CHANGELOG e um novo ADR registrando a troca de fonte (padrão do projeto,
   ver [ADR 0008](../../adr/0008-documentacao-como-criterio-de-aceite.md)).

## Não-objetivos

- **Autenticação e multiusuário** — a API pública continua somente leitura
  ([ADR 0004](../../adr/0004-public-read-only-api.md)).
- **Camada analítica profunda** (volatilidade, sazonalidade, correlação com
  dólar/clima, estimativas CONAB) — é a direção B, **adiada** para depois
  desta expansão.
- **Notificações push** (Telegram, e-mail) — os alertas já existem dentro do
  dashboard; empurrar para fora é evolução futura.
- **Backfill de histórico longo** — as páginas do CEPEA mostram o histórico
  recente; anos de série histórica pertencem à direção B.
- **Escrita via API** ou qualquer mudança no contrato somente-leitura.

## Anti-objetivos (o que seria fracasso)

- Apresentar dado simulado como se fosse real — a coluna `Source` e o
  rótulo no dashboard devem ser sempre honestos.
- Uma commodity com falha derrubar a coleta das demais (o isolamento por
  símbolo já existe e deve ser preservado).
- Coletar do CEPEA de forma agressiva a ponto de tomar bloqueio — ritmo
  respeitoso, retry com backoff (já implementado), falha graciosa.
- Quebrar o contrato da API pública ou qualquer um dos 10 checks obrigatórios.

## Restrições

- **CEPEA é HTML público, sem API:** a página pode mudar de layout ou
  bloquear robôs. O parser já é verificável offline com fixtures; cada
  commodity nova precisa da sua fixture.
- **Cadência diária vs. pipeline horário:** o CEPEA publica em dias úteis.
  A janela de deduplicação já trata isso — a maioria das execuções horárias
  será no-op, e fins de semana/feriados também. Isso é comportamento
  esperado, não bug.
- **Unidades heterogêneas:** cada commodity é cotada em uma unidade
  diferente (e algumas, possivelmente, em moeda diferente). Sem metadados,
  o dashboard mentiria por omissão.
- **Infra atual:** Render (API + banco), GitHub Pages (dashboard estático),
  CI por domínio. Nada disso muda nesta expansão.
- **Documentação validada por script:** este documento e os demais novos
  entram no índice de [docs/README.md](../../README.md) e passam no
  `check_docs.py`.

## Abordagens consideradas

### A — Plataforma de inteligência de mercado com dados reais ✅ escolhida

Ativar o CEPEA real, expandir para 8–9 commodities e polir a camada de
decisão (alertas por commodity, metadados, comparação). É o caminho que
mais tira o projeto do "simulado" e gera valor visível — e, pelo
reconhecimento, é também o mais barato, porque a maior parte da
infraestrutura já existe.

### B — Profundidade analítica ⏳ adiada

Histórico longo (backfill), volatilidade, sazonalidade, correlação com
dólar e chuva (INMET), estimativas de safra (CONAB). Forte para quem avalia
dados, mas é mais "motor" que "vitrine" — e depende de dado real primeiro.
Entra **depois** que A estiver de pé, como desenho próprio.

### C — Produto completo com autenticação ❌ rejeitada

Login, usuários, listas favoritas, API com chaves para terceiros. Escopo
enorme, contradiz o [ADR 0004](../../adr/0004-public-read-only-api.md) e
carrega o risco real de virar o projeto que nunca termina. Rejeitada para
agora; pode ser revisitada quando A e B existirem.

## O que já existe (achado do reconhecimento)

| Capacidade | Estado hoje | Onde |
| --- | --- | --- |
| Coletor CEPEA/ESALQ | Completo, com parser offline-testável e URL por símbolo | `src/data-engine/agrodata/collectors/cepea.py` |
| Seleção de fonte | `DATA_SOURCE=simulated\|http\|cepea`, padrão `simulated` | `src/data-engine/agrodata/config.py` |
| Alertas de movimento | Backend (`api/alerts`, limiar % configurável, severidade) + painel no dashboard | `AlertsController.cs`, `AlertPanel.jsx` |
| Exportação CSV | `api/commodities/export` + botão no dashboard | `CommoditiesController.cs`, `ExportCsvLink.jsx` |
| Gráfico comparado | Multi-série (uma linha por commodity) | `MarketChart.jsx` |
| Metadados visuais | `KNOWN` com label/unidade/cor para SOJA e MILHO; fallback determinístico para novas | `src/frontend/src/lib/symbols.js` |
| Schema | `Commodities(Symbol, Price, Timestamp, Source)` — genérico, sem migração para novas commodities | `models.py` + EF Core |
| Isolamento de erro | Falha de um símbolo não afeta os demais | `pipeline.py` |

## O desenho (direção A, em fases)

### Fase A1 — Fonte real + commodities + metadados

1. **Data engine**
   - Adicionar as URLs do CEPEA para café, açúcar, boi gordo, algodão,
     trigo, laranja e etanol em `CEPEA_URLS` (`config.py`). As páginas
     seguem o padrão `indicador/{commodity}.aspx`; o template de URL já
     existe como rede de segurança. **Cada URL deve ser verificada contra
     a página real do CEPEA na implementação** — o sandbox de
     desenvolvimento não alcança o site.
   - Expandir `DEFAULT_SYMBOLS` para as 9 commodities.
   - Criar o registro de metadados no engine (símbolo → nome, unidade,
     decimais) como fonte única da verdade.
   - Fixtures offline do parser para cada commodity nova (o padrão já
     existe nos testes do coletor).
   - `DATA_SOURCE=cepea` passa a ser o padrão de **produção** (variável no
     workflow `data-pipeline.yml`); o padrão do código pode continuar
     `simulated` para desenvolvimento local — decisão do construtor,
     documentada.
2. **API**
   - Expor os metadados (nome, unidade, decimais) junto aos snapshots —
     ou, se o construtor preferir, manter no frontend. Recomendação: na
     API, para o dashboard não duplicar conhecimento. Sem mudança de
     contrato incompatível (campos novos são aditivos).
3. **Frontend**
   - Expandir `KNOWN` em `symbols.js` com label, unidade e cor das 9
     commodities (a paleta atual tem 4 cores — estender de forma
     determinística, sem colisão visual gritante).
   - A grade de cartões, o gráfico comparado e a tabela já iteram sobre
     os símbolos retornados pela API — nenhuma mudança estrutural.
4. **Operação**
   - Variáveis no Render: `DATA_SOURCE=cepea`, `SYMBOLS` com as 9
     commodities. O `Source` gravado passa a ser o rótulo real
     (ex.: "CEPEA/ESALQ").
   - Documentar no README e em `docs/api.md` que a cadência efetiva é
     diária em dias úteis.

### Fase A2 — Polimento de decisão

1. **Limiares de alerta por commodity** (configuração, não API — o
   ADR 0004 continua valendo): hoje o limiar é global
   (`Alerts:ThresholdPercent`). Permitir exceções por símbolo no
   `appsettings.json`, com o global como padrão.
2. **Histórico de alertas disparados** (tabela de eventos): hoje o alerta
   é calculado na hora, a partir da última vs. penúltima cotação. Persistir
   os disparos permite "o que disparou esta semana?" — valor claro para
   quem acompanha o mercado. É a única mudança de schema desta expansão.
3. **Revisão do painel de alertas** no dashboard para o novo volume
   (9 commodities × limiares individuais).

## O que fica para o construtor (decisões em aberto)

- **Padrão do `DATA_SOURCE` no código:** `cepea` direto ou `simulated`
  com override em produção. (Recomendação: `cepea` como padrão, simulado
  por override explícito em dev/teste — o projeto deixa de "nascer fake".)
- **Metadados via API ou só frontend:** recomendação acima é via API.
- **Janela de deduplicação:** o workflow usa `--dedupe-window 1800`
  (30 min). Com cotação diária, a mesma cotação do dia seria re-gravada a
  cada execução horária (a anterior ficou fora da janela). Ajustar para
  janela ≥ 24 h ou deduplicar pela data da cotação.
- **Rótulo de fonte:** garantir que o `source_label` reflita a fonte real
  quando `DATA_SOURCE=cepea` (hoje o padrão é "Simulated Market Data").
- **Quem grava os eventos de alerta (A2):** o engine, ao persistir a
  cotação (recomendado — endpoint de leitura não deve escrever), avaliando
  os mesmos limiares que a API usa hoje.
- **Forma dos limiares por commodity** no `appsettings.json`.
- **Ordem de entrada das commodities:** todas de uma vez ou em levas
  (ex.: primeiro café + açúcar + boi, depois o resto)? Levas reduzem o
  risco de uma página com layout diferente travar a fase inteira.
- **Verificação das URLs e unidades reais** de cada commodity no CEPEA
  (incluindo moeda de cotação de cada uma).

## Riscos e mitigações

| Risco | Mitigação |
| --- | --- |
| CEPEA bloqueia ou muda o layout de uma página | Falha isolada por símbolo; parser com fixture por commodity; simulado continua disponível para dev |
| Cadência diária confunde ("por que não atualiza?") | Dashboard já mostra horário relativo da leitura; documentar a cadência no README e no `product-context.md` |
| Unidades diferentes exibidas errado | Metadados como fonte única; teste de contrato cobrindo unidade por símbolo |
| Escopo crescer para B/C no meio do caminho | Este desenho trava o escopo em A; B e C têm desenhos próprios quando chegarem |

## Critérios de aceite

- [ ] Produção coletando do CEPEA real (dashboard exibe "CEPEA/ESALQ" como fonte)
- [ ] 9 commodities visíveis com nome e unidade corretos
- [ ] Nenhuma regressão nos três conjuntos de testes; cobertura mantida
- [ ] Os 10 checks obrigatórios verdes, incluindo `Guard · identidade`
- [ ] `check_docs.py` verde (este documento indexado)
- [ ] `product-context.md`, README, CHANGELOG e ADR 0010 atualizados
- [ ] Pós-merge: `Guard · identidade` verde na `main`
