# Validação manual — imagem de perfil (S6-09, ticket #158)

Complementa `backend/tests/test_imagem_de_perfil.py` com a passagem pelo
navegador: prévia do recorte, troca, remoção, erros e os dois temas. O teste HTTP
cobre upload, formatos, tamanho, variantes, entrega e ETag; aqui ficam o recorte
percebido e os estados visuais.

## Pré-requisitos

- Banco local migrado com `alembic upgrade head`.
- Backend em `:8000` e frontend em `:5173` (ver `docs/DEVELOPMENT.md`).
- Uma conta com Nome preenchido e outra sem Nome nem e-mail visível (para ver o
  `?`), ambas com acesso ao Perfil.
- Três arquivos de teste: um JPEG em paisagem (por exemplo 1600×900), um PNG em
  retrato e um WebP quadrado, cada um com menos de 2 MB. Um GIF e um arquivo de
  texto completam os casos inválidos.

## Roteiro

### 1. Enviar e recortar

1. Entre e abra `/perfil`. Esperado: seção “Sua foto” com a moldura quadrada
   exibindo a inicial do Nome e o botão “Enviar foto”.
2. Escolha o JPEG em paisagem. Esperado: a moldura cresce e mostra a prévia do
   recorte quadrado, com o selo “Prévia do recorte”, o nome do arquivo, o
   controle “Zoom”, os botões de mover o enquadramento e os botões “Salvar foto”
   e “Cancelar”. Evidência: captura da seção.
3. Arraste a foto dentro da moldura para as laterais, aumente o “Zoom” e use os
   botões de mover. Esperado: a prévia acompanha o enquadramento e mantém o
   quadrado; “Centralizar” volta ao centro com zoom 1.
4. Clique em “Cancelar”. Esperado: a moldura volta ao tamanho e à inicial, e o
   seletor de arquivo fica limpo.
5. Repita a escolha, escolha um enquadramento e clique em “Salvar foto”.
   Esperado: o envio leva o recorte já feito no navegador, a mensagem “Foto
   atualizada” aparece, a cabeça do Perfil e a moldura mostram a foto (variante
   512) e o botão passa a “Trocar foto”. Evidência: capturas antes/depois.
6. Recarregue sem cache limpo. Esperado: a foto vem da rota autenticada do BFF
   com `Cache-Control: private` e `ETag` (aba Network) e a segunda visita recebe
   `304`.

### 2. Trocar e remover

1. Clique em “Trocar foto” e envie o PNG em retrato. Esperado: o recorte continua
   quadrado, agora com o enquadramento que você escolher; a foto anterior é
   substituída.
2. Clique em “Remover foto”. Esperado: primeiro aparece a confirmação “Remover a
   foto e voltar à inicial?”; “Manter foto” desfaz a intenção.
3. Confirme com “Sim, remover”. Esperado: mensagem de sucesso, a moldura e a
   cabeça voltam à inicial do Nome, o botão volta a “Enviar foto” e a rota da
   variante responde 404.

### 3. Fallback da inicial

1. Com a conta sem foto e sem Nome, abra `/perfil`. Esperado: a inicial exibida é
   `?`.
2. Preencha o Nome em “Como você aparece na plataforma”, salve e recarregue.
   Esperado: a inicial passa a ser a primeira letra do Nome, com acento e
   maiúscula corretos (`toLocaleUpperCase('pt-BR')`).

### 4. Erros claros

1. Escolha um GIF. Esperado: “Envie uma imagem JPEG, PNG ou WebP.” antes de
   qualquer envio; a moldura não muda.
2. Escolha um arquivo de texto renomeado para `.png`. Esperado: o navegador
   recusa antes do envio com “Não foi possível ler a imagem. Envie outro
   arquivo.” e a moldura volta ao estado anterior.
3. Escolha uma imagem acima de 2 MB. Esperado: “A imagem deve ter no máximo
   2 MB.”, sem chamada ao backend.
4. Com o backend parado, tente salvar. Esperado: “O serviço do Perfil está
   indisponível. Tente novamente em instantes.”, sem perder o enquadramento.

### 5. Teclado, leitor de tela e temas

