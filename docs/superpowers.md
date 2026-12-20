# Superpowers — metodologia para agentes

Este projeto usa o [Superpowers](https://github.com/obra/superpowers) (Jesse
Vincent / Prime Radiant, licença MIT): um conjunto de **skills** que dá método ao
trabalho de qualquer agente de código — brainstorm antes de construir, plano
aprovado antes de implementar, TDD na implementação, verificação antes de
declarar pronto.

A decisão de vendorizar (em vez de instalar como plugin) está no
[ADR 0009](./adr/0009-superpowers-vendorizado.md).

## O que está no repositório

| Caminho | O que é |
| --- | --- |
| [`skills/`](../skills/) | espelho das 15 skills do upstream (v7.1.0) |
| [`skills/README.md`](../skills/) | origem, versão, licença e comando de atualização |
| [`skills/LICENSE`](../skills/LICENSE) | texto integral da MIT |
| [`AGENTS.md`](../AGENTS.md) — "Metodologia de trabalho" | bootstrap: qual skill usar em qual tarefa, e a precedência |

Só o núcleo portátil foi copiado. Os manifests de plugin por harness
(`.claude-plugin/`, `.codex-plugin/`, …), hooks de runtime e o bootstrap em
`index.js` ficam no upstream — instale-os por harness só se quiser o runtime
completo (ver README deles).

## Como os agentes usam

1. Ler [`AGENTS.md`](../AGENTS.md) — ele mapeia tarefa → skill e fixa a ordem:
   **instruções do usuário e do projeto vêm antes das skills**.
2. Antes de qualquer tarefa não trivial, abrir o `SKILL.md` da skill aplicável e
   anunciar "Using `<skill>` to `<purpose>`".
3. O ponto de entrada do framework é
   [`skills/using-superpowers/SKILL.md`](../skills/using-superpowers/SKILL.md).

O mapa tarefa → skill mora **só** no `AGENTS.md` (uma fonte, sem cópia que
divergiria). Esta página documenta o mecanismo.

## Instalar como plugin (opcional, por harness)

Para o runtime completo — bootstrap injetado a cada sessão, hooks, detecção
automática de harness — use a instalação oficial do Superpowers no seu agente
(Claude Code, Codex CLI, Cursor, Gemini CLI, GitHub Copilot CLI, Pi, OpenCode…):
as instruções estão no
[README do upstream](https://github.com/obra/superpowers#getting-started).

Isso é **por máquina**, não por repositório: quem contribui sem o plugin continua
sendo orientado pelo `AGENTS.md`, que é versionado e vale para todos.

## Atualizar as skills

O upstream evolui (bugfix de redação de skill muda comportamento de agente).
Comando de atualização, documentado em [`skills/README.md`](../skills/):

```bash
git clone --depth 1 https://github.com/obra/superpowers /tmp/superpowers
rsync -a --delete --exclude README.md --exclude LICENSE \
  /tmp/superpowers/skills/ skills/
git diff --stat skills/
```

Revisar o diff antes de commitar é obrigatório: skill mudou = comportamento do
agente muda, e isso entra no PR como qualquer código.

## Limites

- **Não substitui a guarda de identidade.** Skills orientam; a reprovação é de
  [`docs/identidade-e-autoria.md`](./identidade-e-autoria.md) (hook + CI).
- **Não muda o CI.** Nenhum workflow depende das skills — o `check_docs.py` só
  valida links do índice.
- **Skills são material de referência, não execução garantida.** Se o agente
  ignora uma skill, isso é falha de processo a resolver no `AGENTS.md`, não
  escondendo a skill.
