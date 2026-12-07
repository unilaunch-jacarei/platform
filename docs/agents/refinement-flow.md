# Fluxo de refinamento

Uma issue de feature vira código em quatro etapas. Cada etapa é uma skill que o usuário invoca, e cada uma consome o que a anterior publicou:

| Etapa | Consome | Publica | Termina quando |
| --- | --- | --- | --- |
| `/grill-with-docs` | A issue e o código | Decisões na conversa; termos em `GLOSSARY.md` e ADRs em `docs/adr/`, na branch da issue | O usuário confirma o entendimento compartilhado, e os arquivos de domínio estão commitados com push |
| `/to-spec` | As decisões do grill | A spec no corpo da issue, com o label `ready-for-agent` | `gh issue view <n>` mostra a spec no corpo e o corpo original num comentário |
| `/to-tickets` | A spec publicada | Um ticket por fatia, sub-issue da issue, com bloqueios nativos | Cada ticket aprovado aparece entre as sub-issues da issue, com label e bloqueios |
| `/implement-spec` | A spec e os tickets | O código na branch da issue e um pull request para `development` | O pull request está aberto com `Closes` para a issue e para cada ticket, e as checagens passam |

## Uma etapa por invocação

Ao terminar uma etapa, responda com o link do que ela publicou e o nome da próxima skill, e pare. O grill, por exemplo, termina com o resumo das decisões, os arquivos de domínio commitados e "Próximo passo: `/to-spec`".

Código, testes e pull request pertencem ao `/implement-spec`, ou ao `/implement` para um ticket só. Quando o usuário pedir algo que pula uma etapa, como implementar logo depois do grill, diga qual etapa fica de fora e siga o que ele decidir.

## A branch da issue

Os arquivos de domínio do grill e o código da implementação chegam a `development` juntos, num único pull request, pela branch `<n>-<slug>` da issue, com o slug tirado do título.

- **Grill**: antes da primeira escrita em `GLOSSARY.md` ou `docs/adr/`, crie a worktree da issue com `git fetch origin && git worktree add .worktrees/<n>-<slug> -b <n>-<slug> origin/development`. Se a branch já existe em `origin`, use `git worktree add .worktrees/<n>-<slug> <n>-<slug>`. Ao fim do grill, faça commit e push dos arquivos de domínio, sem abrir pull request.
- **`/implement-spec`**: a branch da issue é a branch de integração. Cada implementer cria sua worktree com `git worktree add .worktrees/<n>-<slug>-<ticket> -b <n>-<slug>-<ticket> origin/<n>-<slug>`. Faça push da branch de integração antes de cada despacho, porque a worktree do implementer parte da cópia em `origin`.
- **Pull request**: da branch da issue para `development`, com `Closes #<issue>` e um `Closes #<ticket>` por ticket no corpo.

## A spec vive na issue

O `/to-spec` publica a spec no corpo da issue que ela refina, como "Sobrescrever o corpo de uma issue" em `issue-tracker.md` descreve. O corpo original fica num comentário.

O gate de seams do `/to-spec` vem antes da publicação. Se o usuário seguir sem responder ao gate, publique a spec com os seams que você propôs e registre em "Notas adicionais" que eles não foram confirmados.

## O `/to-tickets` acrescenta sub-issues

O `/to-tickets` lê a spec no corpo da issue e publica cada ticket como sub-issue dela. "Do NOT close or modify any parent issue" quer dizer que a issue continua aberta e com o corpo que o `/to-spec` deixou: o `/to-tickets` só acrescenta sub-issues.