1. Percorra a seção apenas com Tab. Esperado: o seletor de arquivo recebe foco
   visível, o “Zoom”, os botões de mover, “Centralizar”, “Salvar foto”,
   “Cancelar” e “Remover foto” também; a confirmação anuncia o texto antes dos
   botões.
2. Com o leitor de tela, confirme que “Sua foto”, o estado (“Foto atual”, “Você
   ainda não enviou uma foto”, “Prévia de …”) e as mensagens de erro são
   anunciados (`role="alert"`/`aria-live`).
3. Alterne o tema em `/configuracoes` e repita os passos 1–4. Esperado: moldura,
   selo da prévia, textos e botões legíveis e com contraste nos dois temas.
   Evidência: capturas do tema claro e do escuro.

### 6. Comunidade (ticket #160)

Complementa `backend/tests/test_feed_imagem_de_perfil.py` e os parsers de
`frontend/src/lib/social.test.ts`: aqui ficam a foto percebida no card e na
conversa, a variante carregada e a decoratividade.

1. Publique com uma conta que tem foto. Esperado: o card da **Publicação** mostra
   a foto circular no lugar da inicial, e o **Nome** continua visível ao lado.
2. Abra os comentários e comente com outra conta que também tem foto. Esperado: o
   **Comentário** e a **Resposta** mostram a foto de cada **Autor**.
3. Na aba Network, confira a variante entregue por `/api/perfil/imagem/{tamanho}?v=…`:
   64 para o card, 128 para o comentário e 64 para a **Resposta**. O `srcset` só
   oferece 64/128 no card e na **Resposta** e 128/512 no comentário, então em tela
   de 64 px a variante de 512 nem é pedida. Esperado: as URLs mudam quando a
   pessoa troca a foto, e o `ETag` invalida o cache antigo.
4. Remova a foto de um dos autores e recarregue o feed. Esperado: o card e a
   conversa voltam à inicial do **Nome**; com **Nome** e e-mail vazios, aparece `?`.
5. Com o leitor de tela, confirme que a foto é decorativa (o **Nome** é anunciado
   uma única vez) e que o selo “Você” continua ao lado do **Nome**.
6. Alterne o tema e repita os passos 1–2. Esperado: a foto e a inicial recortada
   em círculo seguem legíveis, com contraste no anel e no texto. Evidência:
   capturas do card e do comentário nos dois temas.

### 7. Kanban e Notificações (ticket #159)

Complementa `backend/tests/test_identidade_imagem.py` e os parsers de
`boards.test.ts`, `task-detail.test.ts`, `task-comments.test.ts` e
`notificacoes.test.ts`: aqui ficam a foto percebida no **Cartão**, no drawer, nos
**Comentários de tarefa** e nas **Notificações**, a variante carregada e a
decoratividade.

1. Abra um **Quadro** com um responsável que tem foto. Esperado: o **Cartão**
   mostra a foto circular ao lado do seletor de responsável; a variante pedida é
   a de 64 px.
2. Abra o **Cartão** e confira o bloco “Responsável”. Esperado: foto e **Nome**
   visíveis, variante de 128 px.
3. Comente na **Tarefa** com duas contas que têm foto. Esperado: cada
   **Comentário de tarefa** mostra a foto do **Autor** (128 px), com o **Nome**
   ao lado.
4. Traga as Notificações de alguém que tem foto e abra `/notificacoes`.
   Esperado: o item mostra a foto do **autor da ação** na variante de 64 px; sem
   foto, a inicial; sem **autor da ação**, o selo do sistema.
5. Remova a foto de um dos autores e recarregue o **Quadro** e as
   **Notificações**. Esperado: a inicial do **Nome** aparece no cartão, no drawer
   e no comentário; com **Nome** e e-mail vazios, aparece `?`.
6. Com o leitor de tela, confirme que a foto é decorativa nos quatro lugares (o
   **Nome** aparece uma vez no seletor, no bloco do responsável, no cabeçalho do
   comentário e no cabeçalho da **Notificação**) e que nada novo entra na ordem
   de tabulação.
7. Alterne o tema e repita os passos 1–4. Esperado: a foto e a inicial circular
   seguem legíveis nos dois temas. Evidência: capturas do cartão, do drawer, do
   comentário e do item de Notificação nos dois temas.
