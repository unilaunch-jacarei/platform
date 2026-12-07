# Issue tracker: GitHub

Issues, specs e tickets deste repositório vivem nas Issues do GitHub de `unilaunch-jacarei/platform`. Use o CLI `gh` para toda operação; dentro do clone ele acha o repositório sozinho, e fora dele precisa de `--repo unilaunch-jacarei/platform`. Quando a skill em curso publica no tracker, crie, edite, comente e rotule issues sem perguntar.

## Vocabulário

As skills dizem "issue" e "ticket" para coisas diferentes, e este repositório dá um nome a cada uma:

- **Issue**: o pedido de uma feature, como `S4-11 — Exibir a identidade real dos autores`.
- **Spec**: o corpo da issue depois do `/to-spec`, no template completo da skill.
- **Ticket**: uma fatia vertical da spec, publicada pelo `/to-tickets` como sub-issue da issue.

O fluxo que liga os três está em `refinement-flow.md`.

## Corpos de issue e comentário

Passe todo corpo por arquivo, com `--body-file`. Um corpo entre aspas perde as crases: o bash as executa como comando, e o PowerShell as lê como caractere de escape. Escreva o arquivo com a ferramenta de escrita de arquivos do agente, fora do repositório, porque no Windows PowerShell 5.1 o `>` grava em UTF-16.

## Convenções

- **Criar uma issue**: `gh issue create --title "..." --body-file corpo.md`.
- **Ler uma issue**: `gh issue view <n> --json number,title,body,labels,comments`.
- **Listar issues**: `gh issue list --state open --json number,title,labels --jq '.[] | "#\(.number) \(.title)"'`, com os filtros `--label` e `--state` apropriados.
- **Conferir no PowerShell**: leia e confira com `--jq`, com a expressão entre aspas simples e sem aspas duplas dentro. `ConvertFrom-Json` não enumera arrays: `$_` vira a lista inteira e a verificação passa sem verificar nada.
- **Sobrescrever o corpo de uma issue**: leia o corpo atual com `gh issue view <n> --json body --jq .body`, publique-o como comentário que começa com a linha `Corpo original da issue:`, e só então troque o corpo com `gh issue edit <n> --body-file corpo.md`. Confira os dois com **Ler uma issue**.
- **Criar uma sub-issue**: `gh issue create --parent <pai> ...`, ou `gh issue edit <pai> --add-sub-issue <filha>` depois. Liste as sub-issues com `gh api repos/{owner}/{repo}/issues/<pai>/sub_issues --jq '.[] | "#\(.number) \(.state) \(.title)"'`.
- **Bloqueios**: as dependências nativas de issue do GitHub. Adicione uma aresta com `gh issue create --blocked-by <n>,<n> ...` ou `gh issue edit <filha> --add-blocked-by <bloqueador>`. Um ticket está desbloqueado quando todos os bloqueadores estão fechados.
- **Contar bloqueadores abertos**: `gh api repos/{owner}/{repo}/issues/<n> --jq .issue_dependencies_summary.blocked_by` conta só os abertos; 0 quer dizer que o ticket pode começar.
- **Comentar**: `gh issue comment <n> --body-file comentario.md`.
- **Aplicar ou remover labels**: `gh issue edit <n> --add-label "..."` ou `--remove-label "..."`.
- **Fechar por pull request**: o corpo do pull request lista `Closes #<n>` para cada issue que ele resolve, e o merge as fecha.
- **Fechar sem código**, como num `wontfix`: publique o motivo com **Comentar** e depois rode `gh issue close <n>`. Numa issue já fechada, `gh issue close --comment` descarta o comentário e ainda sai com código 0.

O `gh` 2.94 ou mais novo tem `--parent`, `--add-sub-issue`, `--blocked-by` e `--add-blocked-by`. Confira com `gh --version` e atualize um `gh` mais antigo.

## Quando uma skill diz "publish to the issue tracker"

- **`/to-spec`**: sobrescreve o corpo da issue que ela refina com a spec, como **Sobrescrever o corpo de uma issue** descreve, e aplica `ready-for-agent`.
- **`/to-tickets`**: cria cada ticket como sub-issue da issue da spec, com `ready-for-agent` e os bloqueios nativos.
- **Qualquer outra skill**: cria uma issue nova.

## Quando uma skill diz "fetch the relevant ticket"

Leia como em **Ler uma issue**. Para um ticket, leia também a spec no corpo da issue pai.

## PRs como superfície de triagem

**PRs como superfície de triagem: não.** _(Defina como `sim` se este repositório trata PRs externos como pedidos de funcionalidade; a skill `/triage` lê esta flag.)_

O GitHub compartilha um único espaço de numeração entre issues e PRs, então um `#42` solto pode ser qualquer um: resolva com `gh pr view 42` e caia para `gh issue view 42`.

## Operações de wayfinding

Ver `wayfinding.md`.
