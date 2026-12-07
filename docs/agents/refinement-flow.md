# Fluxo de refinamento

A ordem é fixa: `grill` → `to-spec` → `to-tickets` → `implement-spec`. Cada etapa consome a saída da anterior.

| Etapa | Consome | Produz |
| --- | --- | --- |
| `grill` | O pedido e o código | Decisões acordadas na conversa, sem arquivo |
| `to-spec` | As decisões do `grill` | Spec publicada no tracker |
| `to-tickets` | A spec publicada | Tickets com arestas de bloqueio |
| `implement-spec` | Spec e tickets | Implementação na branch de integração |

## A spec é o artefato durável

- O turno do `to-spec` não termina sem a spec publicada, mesmo que a conversa mude de assunto ou outra skill seja invocada.
- O gate de seams do `to-spec` é respondido antes de qualquer `to-tickets`. Se o usuário pular o gate, publique a spec mesmo assim; o `to-tickets` vem depois.
- Spec de uma issue existente vive no corpo dessa issue, depois de preservar o corpo original como comentário. Quando o corpo original for um pedido que deve continuar legível, crie uma issue de spec própria em vez de sobrescrever.

## O que o `to-tickets` não faz

- Não publica spec: quando ele roda, a spec já está publicada.
- Não fecha nem altera a issue pai. "Não modifique o pai" significa "não feche o pai quando as filhas fecharem", não "não publique a spec nele".
