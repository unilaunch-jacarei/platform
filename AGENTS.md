## Idioma

Escreva tudo em português do Brasil: código, comentários, docs, commits, issues, pull requests e termos de domínio.

## Comentários

Responda suas dúvidas lendo o código. Escreva um comentário só quando nenhuma linha de código consegue dizer o porquê, e mantenha-o em uma linha. Um porquê mais longo vai para um ADR em `docs/adr/`.

## Fluxo de alteração

Toda alteração em um arquivo versionado termina em um pull request aberto para `development`. Siga estes passos sem perguntar:

1. Crie uma worktree em `.worktrees/<branch>` a partir de `origin/development`, porque sessões paralelas compartilham o checkout principal: `git fetch origin && git worktree add .worktrees/<branch> -b <branch> origin/development`.
2. Faça a alteração dentro da worktree.
3. Faça push da branch e abra o pull request para `development`. O corpo lista `Closes #N` para cada issue que ele resolve.

Remova a worktree com `git worktree remove .worktrees/<branch>`.

## Commits

Escreva todo assunto de commit como Conventional Commit, com escopo quando houver: `feat(comunidade): integra o formulário de publicação`.

## Agent skills

### Issue tracker

Issues e especificações vivem nas Issues do GitHub deste repositório (via `gh`). Ver `docs/agents/issue-tracker.md`.

### Triage labels

Cinco labels canônicos: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. Ver `docs/agents/triage-labels.md`.

### Domain docs

Contexto único: `GLOSSARY.md` na raiz + ADRs em `docs/adr/`. Ver `docs/agents/domain.md`.

### Fluxo de refinamento

`grill` → `to-spec` → `to-tickets` → `implement-spec`, nessa ordem. Ver `docs/agents/refinement-flow.md`.

## Ferramentas

Para localizar skills, use `glob **/SKILL.md`. Não faça varredura recursiva em `~/.agents` nem em `node_modules`.
