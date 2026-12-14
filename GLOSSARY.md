# Glossário

Termos canônicos da plataforma. Use estas palavras em código, testes, issues e documentação.

## Área

Classificação única e opcional da **Tarefa** que referencia o catálogo de áreas de interesse existente (Backend, Frontend, DevOps e cloud, Produto, UX e UI). Uma **Tarefa** tem no máximo uma **Área**; o catálogo não é duplicado no domínio de Boards.

_Avoid_: categoria, tag de área, taxonomia paralela.

## Tecnologia

Item do catálogo próprio de tecnologias com identificador estável, nome normalizado único e status (pendente, aprovada, mesclada). Uma **Tarefa** referencia **Tecnologias** por uma relação N:N, com no máximo 10 por tarefa, para classificar o trabalho e embasar conquistas futuras por tecnologia.

_Avoid_: stack, ferramenta, tecnologia como texto livre.

## Comunidade

Área social da plataforma onde os membros publicam texto, comentam e respondem.

_Avoid_: feed social, mural.

## Publicação

Conteúdo do feed da Comunidade. Pode ser escrita por um usuário ou registrada automaticamente pela plataforma. Uma publicação tem um único **Autor** exibido.

_Avoid_: post, publicação própria.

## Publicação automática

Publicação gerada pela plataforma a partir de uma atividade (tarefa concluída, badge conquistada, atualização de projeto ou validação de horas). Tem `author_type` igual a `system` e nunca é **minha publicação**, mesmo quando o **Sujeito da atividade** é o usuário autenticado.

_Avoid_: post do sistema, publicação do sistema, atividade automática.

## Comentário

Conteúdo textual em resposta a uma **Publicação**, seja de topo ou uma **Resposta**. Tem um **Autor**; o **Comentário** de topo pode receber **Respostas**. Para a conversa em uma **Tarefa**, use **Comentário de tarefa**.

_Avoid_: comentário de primeiro nível, comentário raiz, reply.

## Resposta

**Comentário** de primeiro nível vinculado a um **Comentário** de topo. No MVP, uma **Resposta** não recebe outras respostas. Para a conversa em uma **Tarefa**, use **Resposta de tarefa**.

_Avoid_: reply, resposta aninhada, subcomentário.

## Autor

Usuário exibido ao lado de uma **Publicação**, **Comentário** ou **Resposta**. No feed, o **Autor** é exposto apenas com identificador, **Nome**, e-mail e a versão da **imagem de perfil**; nenhum outro dado da conta.

_Avoid_: usuário do post, dono do conteúdo, autor do texto.

## Nome

Identificação principal do **Autor** na interface. É exibido aparado; quando vazio, o e-mail assume como fallback público. Quando ambos estão vazios, a identidade exibida é "Pessoa da comunidade".

_Avoid_: username, apelido, display name.

## imagem de perfil

Foto enviada pela pessoa ou, na ausência dela, a inicial derivada do **Nome** ou do e-mail. É decorativa para leitores de tela quando o **Nome** já está visível. Quando não há foto, **Nome** nem e-mail, a inicial é "?".

_Avoid_: avatar, foto de perfil, foto.

## minha publicação

**Publicação** escrita pelo usuário autenticado, com `author_type` igual a `user` e `user_id` igual ao da sessão. Recebe o selo "Você" ao lado do **Nome**.

_Avoid_: publicação própria, meu post, publicação do usuário.

## Sujeito da atividade

Usuário a quem uma **Publicação automática** se refere. Não é o autor do texto: é o sujeito do evento registrado pela plataforma.

_Avoid_: autor da atividade, dono do evento.

## selo "Você"

Texto visível e acessível exibido ao lado do **Nome** em **minha publicação**, **Comentário** próprio ou **Resposta** própria. Nunca substitui o **Nome** e nunca aparece em **Publicação automática**.

_Avoid_: badge "Você", etiqueta "Você", marcador "Você".

## usuário autenticado

