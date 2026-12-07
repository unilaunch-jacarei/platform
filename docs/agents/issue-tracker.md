# Issue tracker: GitHub

Issues e especificações deste repositório vivem como Issues do GitHub. Use o CLI `gh` para todas as operações.

## Convenções

- **Criar uma issue**: `gh issue create --title "..." --body "..."`. Use heredoc para corpos multilinha.
- **Ler uma issue**: `gh issue view <number> --json number,title,body,labels,comments`.
- **Listar issues**: `gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'` com os filtros `--label` e `--state` apropriados.
- **Conferir no PowerShell**: leia e confira com `--jq`, com a expressão entre aspas simples e sem aspas duplas dentro. `ConvertFrom-Json` não enumera arrays: `$_` vira a lista inteira e a verificação passa sem verificar nada.
- **Tornar uma issue sub-issue de uma pai**: `gh issue create --parent <parent> ...`, ou `gh issue edit <parent> --add-sub-issue <child>` depois (`gh` 2.94+). Em `gh` mais antigo: `gh api --method POST repos/<owner>/<repo>/issues/<parent>/sub_issues -F sub_issue_id=<child-db-id>` (database id, como em **Bloqueios** abaixo). Sem sub-issues, coloque `Part of #<parent>` no topo do corpo da filha.
- **Bloqueios**: as **dependências nativas de issue** do GitHub, a representação canônica e visível na UI. Adicione uma aresta com `gh issue create --blocked-by <n>,<n> ...` ou `gh issue edit <child> --add-blocked-by <blocker>` (`gh` 2.94+). Em `gh` mais antigo: `gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`, onde `<blocker-db-id>` é o **database id** numérico do bloqueador (`gh api repos/<owner>/<repo>/issues/<n> --jq .id`, _não_ o `#number` nem o `node_id`). Onde dependências não estiverem disponíveis, use uma linha `Blocked by: #<n>, #<n>` no topo do corpo da filha. Um ticket está desbloqueado quando todos os bloqueadores estão fechados.
- **Contar bloqueadores abertos**: `gh api repos/<owner>/<repo>/issues/<n> --jq .issue_dependencies_summary.blocked_by` (apenas bloqueadores abertos; 0 significa iniciável). `gh issue view <n> --json blockedBy` também lista bloqueadores fechados, então filtre: `--jq '[.blockedBy.nodes[] | select(.state == "OPEN")] | length'`.
- **Comentar em uma issue**: `gh issue comment <number> --body "..."`
- **Sobrescrever o corpo de uma issue**: publique o corpo atual como comentário antes de substituí-lo. O corpo original de um pedido nunca se perde numa edição.
- **Aplicar / remover labels**: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Fechar**: publique a explicação com `gh issue comment <number> --body "..."` e depois `gh issue close <number>`. Em uma issue já fechada, `gh issue close --comment` descarta o comentário e ainda sai com código 0.

Infira o repositório a partir de `git remote -v`; o `gh` faz isso automaticamente quando executado dentro de um clone.

Abra issues apenas no repositório do próprio usuário. Nunca abra no `mattpocock/skills` (o repositório de origem destas skills), a menos que o usuário seja dono dele. Em um fork, o `gh` pode usar o parent upstream por padrão, então antes do primeiro `gh issue create` de uma sessão, verifique o alvo com `gh repo view --json nameWithOwner` e confirme com o usuário se não for o repositório dele.

## PRs como superfície de triagem

**PRs como superfície de triagem: não.** _(Defina como `sim` se este repositório trata PRs externos como pedidos de funcionalidade; a skill `/triage` lê esta flag.)_

Quando definido como `sim`, PRs passam pelas mesmas labels e estados que issues, usando os equivalentes `gh pr`:

- **Ler um PR**: `gh pr view <number>`, depois `gh pr view <number> --comments` (fora de um TTY, `--comments` imprime só os comentários, não o corpo), e `gh pr diff <number>` para o diff.
- **Listar PRs externos para triagem**: `gh api --paginate 'repos/{owner}/{repo}/pulls?state=open' --jq '.[] | select(.author_association | IN("OWNER","MEMBER","COLLABORATOR") | not) | {number, title, author: .user.login, author_association, labels: [.labels[].name]}'`.
- **Comentar / rotular / fechar**: `gh pr comment`, `gh pr edit --add-label`/`--remove-label`, `gh pr close`.

O GitHub compartilha um único espaço de numeração entre issues e PRs, então um `#42` solto pode ser qualquer um: resolva com `gh pr view 42` e caia para `gh issue view 42`.

## Quando uma skill diz "publish to the issue tracker"

Distinga spec de ticket:

- **Spec**: o corpo da issue que a originou, depois de preservar o corpo original como comentário (ver **Sobrescrever o corpo de uma issue**). Quando o corpo original precisa continuar legível, crie uma issue de spec própria.
- **Ticket**: uma issue nova, sub-issue do pai quando houver.

## Quando uma skill diz "fetch the relevant ticket"

Leia como em **Ler uma issue** acima.

## Operações de wayfinding

Usadas por `/wayfinder`. O **mapa** é uma única issue com issues **filhas** como tickets.

- **Mapa**: uma única issue com o label `wayfinder:map`, contendo o corpo com Notes / Decisions-so-far / Fog. `gh issue create --label wayfinder:map`.
- **Ticket filho**: uma issue ligada ao mapa como sub-issue do GitHub (ver **Tornar uma issue sub-issue de uma pai**). Onde sub-issues não estiverem habilitadas, adicione a filha a uma task list no corpo do mapa e coloque `Part of #<map>` no topo do corpo da filha. Labels: `wayfinder:<type>` (`research`/`prototype`/`grilling`/`task`). Uma vez reivindicado, o ticket é atribuído ao dev que conduz.
- **Bloqueios**: ver **Bloqueios** em Convenções.
- **Consulta de fronteira**: liste as sub-issues abertas do mapa sem assignee e sem bloqueador aberto, na ordem do mapa; a primeira vence. `gh api --paginate repos/{owner}/{repo}/issues/<map>/sub_issues --jq '.[] | select(.state == "open" and (.assignees | length) == 0 and .issue_dependencies_summary.blocked_by == 0) | "#\(.number) \(.title)"'`. Sem sub-issues, leia as filhas da task list do mapa e descarte as que tiverem assignee ou uma issue aberta na linha `Blocked by`.
- **Reivindicar**: `gh issue edit <n> --add-assignee @me`, a primeira escrita da sessão.
- **Resolver**: `gh issue comment <n> --body "<resposta>"`, depois `gh issue close <n>`, e então acrescente um ponteiro de contexto (gist + link) ao Decisions-so-far do mapa.
