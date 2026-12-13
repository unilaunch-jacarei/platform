# ADR 0006 — Notificações: idempotência, agregação de curtidas e visibilidade

- **Status:** aceito
- **Data:** 2026-12-12
- **Relacionado:** issues #132 e #145 (Sprint 5)

## Contexto

A Sprint 5 introduz **Notificações** persistidas para o **destinatário** quando
alguém comenta, responde, curte, concede uma conquista ou mexe nas tarefas de um
projeto. A geração acontece na mesma transação do evento de origem, sem fila,
worker ou processo em background. Três decisões não são óbvias:

- retry, reprocessamento ou concorrência não podem duplicar o item;
- curtidas são alto volume e não podem virar uma linha por pessoa;
- o quadro ou a publicação de origem pode ser apagado, e o destinatário pode
  perder o acesso, sem que a **Notificação** vaze a existência do alvo.

## Decisão

1. **Um evento, uma notificação por destinatário.** `event_type`/`event_id`
   identificam o registro de origem, e o índice único parcial
   `uq_notificacoes_recipient_type_event` em
   `(recipient_id, type, event_type, event_id)`, ignorando `event_id` nulo,
   é o backstop contra duplicidade. A inserção usa savepoint, como a publicação
   automática do feed (ADR 0003, decisão 2), para que uma colisão não derrube a
   transação de origem. A conclusão de tarefa usa a própria tarefa como evento,
   qualquer que seja o caminho: `PATCH` da tarefa, mudança de status da coluna
   ou criação direta numa coluna `done`.
2. **Curtida agrega por destinatário e publicação.** A notificação de curtida
   usa `event_type = 'post'` e `event_id = post.id`, de modo que a chave é o
   destinatário e a publicação, não a curtida individual. Uma curtida nova
   incrementa `count`, grava o autor da ação mais recente e volta o item para
   não lido; descurtir não apaga a notificação. Repetir a mesma curtida é
   idempotente pela chave.
3. **Visibilidade recalculada na leitura.** `board_id` e `post_id` referenciam o
   quadro e a publicação com `ON DELETE SET NULL`: apagar o alvo preserva o
   histórico, mas a leitura esconde o item quando ele deixou de existir ou
   quando o destinatário não tem mais acesso. `recipient_id` usa `CASCADE`,
   porque a lista não sobrevive à conta destino. Toda leitura filtra pelo
   destinatário autenticado.

## Consequências

- A migração `0025_notificacoes` cria a tabela, o índice único parcial de evento
  e os índices de listagem e de não lidas por destinatário.
- Como o evento é a tarefa, atribuir ou concluir a mesma tarefa de novo não cria
  outra notificação do mesmo tipo para o mesmo destinatário, mesmo alternando a
  coluna entre `done` e outro status.
- Curtidas de pessoas diferentes na mesma publicação aparecem como um único
  item, com a contagem e o autor da ação mais recente.
- Apagar o quadro, a publicação ou o autor da ação não remove a notificação;
  apagar o destinatário remove a lista inteira.
- Retenção e expurgo ficam fora desta entrega; sem política, os itens com alvo
  apagado permanecem no banco, ocultos na leitura.
- O rollback de deploy está em `deploy/README.md`: a imagem anterior não conhece
  a tabela e continua funcionando, porque nada a consulta até a #133.
