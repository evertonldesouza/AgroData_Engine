# ADR 0009 — Metodologia Superpowers vendorizada em `skills/`

- **Status:** substituído
- **Data:** 2026-11-23

## Contexto

Quem trabalha neste repositório é um agente de código — e agentes sem método
pulam direto para o código: implementam antes de entender o pedido, sem plano,
sem teste falhando primeiro, declarando "pronto" sem verificar. O projeto já
resolveu parte disso com processo próprio (`AGENTS.md`, definição de pronto,
CI), mas faltava um método completo de execução, e o dono do projeto pediu para
usar o [Superpowers](https://github.com/obra/superpowers) aqui.

Restrições da casa:

- **harness-agnostic**: o mesmo material tem que valer para Arena, Claude Code,
  Codex, Cursor, Copilot — sem depender de plugin de um fabricante só;
- **structural, não one-off** (regra da casa desde o ADR 0008): o que importa
  entra versionado e é verificado, não vive na memória de quem clonou;
- **licença**: upstream é MIT (Jesse Vincent) — cópia com atribuição é permitida.

## Decisão

Vendorizar o núcleo do Superpowers **neste repositório**:

1. `skills/` — espelho das 15 skills do upstream (v7.1.0),
   81 arquivos, ~668 KB, com `LICENSE` (MIT) e `skills/README.md` registrando
   origem, versão e o comando de atualização com `rsync --delete`;
2. `AGENTS.md` ganha a seção "Metodologia de trabalho": mapa
   tarefa → skill, anúncio obrigatório ("Using `<skill>` to `<purpose>`") e a
   precedência — instruções do usuário e do projeto vêm **antes** das skills;
3. `docs/superpowers.md` documenta mecanismo, atualização,
   instalação opcional por harness e limites;
4. os manifests de plugin, hooks de runtime e `index.js` do upstream **não**
   são copiados — são específicos de harness.

## Justificativa

- **Versionado e revisável.** Skill muda comportamento de agente: o diff das
  skills aparece no PR como qualquer código, com os checks do lado.
- **Funciona em qualquer harness.** Material de texto puro: todo agente lê
  `AGENTS.md` e abre os `SKILL.md`. Instalação oficial de plugin é opcional e
  por máquina, documentada em `docs/superpowers.md`.
- **Sem dependência de rede em runtime.** Depois do clone, nada é baixado.
- **Atribuição e licença preservadas** (`skills/LICENSE`, MIT).

## Consequências

- O repositório cresce ~668 KB / 81 arquivos de terceiros; diffs de upstream
  aparecem em PRs de atualização — é o preço da revisabilidade.
- Atualizações do upstream **não chegam sozinhas**: alguém roda o comando de
  `skills/README.md` e revisa o diff. Skill esquecida em versão velha é um
  risco aceito e documentado.
- Agente pode "exagerar" na invocação de skills; a contenção é a precedência
  no `AGENTS.md` (processo do projeto e instrução do usuário mandam).
- `skills/` fica fora da varredura do `check_docs.py` (que cobre `*.md` da raiz,
  `docs/` e `.github/`) — o material upstream não é reescrito nem validado por
  nós; links internos deles são responsabilidade deles na atualização.
- `skills/` também fica **fora do CodeQL** (`.github/codeql/codeql-config.yml`):
  o PR que introduziu o diretório acusou 4 alertas no script de exemplo
  `brainstorming/scripts/server.cjs` do upstream — código terceiro, não nosso.
  Nossa análise continua cobrindo `src/` e `scripts/` sem exceção.

## Alternativas descartadas

- **Instalar só como plugin oficial (sem copiar):** por máquina, não versionado
  — cada contribuidor/clonagem repete a instalação e o CI não vê nada. Fica como
  opção opcional em `docs/superpowers.md`, não como mecanismo do projeto.
- **Git submodule:** aponta para o upstream mas é notoriamente hostil a quem não
  é especialista em git (clonagem exige `--recurse-submodules`, update é manual
  do mesmo jeito) — sem ganho sobre o `rsync` documentado.
- **Fork do upstream:** divergiria do projeto deles sem necessidade; nossa
  relação é de consumidor, não de mantenedor.
- **Só linkar no README do upstream:** depende de rede e do upstream não mudar
  de caminho; não sobrevive a revisão de PR nem a clonagem offline.
- **Reescrever/adaptar as skills em português:** a redação das skills é
  material comportamental testado pelos mantidores; traduzir/reescrever perde a
  validação upstream e cria drift — mantemos o texto original como está.


## Substituição (2026-12-30)

As diretrizes técnicas, convenções arquiteturais, TDD e governança de branch única/identidade foram consolidadas em [`CONTRIBUTING.md`](../../CONTRIBUTING.md), mantendo configurações de assistentes estritamente locais e fora do controle de versão.


## Substituição (2026-12-30)

As diretrizes técnicas, convenções arquiteturais, TDD e governança de branch única/identidade foram consolidadas em [`CONTRIBUTING.md`](../../CONTRIBUTING.md), mantendo configurações de assistentes estritamente locais e fora do controle de versão.
