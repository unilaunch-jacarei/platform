# ADR 0003 — Publicações automáticas de atividades

- **Status:** aceito
- **Data:** 2026-12-06
- **Relacionado:** issue #98 (S4-10)

## Contexto

A S4-10 registra na comunidade duas atividades geradas pela plataforma:
conclusão de tarefa e concessão de badge. Essas publicações:

- precisam de uma referência ao evento de origem, para não duplicar quando o
  fluxo é reprocessado;
- podem ser de projeto, e nesse caso só podem ser lidas por donos e membros do
  quadro;
- não podem virar públicas quando o quadro de origem é apagado.

## Decisão

1. **Mesma transação do evento.** A publicação é inserida na transação que
   conclui a tarefa ou concede a badge; se a publicação falhar, o evento de
   origem não fica sem o registro correspondente.
2. **Um evento, uma publicação.** `event_type`/`event_id` identificam o evento
   (`task.id` para a conclusão, `award.id` para a concessão) e um índice único
   parcial em `(event_type, event_id)`, ignorando `event_id` nulo, é o backstop
   para reprocessamentos concorrentes. A inserção usa savepoint para que uma
   colisão não derrube a transação de origem.
3. **Visibilidade no registro.** `posts.visibility` guarda `public` ou
   `project`. Publicações de projeto nascem com `project` e são filtradas pela
   participação atual no quadro; publicações globais nascem com `public`.
   Excluir o quadro zera `project_id` mas mantém `visibility = 'project'`, então
   a publicação continua oculta em vez de virar global.
4. **Visibilidade em toda leitura.** Timeline, salvos, curtidas, salvamentos,
   comentários, respostas e curtidas de comentário passam pelo mesmo filtro;
   quem não participa do projeto recebe 404, sem revelar a existência do card.
5. **Concessão automática publica.** O `overview` que concede badges por
   critério (inclusive o botão "Atualizar progresso") cria a publicação na
   mesma transação da concessão, como o fluxo manual.

## Consequências

- A migração `0021_post_visibility` preenche `visibility = 'project'` para as
  publicações que já tinham `project_id`.
- Uma tarefa concluída, reaberta e concluída de novo continua com uma única
  publicação, porque o evento é a tarefa.
- O rollback e a janela de deploy estão em `deploy/README.md`: a imagem anterior
  não conhece as revisões novas e o código anterior não aplica o filtro.
- Publicações de projeto apagadas não são migradas para globais nem removidas;
  ficam ocultas.
