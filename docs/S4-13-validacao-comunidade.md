# Validação manual — fluxo completo da Comunidade (S4-13)

Complementa o teste automatizado `backend/tests/test_community_e2e.py` com a
passagem pelo navegador, incluindo o recarregar da página.

## Pré-requisitos

- Banco temporário com `alembic upgrade head`.
- Backend em `:8000` e frontend em `:5173` (ver `docs/DEVELOPMENT.md`).
- Três contas cadastradas em `/cadastro`: **A** (autora), **B** (membro do
  projeto) e **C** (fora do projeto). A cria um projeto, adiciona B como
  membro e, para o passo 6, cria uma badge de projeto.

## Roteiro

1. **A publica**: em `/comunidade`, publique um texto global e outro escolhendo
   o projeto no compositor. O seletor só lista projetos em que A pode publicar.
2. **B interage**: entre como B, curta, salve, comente e responda o próprio
   comentário na publicação de A. Confira os contadores no card.
3. **Recarregar**: dê F5 em `/comunidade`. O conteúdo, `likes_count`,
   `comments_count`, `liked`, `saved` e a resposta devem continuar iguais; o
   estado de salvo aparece no próprio card (opcional: `GET /api/v1/posts/saved`
   devolve a publicação).
4. **Exclusão por terceiros**: como C, tente excluir a publicação de A pela API
   (`DELETE /api/v1/posts/{id}`) → 403. Como A, exclua a publicação que B
   comentou e respondeu → 204; o card some do feed e os comentários deixam de
   ser acessíveis (404).
5. **Acesso restrito**: como C, a publicação do projeto não aparece no feed;
   abrir `/api/v1/posts/{id}/comments`, curtir, comentar ou excluir por id →
   404; tentar publicar no projeto de A → 403. Como B (membro), curtir e
   comentar → 200/201. Se houver um terceiro com papel `viewer`, ele lê mas
   curtir/comentar → 403.
6. **Eventos automáticos**:
   - conclua a mesma tarefa duas vezes (Concluído → A Fazer → Concluído) e
     confirme **uma** publicação `task` no feed;
   - conceda a mesma badge duas vezes ao mesmo usuário: a segunda resposta é
     `409` e continua existindo **uma** publicação `badge`.
7. **Limite por conta**: publique cinco vezes com a mesma conta em um minuto;
   a sexta devolve `429` (`code=rate_limit_exceeded`). Outra conta continua
   publicando normalmente.

## Evidências

- Capturas de tela do feed antes/depois do F5.
- Saídas das chamadas `curl` dos passos 4, 5 e 7 (403/404/204/429).
- Consulta `GET /api/v1/posts?post_type=task` e `?post_type=badge` mostrando um
  único `event_id` por evento.

## Critério de aceite

Todos os passos acima passam, e o teste automatizado
`pytest tests/test_community_e2e.py` continua verde.
