# Validação manual — Dashboard, Perfil, Notificações e Configurações (S5-13)

Complementa o teste automatizado `backend/tests/test_sprint5_e2e.py` com a
passagem pelo navegador: tema sem piscar, gráfico semanal legível por leitor de
tela, foco visível e os estados de vazio e de indisponibilidade que o teste HTTP
não alcança.

## Pré-requisitos

- Banco local migrado com `alembic upgrade head`.
- Backend em `:8000` e frontend em `:5173` (ver `docs/DEVELOPMENT.md`).
- Três contas cadastradas em `/cadastro`: **A** (Ana), **B** (Bruno) e **C**
  (Carla). A cria um projeto, adiciona B como membro e C como administradora.
- Um curso aprovado no catálogo para o Perfil de A. Em desenvolvimento, semeie
  direto no SQLite antes de subir o backend:

  ```bash
  sqlite3 backend/platform.db "
    insert into academic_courses (id, name, normalized_name, status, created_at, updated_at)
    select '7f0f6a4e-2f8a-4b1c-9d3e-5a6b7c8d9e0f', 'Engenharia de Software',
           'engenharia de software', 'approved', datetime('now'), datetime('now')
    where not exists (
      select 1 from academic_courses where normalized_name = 'engenharia de software'
    );"
  ```

  Em staging ou produção, aprove o curso com a conta superusuária em
  `PATCH /api/v1/leads/catalog/courses/{id}/approve`.
- Uma tarefa de B em uma coluna de andamento, para registrar horas pelo
  Companion ou por `curl` (seção 2, passo 5) e validar o resumo do Perfil.

## Roteiro

### 1. Dashboard

1. **Conta nova**: entre com uma conta sem horas, tarefas ou conquistas e abra
   `/dashboard`. Esperado: boas-vindas “Seu Dashboard está pronto para começar”,
   todos os indicadores em zero, as listas de atividade e de conquistas com a
   mensagem de vazio e o gráfico com sete dias em `0min`. Evidência: captura da
   página inteira.
2. **Gráfico acessível**: com o leitor de tela (ou a árvore de acessibilidade do
   DevTools), percorra a seção “Horas na semana”. Esperado: uma `figure` com a
   legenda “Horas trabalhadas por dia na semana corrente, de segunda a domingo.
   Total de …”, cada dia anunciado como “segunda-feira: 0min” e as barras
   marcadas como decorativas (`aria-hidden`). O indicador de “Progresso médio”
   expõe uma `progress` com `aria-label`. Evidência: captura da árvore de
   acessibilidade e do HTML.
3. **Indicadores após a conclusão**: como B, conclua uma tarefa atribuída a ele
   em um projeto de A e recarregue `/dashboard`. Esperado: “Tarefas concluídas”
   e “Tarefas na semana” sobem, a conclusão aparece em “Atividade recente” com o
   nome do projeto e a data, e o progresso médio acompanha o quadro. Evidência:
   capturas antes/depois.
4. **Horas e histórico**: encerre a sessão de horas do pré-requisito e recarregue.
   Esperado: “Horas na semana” e “Horas no total” somam a duração encerrada; a
   barra do dia correspondente deixa de ser vazia. Evidência: captura dos indicadores
   e do gráfico.
5. **Indisponibilidade**: pare o backend (`Ctrl+C` ou `docker compose stop
   backend`) e recarregue `/dashboard`. Esperado: seção `role="alert"` “Não foi
   possível carregar o Dashboard”, com o botão “Tentar novamente” (`POST
   ?/retry`) levando de volta ao `/dashboard` depois que o backend volta.
   Evidência: captura do alerta e do `POST` na aba Network.

### 2. Perfil

1. **Dados acadêmicos vazios**: em `/perfil`, antes de preencher, confira a
   mensagem “Complete seus dados acadêmicos para contextualizar seu Perfil.” e o
   campo E-mail somente leitura. Evidência: captura do cabeçalho e do formulário.
2. **Salvar**: preencha nome, curso pelo combobox (o catálogo só oferece curso
   aprovado), semestre e bio, e clique em “Salvar alterações”. Esperado: aviso de
   sucesso, cabeçalho com curso e semestre, e os mesmos valores depois do F5.
   Evidência: captura antes/depois e resposta `PATCH /api/v1/usuarios/me/perfil`
   com `200` na aba Network.
3. **Foco na validação**: apague o nome e envie. Esperado: mensagem “Confira os
   campos destacados antes de salvar.” e o foco vai para o primeiro campo
   inválido, com `aria-invalid` e borda de erro. Evidência: captura com o foco
   visível e o campo marcado.
4. **E-mail é somente leitura**: confirme que o campo E-mail não é editável e
   que o texto aponta para as Configurações e para o suporte. Evidência:
   captura.
5. **Horas**: com a sessão encerrada do pré-requisito, confira “Total no
   período”, “Sessões encerradas”, “Projetos com horas”, a lista “Por projeto” e
   “Sessões encerradas” no histórico, com projeto, tarefa, início, fim e duração.
   Evidência: captura da seção e resposta `GET /api/v1/companion/hours/resumo`.
6. **Sessão ativa**: inicie uma sessão pelo Companion sem encerrar e recarregue.
   Esperado: cartão “Sessão ativa · fora do total” com tarefa, projeto e início,
   e o total inalterado. Evidência: captura.
7. **Filtros**: alterne “Últimos 30 dias”, “Mês atual” e “Tudo” e filtre por um
   projeto. Esperado: o período atual recebe `aria-current="page"`, a lista e o
   total acompanham o filtro e o histórico vazio mostra “Nenhuma sessão encerrada
   neste período.” Evidência: URL, captura e `GET /api/v1/companion/sessions?…`.
