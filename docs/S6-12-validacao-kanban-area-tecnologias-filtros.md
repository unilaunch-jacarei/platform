# Validação manual — Kanban: área, tecnologias, filtros e saída dos painéis de horas (S6-12, ticket #169)

Complementa os testes `bun test` de `board-filters`, `boards`, `task-detail` e
`task-edit`, além dos testes de backend de área e tecnologias da tarefa. Os
testes puros cobrem busca sem acento e maiúscula, modos de responsável, OU
dentro de área/tecnologia/prioridade, E entre campos, contagem filtrada, estado
vazio e leitura/escrita dos filtros na URL. Aqui ficam o fluxo completo na
interface, os dois temas, o celular, a acessibilidade e a saída dos painéis de
horas do Kanban.

O chip no cartão e o multi-select no drawer foram entregues no ticket #168 e
são conferidos no passo 6; o fluxo base das sete colunas e do cartão enxuto está
em `docs/S6-11-validacao-kanban-fluxo.md`.

## Pré-requisitos

- Banco local migrado com `alembic upgrade head` (head
  `0033_tecnologias_da_tarefa`).
- Backend em `:8000` e frontend em `:5173` (ver `docs/DEVELOPMENT.md`).
- Um **Quadro** de teste com pelo menos três contas: `owner` ou `admin`,
  `member` e `viewer`.
- **Tarefas** variadas no quadro, incluindo:
  - uma com título e descrição que contenham acento (por exemplo, “Revisão”);
  - tarefas atribuídas à conta da sessão, a outra pessoa e sem responsável;
  - tarefas com **Área** Backend, Frontend e sem **Área**;
  - tarefas com **Tecnologias** diferentes, e ao menos uma com três ou mais
    tecnologias (por exemplo, Spring, PostgreSQL e Docker);
  - tarefas com prioridades baixa, média, alta e urgente.
- Sessões encerradas do Companion para conferir o total de horas no cabeçalho
  do projeto e as telas de horas do Dashboard e do Perfil.
- **Quadro** aberto em `/` com `?board=<id>` na URL. Se for validar o link
  compartilhado, mantenha a URL completa para comparar.

## Roteiro

### 1. Filtros por campo (histórias 13–20, 22)

1. Na barra **Filtros do quadro**, digite `revisao` em **Buscar**. Esperado: as
   tarefas com “Revisão” no título ou na descrição aparecem, mesmo com acento e
   maiúsculas diferentes; a busca em título e descrição funciona. Evidência:
   captura antes e depois.
2. Apague a busca e teste o seletor **Responsável** nos quatro modos:
   **Todas**, **Minhas tarefas** (deve usar a conta da sessão), **Sem
   responsável** e uma pessoa específica da lista. Esperado: cada modo mostra
   somente as tarefas correspondentes e o resumo no topo (“N de M tarefas
   visíveis”) acompanha.
3. Abra **Área** e marque Backend e Frontend. Esperado: aparecem tarefas das duas
   áreas (OU dentro do filtro); desmarcar uma remove só aquela área. A barra
   mostra o resumo e a quantidade de selecionadas.
4. Abra **Tecnologias** e marque Spring e Svelte, por exemplo. Esperado: aparecem
   tarefas com Spring ou Svelte, inclusive as que têm várias tecnologias; a
   contagem reflete o filtro.
5. Abra **Prioridade** e marque Alta e Urgente. Esperado: aparecem tarefas de
   qualquer uma das duas prioridades; desmarcar uma atualiza o resultado.
6. Em um quadro sem nenhuma tarefa classificada por área ou tecnologia, abra os
   respectivos menus. Esperado: aparece a mensagem de que não há classificação
   naquele quadro, sem erro.

### 2. Combinação e preservação na URL (histórias 21, 23, 26)

1. Combine **Minhas tarefas** + **Área** Backend + **Prioridade** Alta +
   **Buscar** por um termo. Esperado: só aparecem tarefas que atendem a todos os
   filtros ao mesmo tempo (E entre campos).
2. Confira a URL. Esperado: os parâmetros usam `q`, `resp`, `area`, `tec` e
   `prio`; `resp=me` representa **Minhas tarefas**, `resp=none` representa **Sem
   responsável** e `resp=<id>` representa uma pessoa. Área, tecnologia e
   prioridade repetem o parâmetro quando há mais de um valor.
3. Recarregue a página. Esperado: a barra mostra os mesmos filtros, as mesmas
   tarefas e as contagens das colunas.
4. Copie a URL e abra em outra aba ou conta. Esperado: a mesma visão filtrada é
   restaurada; **Minhas tarefas** passa a se referir a quem abriu o link.
5. Edite a URL adicionando um valor inválido em qualquer filtro (`resp`, `area`,
   `tec` ou `prio`), como `?resp=foo` ou `?area=lixo`, ou removendo um
   parâmetro. Esperado: valores inválidos são ignorados, identificadores que não
   existem no quadro não filtram e ausentes voltam ao padrão, sem quebrar o
   quadro.

### 3. Limpar filtros e estado vazio (histórias 24, 25)

1. Aplique filtros que não casem com nenhuma tarefa (por exemplo, buscar
   `inexistente`). Esperado: o quadro mostra o estado vazio “Nenhuma tarefa
   encontrada”, explicando que os filtros estão ativos, com o botão **Limpar
   todos os filtros**.
2. Clique em **Limpar todos os filtros** no estado vazio. Esperado: o quadro
   completo volta, os parâmetros de filtro saem da URL (o `board` permanece) e o
   foco vai para o campo **Buscar**.
3. Aplique alguns filtros e use **Limpar todos os filtros** na barra. Esperado: o
   mesmo comportamento, sem perder o quadro selecionado.
