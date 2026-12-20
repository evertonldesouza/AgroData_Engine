# Regras do Projeto

Convenções e fluxo de trabalho deste repositório — leia antes de contribuir.

## Stack

- **Backend:** .NET 10, C#, EF Core + Npgsql, xUnit + Moq
- **Frontend:** React 19 (JSX), Vite, Tailwind CSS v4, Vitest
- **Data engine:** Python 3.12, SQLAlchemy, pandas, pydantic
- **Banco:** PostgreSQL (Supabase)
- **Infra:** GitHub Actions, Docker, Render, GitHub Pages

## Convenções

- Classes/métodos em PascalCase (C#); variáveis locais em camelCase.
- Endpoints REST no plural (`/api/commodities`), somente leitura.
- `async`/`await` com sufixo `Async` e `CancellationToken` propagado.
- Regras de preço vivem em `AgroData.Application` (nunca no controller).
- Repositórios usam `AsNoTracking`; nenhuma query fora de `Infrastructure`.
- Python: tipagem completa, `mypy --strict`, sem `print` (usar `logging`).
- Frontend: lógica pura em `src/lib` com teste; componentes sem cálculo pesado.
- CORS restrito via `Cors:AllowedOrigins` ou `FRONTEND_URL`.
- Segredos só em env vars/secrets — nunca no código ou em `appsettings.json`.

## Estrutura mental

```text
src/backend/AgroData.Domain          entidades e contratos
src/backend/AgroData.Application     use cases + TrendCalculator
src/backend/AgroData.Infrastructure  EF Core, repositórios, migrations
src/backend/AgroData.API             controllers, middleware, DI
src/data-engine/agrodata             pacote Python (collect, analyze, check)
src/frontend/src                     api/, hooks/, lib/, components/
```

## Primeiro passo em qualquer clone

```bash
python scripts/guard_identity.py install --global   # uma vez por máquina, todos os projetos
python scripts/guard_identity.py doctor             # a proteção está ativa aqui?
```

Neutraliza hooks locais que assinam ferramentas nos commits e aponta o git para os hooks
versionados em `.githooks/`. Detalhes e verificação em
[`docs/identidade-e-autoria.md`](docs/identidade-e-autoria.md).

## Comandos

```bash
# Backend
dotnet test src/backend/AgroData.Tests
dotnet run --project src/backend/AgroData.API

# Data engine
cd src/data-engine
pytest && ruff check . && mypy agrodata
agrodata collect --dry-run

# Frontend
cd src/frontend
npm run lint && npm run test && npm run build
```

## Metodologia de trabalho (Superpowers)

Este repositório usa as skills do [Superpowers](https://github.com/obra/superpowers),
copiadas em [`skills/`](skills/README.md) (MIT, versão 7.1.0). **Antes de qualquer
tarefa não trivial** — e antes de planejar ou codificar — verifique se uma skill se
aplica, leia o `SKILL.md` correspondente e anuncie "Using `<skill>` to `<purpose>`"
antes de seguir:

| Tarefa | Skill |
| --- | --- |
| pedido vago / "vamos construir X" | `brainstorming` |
| plano de implementação aprovado | `writing-plans` |
| executar o plano | `executing-plans` ou `subagent-driven-development` |
| implementar feature ou correção | `test-driven-development` |
| investigar bug | `systematic-debugging` |
| revisar / responder a revisão | `requesting-code-review`, `receiving-code-review` |
| concluir a branch (testes, merge/PR) | `finishing-a-development-branch` |
| declarar uma mudança pronta | `verification-before-completion` |

O bootstrap completo (como encontrar e quando invocar) está em
[`skills/using-superpowers/SKILL.md`](skills/using-superpowers/SKILL.md).

**Precedência:** as regras deste arquivo e as instruções diretas do usuário vêm
**antes** das skills — a própria declaração do Superpowers estabelece essa ordem.
Detalhes, atualização do upstream e instalação por harness em
[`docs/superpowers.md`](docs/superpowers.md).

## Antes de concluir uma mudança

1. Rodar os testes do módulo alterado.
2. Atualizar o documento da mudança — o mapa "onde documentar o quê" está em
   [`docs/README.md`](docs/README.md). Contrato HTTP vai para `docs/api.md`;
   decisão estrutural vira ADR; controle de segurança entra na tabela de
   `docs/seguranca.md`; gate/processo vai para `docs/ci-cd.md`.
3. Rodar `python scripts/check_docs.py` (o CI reprova link quebrado e página fora do índice).
4. Não introduzir dependência pesada sem justificar no PR.

Documentação é critério de aceite ([ADR 0008](docs/adr/0008-documentacao-como-criterio-de-aceite.md)):
PR sem o documento correspondente volta para ajuste.
