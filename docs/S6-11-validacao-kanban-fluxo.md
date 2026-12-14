# Validação manual — fluxo do Kanban (S6-11, tickets #163–#165)

Complementa `backend/tests/test_boards_manager.py`, `test_boards_routes.py`,
`test_notificacoes_de_tarefa.py`, `test_fluxo_de_colunas_migration.py`,
`test_ultima_movimentacao_migration.py` e os testes `bun test`
de `boards` e `task-detail`. Os testes HTTP e de manager cobrem as regras de
negócio, permissões, auditoria e contratos; aqui ficam as sete **Colunas**, o
**Cartão** enxuto, o auto-assign percebido na interface, os dois **temas**, o
celular e a acessibilidade.

O detalhe da **Tarefa** é validado a fundo em
`docs/S6-10-validacao-kanban-drawer.md`; este roteiro cobre o fluxo completo do
**Quadro** e o que o drawer mostra quando o auto-assign acontece.

## Pré-requisitos

- Banco local migrado com `alembic upgrade head`.
- Backend em `:8000` e frontend em `:5173` (ver `docs/DEVELOPMENT.md`).
- Um **Quadro** de teste (por exemplo, Site da Comunidade / Projeto Integrador)
  com pelo menos três contas: `owner` ou `admin`, `member` e `viewer`. Ao menos
  uma conta com **imagem de perfil** e uma sem.
- Uma **Tarefa** sem responsável em **A Fazer**, uma em **Backlog**, uma em
  **Em refinamento** e uma **Tarefa** já atribuída a outra pessoa em **A Fazer**.
- Um **Quadro** legado de quatro colunas já migrado, se possível para conferir o
  resultado da migração na interface.
- O **Quadro** aberto na raiz `/`, com `?board=<id>` na URL após selecionar o
  projeto.

## Roteiro

### 1. Sete colunas e migração (histórias 1–8, 26, 27)

1. Abra o **Quadro** no desktop. Esperado: as sete **Colunas** na ordem
   **Backlog**, **Em refinamento**, **A Fazer**, **Em andamento**, **Pronto pra
   testes**, **Em teste** e **Concluído**, com o quadro rolando na horizontal se
   a largura não couber. Evidência: captura do quadro inteiro.
2. Confira em um **Quadro** legado que a coluna que era **Em review** virou
   **Pronto pra testes**, que **A Fazer** continua com as mesmas **Tarefas** e
   que **Backlog**, **Em refinamento** e **Em teste** começam vazias.
3. Mova uma **Tarefa** entre colunas vizinhas e distantes no desktop, arrastando
   pelo **Cartão**. Esperado: a **Tarefa** entra na coluna de destino e a
   contagem das duas colunas muda.
4. Abra o drawer de uma **Tarefa** e mude a coluna pelo campo **Coluna**.
   Esperado: o **Cartão** muda de coluna ao salvar e a data de última
   movimentação acompanha.
5. Crie uma **Tarefa** nova em **Backlog**. Esperado: ela aparece na coluna com a
   data de última movimentação do momento da criação.
6. Como `admin`/`owner`, edite título, descrição, prioridade ou prazo de uma
   **Tarefa** sem mudar de coluna. Esperado: a data de última movimentação do
   **Cartão** e do drawer não muda.
7. Confira o progresso do projeto: só **Tarefas** em **Concluído** contam como
   concluídas. Confira no Dashboard e no Companion que apenas **Em andamento**
   representa trabalho em andamento.

### 2. Cartão enxuto (histórias 9–17, 25, 29)

1. Passe o mouse e foque o **Cartão** de uma **Tarefa** com responsável.
   Esperado: o cartão mostra apenas título, imagem de perfil + **Nome** do
   responsável e data da última movimentação em formato curto (dia/mês); não há
   seletor de responsável, prioridade, prazo nem descrição. Evidência: captura
   do cartão.
2. Confira o atributo `title` da data e o leitor de tela. Esperado: o instante
   completo da última movimentação é anunciado junto da data curta.
3. Em uma **Tarefa** sem responsável, esperado: “Sem responsável” no lugar da
   imagem e do nome.
4. Abra o drawer pela mesma **Tarefa**. Esperado: título, responsável com imagem
   e **Nome**, prioridade, prazo, descrição e as datas de criação, atualização e
   última movimentação coincidem com o **Cartão**.
5. Como `member`, abra o drawer em modo de edição. Esperado: o campo
   **Responsável** aparece somente ali; salve uma troca de responsável e confira
   o **Cartão** atualizado. Como `viewer`, esperado: leitura sem “Editar” e sem
   seletor no cartão ou no drawer.
6. Passe o mouse sobre o **Cartão** e confira que a ação de excluir continua
   disponível; clique no título para abrir o drawer.
7. Com o teclado, foque o botão do título do **Cartão** e pressione Enter e
   depois Espaço. Esperado: o drawer abre nas duas teclas, com foco preso dentro
   dele e retorno ao **Cartão** ao fechar com Esc, clique no fundo ou “×”.

