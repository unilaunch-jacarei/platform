# Operações de wayfinding

Usadas por `/wayfinder`. O **mapa** é uma única issue, com issues **filhas** como tickets. As demais operações do `gh` estão em `issue-tracker.md`.

- **Mapa**: uma única issue com o label `wayfinder:map`, contendo o corpo com Notes / Decisions-so-far / Fog. `gh issue create --label wayfinder:map --body-file mapa.md`.
- **Ticket filho**: uma sub-issue do mapa (ver **Criar uma sub-issue** em `issue-tracker.md`), com o label `wayfinder:<tipo>` (`research`, `prototype`, `grilling` ou `task`). Uma vez reivindicado, o ticket é atribuído ao dev que conduz.
- **Bloqueios**: ver **Bloqueios** em `issue-tracker.md`.
- **Consulta de fronteira**: lista as sub-issues abertas do mapa sem assignee e sem bloqueador aberto, na ordem do mapa; a primeira vence. `gh api --paginate repos/{owner}/{repo}/issues/<mapa>/sub_issues --jq '.[] | select(.state == "open" and (.assignees | length) == 0 and .issue_dependencies_summary.blocked_by == 0) | "#\(.number) \(.title)"'`.
- **Reivindicar**: `gh issue edit <n> --add-assignee @me`, a primeira escrita da sessão.
- **Editar o corpo do mapa**: leia com `gh issue view <mapa> --json body --jq .body`, escreva o corpo novo num arquivo e troque com `gh issue edit <mapa> --body-file mapa.md`.
- **Resolver**: publique a resposta com `gh issue comment <n> --body-file resposta.md`, feche com `gh issue close <n>` e acrescente um ponteiro de contexto (resumo e link) ao Decisions-so-far do mapa.