4. Com filtros ativos que deixam uma coluna vazia e outras com tarefas, esperado:
   a coluna vazia mostra “Nenhuma tarefa com os filtros atuais.” e a contagem
   dela é zero.

### 4. Contagem das colunas, progresso e ações com filtro ativo (histórias 27–29)

1. Aplique um filtro e confira o número ao lado do nome de cada coluna. Esperado:
   cada contagem é a de tarefas visíveis naquela coluna.
2. Confira o progresso do cabeçalho do projeto enquanto filtra. Esperado: a
   porcentagem continua sendo a do quadro inteiro, sem mudar com o filtro.
3. Com filtros ativos, crie uma **Tarefa** em uma coluna. Esperado: os filtros
   continuam na barra e na URL depois da criação; a tarefa aparece somente se
   atender aos filtros.
4. Com filtros ativos, arraste uma **Tarefa** para outra coluna (e também mova
   pelo drawer, se preferir). Esperado: os filtros continuam ativos na barra e
   na URL após a movimentação.
5. Com filtros ativos, abra o drawer de uma tarefa, altere o responsável e salve.
   Esperado: o drawer reflete a mudança, o cartão sai ou entra do recorte
   conforme o novo responsável e os filtros permanecem na URL (não há ação
   `assign` separada no formulário; a atribuição acontece pelo `PATCH` do
   drawer). Ao fechar o drawer, os filtros continuam.
6. Com filtros ativos, exclua uma **Tarefa**. Esperado: os filtros continuam na
   barra e na URL depois da exclusão.
7. Recarregue depois de cada ação. Esperado: o mesmo recorte continua aplicado.

### 5. Saída dos painéis de horas (histórias 30–32)

1. Abra o Kanban. Esperado: não aparecem mais os painéis “Horas por projeto”
   nem “Horas da equipe”; no lugar deles está a barra de filtros acima das
   colunas.
2. Confira o cabeçalho do projeto. Esperado: o total de horas acumuladas via
   Companion continua visível.
3. Abra as ferramentas de desenvolvedor (aba Rede) e recarregue `/`. Esperado:
   a requisição `/api/v1/companion/boards/<id>/hours` não é feita pelo Kanban;
   as horas por projeto usadas no cabeçalho continuam vindo de
   `/api/v1/companion/hours`.
4. Abra o Dashboard e o Perfil. Esperado: as telas de horas continuam mostrando
   as horas e sessões como antes. O endpoint de horas da equipe continua na API
   (`GET /api/v1/companion/boards/{id}/hours`), sem mudança.
5. Verifique em um quadro em que a conta é `admin`/`owner` que o Kanban não faz a
   chamada de horas da equipe; o restante do Dashboard e do Perfil não mudou.

### 6. Chip no cartão e multi-select no drawer (histórias 1–12, 33–39)

1. No cartão de uma tarefa com **Área** e **Tecnologias**, confira o chip
   discreto com a área e até duas tecnologias; com três ou mais, deve aparecer
   “+N”. Sem área nem tecnologias, o chip não aparece. Evidência: captura do
   cartão.
2. Passe o cursor e use leitor de tela ou inspecione o grupo do chip. Esperado:
   ele tem rótulo acessível com área e tecnologias e não substitui título,
   responsável nem última movimentação.
3. Como `member` ou superior, abra o drawer, entre em edição e classifique uma
   tarefa: escolha uma **Área** no catálogo e use o multi-select de
   **Tecnologias** com busca para adicionar e remover tecnologias (respeitando o
   limite de 10). Salve. Esperado: o chip do cartão atualiza e os filtros de
   área/tecnologia passam a encontrar a tarefa.
4. Como `viewer`, abra o drawer de uma tarefa classificada. Esperado: área e
   tecnologias aparecem em leitura, sem controles de edição.
5. Volte ao quadro e filtre por uma das tecnologias recém-adicionadas. Esperado:
   a tarefa aparece no recorte.

### 7. Acessibilidade, dois temas e celular (histórias 36–38)

1. Navegue só pelo teclado: foque **Buscar**, digite; tabule para
   **Responsável** e para os menus **Área**, **Tecnologias** e **Prioridade**.
   Abra e feche cada menu com Enter/Espaço; marque e desmarque opções com Espaço;
   feche um menu aberto pelo resumo com Esc. Esperado: todos os controles são
   operáveis, com foco visível e sem armadilha de foco.
2. Com leitor de tela, confira os nomes acessíveis dos resumos (“Área: …”,
   “Tecnologias: …”, “Prioridade: …”), o anúncio da contagem em
   `aria-live`, as legendas dos checkboxes, a contagem de cada coluna e o estado
   vazio com o botão de limpar.
3. Alterne entre os temas claro e escuro. Esperado: barra, menus, checkboxes,
   botões, estado vazio e chips permanecem legíveis e coerentes nos dois temas,
   usando os tokens visuais.
4. Em uma largura de celular (por exemplo, 390 px), abra o Kanban. Esperado: a
   página não rola na horizontal; a barra de filtros quebra em linhas/coluna,
   os menus abrem dentro do fluxo sem estourar a tela e o quadro mantém apenas a
   rolagem horizontal interna das colunas. Teste abrir um menu, marcar um filtro
   e limpar pelo toque.
5. Aumente o zoom para 200% e confira que a barra continua operável sem rolagem
   horizontal da página.

## Fora de escopo desta validação

- Administração do catálogo de tecnologias (ticket #170).
- Busca/filtro no servidor, paginação, filtros salvos, filtro por coluna, prazo
  ou data de movimentação.
- Alterações no Dashboard, no Perfil, no Companion ou na API de horas da equipe.