A pessoa da sessão atual. É a referência para calcular `is_own`; seus dados chegam ao card como identidade do item otimista. Não confundir com o papel de quadro `viewer`, que descreve permissão de leitura em outro domínio.

_Avoid_: viewer, usuário logado, usuário atual.

## is_own

Booleano calculado pelo servidor a partir da sessão. É `true` apenas quando o conteúdo é do usuário autenticado. Em **Publicação**, exige `author_type` igual a `user` e o mesmo `user_id`; em **Comentário** e **Resposta**, exige o mesmo autor. Ausência ou valor inválido no cliente é normalizado para `false`.

_Avoid_: próprio, mine, is_mine, é_meu.

## Quadro

Área de trabalho com **Colunas** e **Tarefas**. É o que a interface chama de Projeto.

_Avoid_: board, projeto (na documentação de domínio).

## Coluna

Divisão de um **Quadro** que representa um estado do fluxo de trabalho, com um dos sete status das **Colunas do fluxo**.

_Avoid_: column, lista, status.

## Colunas do fluxo

As sete **Colunas** que todo **Quadro** tem, nesta ordem: **Backlog** (`backlog`), **Em refinamento** (`refinement`), **A Fazer** (`todo`), **Em andamento** (`in_progress`), **Pronto pra testes** (`ready_for_testing`), **Em teste** (`testing`) e **Concluído** (`done`). **Concluído** é a única coluna que conta como conclusão, e **Em andamento** é a única que representa trabalho em andamento no Dashboard, no Companion e nas Notificações.

_Avoid_: etapas, estágios, colunas padrão, funil.

## Tarefa

Unidade de trabalho de um **Quadro**, com título, descrição, responsável, prioridade, prazo e **Coluna**.

_Avoid_: task, card, cartão, issue.

## Cartão

Representação visual de uma **Tarefa** no **Quadro**.

_Avoid_: card.

## última movimentação

Instante em que a **Tarefa** entrou na **Coluna** atual. É definido na criação e atualizado somente quando a **Tarefa** muda de **Coluna**; edições de título, descrição, responsável, prioridade ou prazo não o alteram. Aparece no **Cartão** e no drawer da **Tarefa**.

_Avoid_: data de atualização, data de modificação.

## Atividade da tarefa

Registro cronológico das mudanças de uma **Tarefa** e dos seus **Comentários de tarefa**, com ator e instante.

_Avoid_: histórico, timeline, log.

## Comentário de tarefa

Conteúdo textual em uma **Tarefa**, em markdown, que pode receber uma **Resposta de tarefa**. É distinto do **Comentário** de uma **Publicação**.

_Avoid_: comentário de card, comentário do cartão.

## Resposta de tarefa

**Comentário de tarefa** de primeiro nível vinculado a um **Comentário de tarefa** de topo.

_Avoid_: reply, resposta aninhada, subcomentário de tarefa.

## Menção

Referência explícita a um membro do **Quadro** dentro de um **Comentário de tarefa** ou **Resposta de tarefa**, que gera uma **Notificação** para a pessoa mencionada.

_Avoid_: tag, arroba, marcação.

## Agente

Cliente externo que opera as **Ferramentas do agente** em nome de uma pessoa. O modelo de IA pertence ao **Agente**; a plataforma não hospeda modelo.

_Avoid_: bot, assistente, IA da plataforma.

## Token de agente

Credencial de longa duração que autoriza um **Agente** a agir em nome de uma pessoa, com escopos de leitura e escrita.

_Avoid_: API key, chave de API.

## Ferramenta do agente

Operação da plataforma exposta a um **Agente**, como listar, criar, editar, mover, atribuir ou comentar uma **Tarefa**.

_Avoid_: tool, comando.

## via agente

Rótulo exibido na **Atividade da tarefa** e nos **Comentários de tarefa** criados por **Ferramenta do agente**, para indicar a origem da ação.

_Avoid_: via IA, feito por bot, automático.
## Dashboard

Página que reúne, para o **usuário autenticado**, os **indicadores**, a atividade semanal, as atividades recentes e as últimas conquistas. É um read model: o servidor agrega Boards, Companion, Badges e Comunidade a cada leitura, sem tabela própria, sem escrita e sem cache. Fica em `/dashboard`; o Kanban continua na raiz.

