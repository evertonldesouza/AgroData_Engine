# Skills (Superpowers)

Diretório espelhado de [`obra/superpowers`](https://github.com/obra/superpowers)
— framework de metodologia para agentes de código (MIT, Jesse Vincent, 2025).

- **Versão vendorizada:** 7.1.0 (tag/`main` em novembro de 2026)
- **Licença:** MIT — texto integral em [`LICENSE`](LICENSE)
- **Como usar:** o ponto de entrada é [`AGENTS.md`](../AGENTS.md) (seção
  "Metodologia de trabalho") e a página [`docs/superpowers.md`](../docs/superpowers.md)

Cada skill é um diretório com um `SKILL.md` (frontmatter `name` + `description`
"Use when…") e material de apoio. Os agentes devem verificar as skills antes de
qualquer tarefa não trivial — o bootstrap está em
[`using-superpowers/SKILL.md`](./using-superpowers/SKILL.md).

## Atualizar para uma versão nova do upstream

```bash
git clone --depth 1 https://github.com/obra/superpowers /tmp/superpowers
rsync -a --delete --exclude README.md --exclude LICENSE \
  /tmp/superpowers/skills/ skills/
git diff --stat skills/          # revisar o que mudou
```

O `--exclude` protege este README e a licença cópia local de serem apagados
pelo `--delete`. Atualize também a versão citada acima e no CHANGELOG.

## Fora da análise estática

O CodeQL do projeto ignora `skills/` (`.github/codeql/codeql-config.yml`):
este é código de terceiros mantido pelo upstream — auditoria dele é com eles.
O PR que trouxe o diretório revelou 4 alertas no script de exemplo
`brainstorming/scripts/server.cjs` (servidor local da *visual companion*,
recurso opcional); nenhum deles é código nosso. Detalhes em
[`docs/seguranca.md`](../docs/seguranca.md).

## O que **não** foi copiado

Só o núcleo portátil (`skills/`). Os manifests de plugin por harness
(`.claude-plugin/`, `.codex-plugin/`, …), hooks de runtime e o bootstrap do
`index.js` vivem no upstream e são instalados por harness — ver
[`docs/superpowers.md`](../docs/superpowers.md).