### 3. Auto-assign ao entrar em Em andamento (histórias 18–25)

1. Como `member`, arraste a **Tarefa** sem responsável de **A Fazer** para **Em
   andamento**. Esperado: o **Cartão** passa a mostrar a imagem de perfil e o
   **Nome** de quem moveu, e a data de última movimentação muda. Evidência:
   captura antes e depois.
2. Abra a **Atividade da tarefa**. Esperado: entre as mudanças mais recentes
   aparece “Movida para coluna Em andamento” e “Responsável definido
   automaticamente”, com quem moveu como ator.
3. Repita o passo 1 a partir de **Backlog** e de **Em refinamento**. Esperado: o
   auto-assign acontece nas duas origens e só na entrada em **Em andamento**.
4. Mova uma **Tarefa** sem responsável de **Em andamento** para **Pronto pra
   testes** ou **Em teste**. Esperado: ela continua sem responsável; mover para
   outra coluna não atribui.
5. Repita o passo 1 pelo drawer, trocando o campo **Coluna** para **Em
   andamento** e salvando sem preencher **Responsável**. Esperado: o mesmo
   auto-assign, o diálogo mostra “Alterações salvas.” e o responsável aparece no
   drawer e no **Cartão**.
6. Abra `/notificacoes` com a conta que moveu. Esperado: nenhuma notificação
   nova de tarefa atribuída para a própria pessoa.

### 4. Responsável existente e atribuição explícita (histórias 20, 23, 24)

1. Como `member`, mova para **Em andamento** a **Tarefa** de **A Fazer** que já
   tem responsável. Esperado: o responsável anterior permanece no **Cartão** e no
   drawer, e a **Atividade** registra só a mudança de coluna, sem “Responsável
   definido automaticamente”.
2. Em uma **Tarefa** sem responsável, mova pelo drawer para **Em andamento** e,
   no mesmo salvamento, escolha outra pessoa em **Responsável**. Esperado: o
   responsável escolhido é mantido e o auto-assign não o sobrescreve.
3. Como `member`, atribua pelo drawer uma **Tarefa** de outra pessoa. Esperado:
   a pessoa atribuída recebe a **Notificação** de tarefa atribuída e quem
   atribuiu não; o item abre o drawer pela deep link `?board=…&task=…`.
4. Como `viewer`, tente mover uma **Tarefa** para **Em andamento** pelo drawer.
   Esperado: o controle de escrita não é oferecido; se a requisição for
   forçada, o backend devolve 403 e a **Tarefa** continua sem responsável.
5. Com uma conta que não participa do **Quadro**, abra `/` e tente acessar a
   **Tarefa**. Esperado: o **Quadro** não aparece na lista e o acesso direto à
   **Tarefa** responde 404, sem atribuição.

### 5. Acessibilidade, celular e temas (histórias 29, 30)

1. Navegue o **Quadro** só com teclado: Tab alcança o botão “+”, os títulos dos
   **Cartões**, a ação de excluir e o drawer; o foco visível acompanha cada
   controle. Evidência: captura com foco visível.
2. Com leitor de tela, confira que a imagem de perfil é decorativa (o **Nome**
   é anunciado uma única vez), que a data de última movimentação tem rótulo
   completo e que os erros e avisos usam regiões vivas.
3. Em viewport de 390×844, abra o **Quadro**. Esperado: o cartão enxuto continua
   legível, as colunas rolam na horizontal e o drawer abre em tela cheia, com o
   campo **Coluna** e o auto-assign operáveis sem zoom. Evidência: captura no
   celular.
4. Com o celular, mova uma **Tarefa** sem responsável para **Em andamento** pelo
   drawer e confira o responsável no **Cartão** após fechar.
5. Alterne o **tema** em `/configuracoes` e repita as seções 1, 2, 3 e 5.
   Esperado: **Colunas**, **Cartão** enxuto, trilho de status, drawer, imagem de
   perfil, data de última movimentação e foco visível legíveis nos dois temas.
   Evidência: capturas do tema claro e do escuro.

## Registro de evidências

- Capturas do **Quadro** com as sete **Colunas**, do **Cartão** enxuto com e sem
  responsável, do drawer em leitura e edição.
- Capturas do antes e depois do auto-assign vindo de **Backlog**, **Em
  refinamento** e **A Fazer**, e da **Atividade** com “Responsável definido
  automaticamente”.
- Capturas do responsável existente mantido e da atribuição explícita no mesmo
  PATCH.
- Captura de `/notificacoes` sem item para quem moveu e com item para a pessoa
  atribuída por outra conta.
- Capturas no mobile (390×844) e nos temas claro e escuro.
- Aba Network mostrando `PATCH /api/v1/boards/tasks/{id}` com resposta contendo
  `assignee_id`, `moved_at` em UTC e `GET .../activity` com a atribuição
  automática.
