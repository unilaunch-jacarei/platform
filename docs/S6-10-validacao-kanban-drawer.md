# Validação manual — detalhe da Tarefa (S6-10, tickets #151–#159)

Complementa `backend/tests/test_boards_routes.py`, `test_task_comments.py`,
`test_task_activity.py`, `test_notificacoes_de_tarefa.py` e os testes `bun test`
de `task-detail`, `task-comments`, `task-activity` e `task-mentions`. Os testes
HTTP cobrem contrato, permissões, notificações e paginação; aqui ficam o foco, o
teclado, o mobile, o markdown percebido e os estados visuais do drawer.

O recorte e a troca da foto ficam em
`docs/S6-09-validacao-imagem-de-perfil.md`; este roteiro cobre a foto onde ela
aparece dentro do Kanban.

## Pré-requisitos

- Banco local migrado com `alembic upgrade head`.
- Backend em `:8000` e frontend em `:5173` (ver `docs/DEVELOPMENT.md`).
- Um **Quadro** com quatro colunas, pelo menos três contas: `owner` ou `admin`,
  `member` e `viewer`. Ao menos duas contas com foto no Perfil e uma sem foto.
- Uma **Tarefa** com descrição em markdown, responsável, prioridade e prazo.
- Uma segunda **Tarefa** sem descrição e sem **Comentário de tarefa**, para os
  estados vazios.
- O Quadro aberto na raiz `/`, com `?board=<id>` na URL após selecionar o
  projeto.

## Roteiro

### 1. Abrir, fechar e foco (histórias 1, 2, 35, 36)

1. Clique no título de um cartão. Esperado: o drawer abre pela direita no
   desktop, com o título do cartão no cabeçalho e o resto do quadro escurecido.
   Evidência: captura com o drawer aberto.
2. Confirme que o fundo não rola e que Tab percorre apenas os controles do
   drawer (fechar, editar, campos, comentários e atividade), voltando ao início
   ao passar do último.
3. Feche com Esc. Esperado: o drawer fecha e o foco volta ao cartão de origem.
4. Reabra, feche clicando no fundo escurecido e, por fim, no botão “×”.
   Esperado: o foco volta ao cartão nas três formas.
5. Com o teclado, foque o título do cartão e pressione Enter e depois Espaço.
   Esperado: o drawer abre nas duas teclas.
6. Abra pelo deep link de uma **Notificação** (`/?board=…&task=…`). Esperado: o
   drawer abre já na **Tarefa** certa e o cartão continua visível atrás.

### 2. Leitura e estados (histórias 10, 39)

1. Na tarefa completa, confira Coluna, responsável com foto e **Nome**,
   prioridade, prazo, conclusão e as datas de criação e atualização.
2. Na tarefa sem descrição, esperado: “Esta tarefa ainda não tem descrição.”.
3. Sem **Comentário de tarefa**, esperado: “Nenhum comentário ainda.” com o
   convite para escrever quando o papel permite. Na **Atividade**, “Nada
   registrado ainda.”.
4. Com a rede lenta (devtools throttling), esperado: esqueletos de carregamento e
   anúncio “Carregando o detalhe da tarefa…”.
5. Pare o backend e reabra o drawer. Esperado: mensagem de indisponibilidade com
   “Tentar novamente”; ao religar o backend, a nova tentativa carrega.

### 3. Edição, markdown e permissões (histórias 3–9, 11, 40, 41)

1. Como `member`, clique em “Editar”. Esperado: o formulário abre com o título
   focado e os campos preenchidos.
2. Altere título, descrição com **negrito**, lista, código, citação, link e
   quebras de linha. Esperado: a prévia aparece enquanto você digita, com as
   quebras preservadas e o HTML cru exibido como texto.
3. Cole `<script>alert('x')</script>` na descrição. Esperado: o trecho aparece
   como texto, sem executar.
4. Apague o título e tente salvar. Esperado: erro por campo, foco no primeiro
   campo inválido e nenhuma requisição de escrita.
5. Preencha uma descrição com 20.001 caracteres (cole de um arquivo). Esperado:
   o contador chega a 20.000 e o campo impede o excedente.
6. Salve mudanças de título, responsável, prioridade, prazo e coluna. Esperado:
   “Alterações salvas.”, o cartão reflete os campos e a **Atividade** ganha as
   linhas correspondentes ao reabrir.
7. Mova a tarefa para a coluna “Concluído” pelo drawer. Esperado: conclusão
   preenchida e publicação automática na **Comunidade**.
8. Entre como `viewer` e abra o mesmo cartão. Esperado: “Somente leitura”, sem
   “Editar”, sem compositor de comentário e leitura completa do conteúdo.

### 4. Comentários, respostas e menções (histórias 12–19)

1. Como `member`, escreva um comentário com markdown e envie. Esperado:
   “Comentário enviado.”, o comentário aparece no fim da conversa com o **Nome**,
   a foto e o selo “Você”.
