# ADR 0003 — Identidade pública do autor

- **Status:** aceito
- **Data:** 2026-12-06

## Contexto

Na Comunidade, a identidade exibida ao lado de publicações, comentários e respostas era inconsistente: em alguns lugares o **Nome** era substituído por "Você", em outros o e-mail aparecia como fallback sem critério claro, e a autoria própria não tinha marcador confiável. Isso impedia reconhecer o que a própria pessoa escreveu e fazia a autoria parecer igual à dos outros.

O contrato de leitura já expunha identificador, **Nome** e e-mail do autor. Faltava uma regra única de exibição e uma marcação de autoria calculada no servidor.

## Decisão

1. **O Nome é a identificação principal.** O card mostra o **Nome** aparado; o selo "Você" aparece ao lado dele sem substituí-lo.
2. **O e-mail é o fallback público.** Quando o **Nome** está vazio, o e-mail aparado identifica o autor. Quando ambos estão vazios, o card mostra "Pessoa da comunidade". O e-mail segue exposto no feed por decisão de produto.
3. **A imagem de perfil é a inicial.** Ela usa a primeira letra do **Nome** ou, na falta dele, do e-mail; sem ambos, usa "?". É decorativa para leitores de tela, pois o **Nome** já está visível.
4. **`is_own` é derivado no servidor por sessão.** Em **Publicação**, é `true` somente quando `author_type == 'user'` e `user_id` é o do usuário autenticado; em **Comentário** e **Resposta**, quando o autor é o usuário autenticado. O servidor calcula a autoria do conteúdo vindo da API; no cliente, o item otimista da própria sessão nasce com `is_own: true` como estado local e é substituído pela resposta do servidor. O cliente não calcula autoria de conteúdo de terceiros, então não é possível forjá-la.
5. **Publicação automática nunca é minha.** Mesmo quando o **Sujeito da atividade** é o usuário autenticado, `is_own` é `false`; o card mantém o **Nome** do sujeito e o selo "Sistema".
6. **Sem migration ou backfill.** `is_own` é calculado na leitura para timeline, salvos, filtros e respostas de criação, curtida e salvamento.

## Consequências

- O contrato de leitura de **Publicação**, **Comentário** e **Resposta** ganha `is_own`; o `author` continua restrito a identificador, **Nome** e e-mail.
- O frontend normaliza `is_own` ausente ou malformado para `false`, mantendo o feed funcional com respostas antigas ou incompletas.
- Card da **Publicação** e conversa compartilham os mesmos ajudantes de identidade e a mesma regra de selo "Você".
- O composer de **Publicação** mantém "Você" como fallback local, porque ali a identidade é sempre a do usuário da sessão.
- Testes de rota cobrem publicação própria, de outra pessoa, automática sobre o usuário autenticado e automática sobre outra pessoa.

## Alternativas rejeitadas

- **Remover o e-mail da identidade pública:** perderia a identificação de contas sem **Nome**, contrariando o fallback definido para a Comunidade.
- **Calcular `is_own` no cliente comparando autores:** permitiria forjar autoria alterando o cliente e exigiria expor dados da sessão no feed.
- **Substituir o Nome por "Você":** esconde a identidade e não distingue homônimos; o selo ao lado preserva o **Nome**.
- **Marcar publicação automática sobre o usuário autenticado como minha:** confundiria atividade da plataforma com texto escrito pela pessoa.
