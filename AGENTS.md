## Idioma

Escreva tudo em português do Brasil: código, comentários, docs, commits, issues, pull requests e termos de domínio.

## Comentários

Responda suas dúvidas lendo o código. Escreva um comentário só quando nenhuma linha de código consegue dizer o porquê, e mantenha-o em uma linha. Um porquê mais longo vai para um ADR em `docs/adr/`.

## Fluxo de alteração

Uma alteração começa quando o usuário pede para mudar um arquivo versionado, ou quando ele invoca `/implement` ou `/implement-spec`. Toda alteração termina em um pull request aberto para `development`. Siga estes passos sem perguntar:

1. Crie uma worktree em `.worktrees/<branch>` a partir de `origin/development`, porque sessões paralelas compartilham o checkout principal: `git fetch origin && git worktree add .worktrees/<branch> -b <branch> origin/development`.
2. Faça a alteração dentro da worktree. Rode as checagens de cada área que ela toca, como "Qualidade e Testes" em `docs/DEVELOPMENT.md` lista, até cada uma sair com código 0.
3. Faça push da branch e abra o pull request para `development`. O corpo lista `Closes #N` para cada issue que ele resolve.

Remova a worktree com `git worktree remove .worktrees/<branch>`.

Uma issue em refinamento usa a branch da issue e abre o pull request só na implementação, como "A branch da issue" em `docs/agents/refinement-flow.md` descreve.

## Fluxo de refinamento

Uma feature passa por `/grill-with-docs` → `/to-spec` → `/to-tickets` → `/implement-spec`, e o usuário invoca cada etapa. Ao terminar uma etapa, responda com o link do que ela publicou e o nome da próxima skill, e pare. Leia `docs/agents/refinement-flow.md` antes de rodar qualquer uma delas.

## Commits

Escreva todo assunto de commit como Conventional Commit, com escopo quando houver: `feat(comunidade): integra o formulário de publicação`.

## Agent skills

### Skills

Para localizar o arquivo de uma skill, use `glob **/SKILL.md`. Não faça varredura recursiva em `~/.agents` nem em `node_modules`.

### Issue tracker

Issues, specs e tickets vivem nas Issues do GitHub de `unilaunch-jacarei/platform`, via `gh`. Ver `docs/agents/issue-tracker.md`.

### Triage labels

Os cinco labels padrão, com os mesmos nomes. Ver `docs/agents/triage-labels.md`.

### Domain docs

Contexto único: `GLOSSARY.md` na raiz e ADRs em `docs/adr/`. Ver `docs/agents/domain.md`.