8. **Vazios e indisponibilidade**: sem horas, confira “Você ainda não tem horas
   encerradas neste período.”; pare o backend e recarregue. Esperado: alertas
   “Não foi possível carregar seus dados acadêmicos”, “Não foi possível carregar
   suas horas.” e “Não foi possível carregar o histórico.”, com “Tentar
   novamente”. Evidência: capturas.

### 3. Notificações

1. **Indicador e contador de Notificações**: como A, receba um comentário, uma curtida e uma conclusão
   de tarefa. Esperado: o indicador de Notificações da barra superior anuncia “Notificações, 3 não
   lidas” e mostra o número no contador. Evidência: captura e `aria-label` no
   DevTools.
2. **Lista**: abra `/notificacoes`. Esperado: itens com autor, descrição, data,
   link do módulo, selo “Não lida”; a curtida agregada mostra “2 curtidas” com o
   contador do servidor. Evidência: captura e `GET /api/v1/notificacoes`.
3. **Marcar como lida**: clique em “Marcar como lida” em um item. Esperado: o
   selo desaparece, a mensagem “Notificação marcada como lida.” é anunciada
   (`role="status"`) e o contador do indicador diminui. Evidência: captura e `PATCH
   /api/v1/notificacoes/{id}/lida`.
4. **Marcar todas**: use “Marcar todas como lidas”. Esperado: nenhum item fica
   com selo, o botão some, a mensagem “Todas as notificações foram marcadas como
   lidas.” é anunciada e o indicador de Notificações anuncia “Notificações, nenhuma não lida”.
   Evidência: captura e `POST /api/v1/notificacoes/lidas`.
5. **Quadro inacessível**: remova C do projeto de A e entre como C. Esperado:
   a notificação daquele quadro não aparece, o contador cai para zero e abrir o
   quadro devolve `403`. Evidência: capturas e `GET /api/v1/boards/{id}`.
6. **Vazio**: use uma conta sem notificações. Esperado: “Tudo em dia” com o texto
   de apoio. Evidência: captura.
7. **Indisponibilidade**: pare o backend e recarregue. Esperado: alerta “Não foi
   possível carregar as notificações” com “Tentar novamente”. Evidência: captura.

### 4. Configurações

1. **Tema sem piscar**: em `/configuracoes`, escolha “Claro” e clique em “Salvar
   aparência”. Esperado: a página muda na hora, sem recarregar, com “Aparência
   salva.”. Recarregue com o cache desabilitado (DevTools → Network → Disable
   cache). Esperado: a resposta HTML já traz `<html … data-tema="light">` e o
   conteúdo já nasce claro, sem troca de paleta depois do primeiro desenho (sem
   flash). Repita com “Escuro”; em “Sistema”, mude a preferência do sistema
   operacional e recarregue. Evidência: captura do “Ver código-fonte” da resposta
   e gravação da recarga.
2. **Preferências de notificação**: desmarque “Interações” e salve; depois peça
   um comentário de B. Esperado: “Preferências de notificação salvas.”, o item
   não chega às Notificações de A, e o valor continua desmarcado depois do F5.
   Marque de novo e confirme que o próximo comentário notifica. Evidência:
   capturas e `PUT /api/v1/usuarios/me/preferencias`.
3. **Senha atual incorreta**: no cartão “Trocar senha”, informe a senha atual
   errada e uma nova senha com oito ou mais caracteres. Esperado: erro “Senha
   atual incorreta”, a sessão continua válida e o login antigo segue funcionando.
   Evidência: captura e `PUT /api/v1/usuarios/me/senha` com `400`.
4. **Troca válida**: repita com a senha atual correta. Esperado: mensagem com o
   aviso de que outras sessões continuam válidas, incluindo o Companion, até o
   token expirar. Evidência: captura e novo login.
5. **E-mail somente leitura**: confira o e-mail da conta no cartão “E-mail
   cadastrado”, sem edição, e o contato de suporte. Evidência: captura.
6. **Foco**: percorra a página só com `Tab`. Esperado: cartões de tema, caixas de
   notificação, botões e o link de suporte recebem foco visível; o cartão de tema
   escolhido mostra o anel de foco (`has-[:focus-visible]`). Evidência: captura
   com o foco visível.
7. **Indisponibilidade**: pare o backend e recarregue. Esperado: alerta “Não foi
   possível carregar suas Configurações”, com “Tentar novamente”, e as seções
   “Trocar senha” e “E-mail cadastrado” continuam utilizáveis. Evidência:
   captura.

## Evidências

- Capturas de tela de cada seção nos estados normal, vazio e indisponível.
- Aba Network com `GET /api/v1/dashboard`, `PATCH /api/v1/usuarios/me/perfil`,
  `GET /api/v1/notificacoes{,/contagem}`, `PUT /api/v1/usuarios/me/preferencias`,
  `GET /api/v1/companion/hours/resumo` e `GET /api/v1/companion/sessions`.
- HTML da primeira resposta com `data-tema` correto para o tema escolhido.
- Saídas de `curl` dos passos de quadro inacessível (403) e de senha (400).

## Lacunas conhecidas

- O Dashboard, as Notificações e a barra superior ainda usam cores fixas escuras
  (`#080a18`, `#11152b`, etc.). O tema é injetado no documento e vale para as
  páginas que usam os tokens (Configurações e Perfil), mas a paleta clara não
  alcança essas três superfícies. É um ajuste visual dos tickets de interface, e
  fica registrado aqui em vez de ser tratado no ticket de testes.

## Critério de aceite

Todos os passos acima passam — ressalvada a lacuna de tema registrada — e o
teste automatizado `uv run pytest tests/test_sprint5_e2e.py -q` continua verde,
assim como a suíte completa e as checagens de `ruff`.