2. Responda ao comentário de outra pessoa. Esperado: a resposta fica indentada
   abaixo do topo, com “em resposta a …” e “Resposta enviada.”.
3. Edite o próprio comentário. Esperado: “editado” aparece ao lado do horário e a
   alteração persiste após recarregar.
4. Apague o próprio comentário e confirme. Esperado: “Comentário apagado.”, o
   topo some com as respostas e a **Atividade** mantém o histórico anterior.
5. Como `admin/owner`, apague um comentário de outra pessoa. Esperado: a ação é
   oferecida e o comentário some; a edição de comentário alheio não é oferecida.
6. Digite `@` e o início do **Nome** de um membro. Esperado: a lista de sugestões
   aparece, ↑↓ navega, Enter/Tab insere, Esc fecha e a menção vira o **Nome**
   completo no texto.
7. Envie e confira no comentário o bloco “Mencionou” com a inicial das pessoas.
8. Mencione alguém que saiu do Quadro. Esperado: não aparece na lista; se o texto
   citar o nome, nenhuma notificação ou vínculo é criado.

### 5. Atividade (histórias 22–24, 43)

1. Abra a **Atividade** de uma tarefa movimentada. Esperado: itens do mais
   recente ao mais antigo, com quem fez, o que fez e quando; mudanças de coluna,
   responsável, prioridade, prazo e conclusão aparecem.
2. Confira que os **Comentários de tarefa** aparecem como item próprio, com
   trecho curto e sem markdown quebrado.
3. Com mais de 20 itens, use “Carregar mais”. Esperado: a lista cresce sem
   duplicar itens e o botão some no fim.
4. Confira que o marcador de cada item usa a foto de quem agiu, caindo para a
   inicial quando não há foto.
5. Clique em “Atualizar”. Esperado: a lista recarrega do começo.
6. Com `viewer`, esperado: a **Atividade** é legível e sem controles de escrita.

### 6. Notificações (histórias 18–21, 43, 44)

1. Com outra conta, comente na tarefa e mencione a pessoa responsável. Esperado:
   o responsável e o criador recebem “Comentou na tarefa …”, o mencionado recebe
   “Mencionou você na tarefa …” e o autor da ação não recebe nada.
2. Responda ao comentário de alguém. Esperado: só o autor do comentário
   respondido recebe “Respondeu ao seu comentário na tarefa …”.
3. Abra `/notificacoes`. Esperado: a foto de quem agiu aparece na variante de 64
   px; sem foto, a inicial; descrição e “Abrir tarefa no Kanban” coerentes.
4. Clique na notificação. Esperado: o Kanban abre no drawer da tarefa certa.
5. Em `/configuracoes`, desligue o grupo **Tarefas** e repita o passo 1.
   Esperado: nenhuma notificação de tarefa é criada; religue depois.
6. Remova o acesso de quem recebeu ao Quadro e recarregue `/notificacoes`.
   Esperado: o item deixa de aparecer; o backend responde 404 ao abrir a tarefa
   por UUID.

### 7. Imagem de perfil no Kanban (histórias 25, 26, 30, 32)

1. No cartão, confira a foto circular do responsável ao lado do seletor e a
   variante de 64 px na aba Network.
2. No drawer, confira a foto do responsável (128 px) e a dos autores dos
   comentários (128 px no topo e 64 px nas respostas).
3. Remova a foto de um dos autores e recarregue. Esperado: a inicial do **Nome**
   aparece nos três lugares; sem **Nome** nem e-mail, aparece `?`.
4. Com o leitor de tela, confirme que a foto é decorativa: o **Nome** é anunciado
   uma única vez em cada lugar e nada novo entra na ordem de tabulação.

### 8. Mobile e temas (histórias 37, 34)

1. Em viewport de 390×844, abra o drawer. Esperado: tela cheia, cabeçalho fixo,
   campos em uma coluna e o compositor alcançável sem zoom.
2. Role até o fim, escreva um comentário e envie pelo celular. Esperado: teclado
   virtual não cobre o botão de envio e a conversa rola até o novo comentário.
3. Alterne o tema em `/configuracoes` e repita as seções 1, 3, 4 e 5. Esperado:
   drawer, chips de coluna, prioridade, markdown, fotos e foco visível legíveis
   nos dois temas. Evidência: capturas do claro e do escuro.

## Registro de evidências

- Capturas do drawer aberto, em edição, com erro de validação, com comentário,
  resposta e menção, na **Atividade** e no mobile.
- Capturas do tema claro e do escuro.
- Aba Network mostrando `/api/boards/tasks/{id}`, `.../comments`,
  `.../activity`, `/api/v1/markdown/preview` e `/api/perfil/imagem/{tamanho}?v=…`
  com os tamanhos esperados.