_Avoid_: home, painel inicial, tela inicial, dashboard de equipe.

## indicador

Número agregado exibido no **Dashboard**: horas da semana e totais, **projetos ativos** e **projetos concluídos**, tarefas concluídas, conquistas e progresso médio. É calculado no servidor a partir dos dados do **usuário autenticado**; o cliente apenas formata segundos, percentuais e datas.

_Avoid_: métrica, KPI, estatística, cartão.

## projeto ativo

Quadro acessível ao **usuário autenticado** que não está concluído. Quadro sem tarefas conta como **projeto ativo**.

_Avoid_: projeto em andamento, board ativo, projeto aberto.

## projeto concluído

Quadro acessível ao **usuário autenticado** com pelo menos uma tarefa e todas as tarefas em coluna com status `done`. Quadro sem tarefas nunca é **projeto concluído**.

_Avoid_: projeto finalizado, projeto fechado, board concluído.

## Configuração

Página `/configuracoes` onde o membro ajusta aparência, notificações, segurança e dados da própria conta. Reúne a **preferência** de **tema** e de notificações, a troca de senha e o e-mail somente leitura. Não é o Perfil.

_Avoid_: ajustes, settings, opções, preferências (para a página).

## preferência

Escolha persistida por conta que muda o comportamento da plataforma, guardada na linha única de `usuario_preferencias`. A ausência de linha significa preferências padrão: **tema** escuro e os três grupos de notificação ligados. Só o próprio usuário lê e altera as suas.

_Avoid_: opção, configuração individual, settings.

## tema

Aparência visual escolhida em **Configuração**: `light`, `dark` ou `system`. O servidor aplica o **tema** antes do primeiro desenho; `system` segue a preferência do dispositivo sem forçar paleta.

_Avoid_: modo escuro, dark mode, color scheme, aparência.

## Perfil

Área do usuário autenticado que reúne a identidade exibida, os **dados acadêmicos** e, ao longo da Sprint 5, as horas trabalhadas e as conquistas. Existe somente para a própria pessoa: a rota de leitura não recebe identificador de usuário e não há Perfil de terceiros.

_Avoid_: conta, meu perfil, página do usuário.

## dados acadêmicos

Curso do catálogo aprovado, semestre entre 1 e 12 e bio de até 500 caracteres, todos opcionais na conta. Aparecem apenas no **Perfil** do próprio usuário autenticado e são editáveis somente por ele.

_Avoid_: dados escolares, formação, currículo.

## histórico de horas

Lista paginada, restrita ao **usuário autenticado**, das sessões de trabalho **encerradas** do Companion, com início, fim, duração, tarefa e projeto. O recorte opcional por período usa o fuso `America/Sao_Paulo` e considera o fim da sessão; sessões abertas ficam fora do histórico e do resumo, e a sessão ativa continua disponível pelo contrato próprio.

_Avoid_: histórico de sessões, relatório de horas, timesheet, extrato de horas.

## Notificação

Item persistido na lista de um **destinatário** quando um evento relevante acontece com ele. Tem tipo (`badge`, `comment`, `reply`, `like`, `task_assigned` ou `task_completed`), instante, estado de leitura, **autor da ação** quando houver, contagem de eventos agregados e referências ao evento, ao quadro e à publicação de origem.

_Avoid_: alerta, aviso, sino, notification.

## destinatário

**usuário autenticado** dono da lista de **Notificações** e a única pessoa que pode lê-la, contá-la ou marcá-la como lida. Não é o **autor da ação**.

_Avoid_: dono da notificação, usuário notificado, receptor.

## autor da ação

Usuário que produziu o evento registrado em uma **Notificação**. Pode faltar quando a conta dele é apagada; não é o **destinatário** nem o **Autor** exibido em uma **Publicação**, **Comentário** ou **Resposta**.

_Avoid_: ator, responsável pelo evento, quem curtiu.
