# Glossário

Termos canônicos da plataforma. Use estas palavras em código, testes, issues e documentação.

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

Usuário exibido ao lado de uma **Publicação**, **Comentário** ou **Resposta**. No feed, o **Autor** é exposto apenas com identificador, **Nome** e e-mail.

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

Divisão de um **Quadro** que representa um estado do fluxo de trabalho, como A Fazer, Em andamento, Em review ou Concluído.

_Avoid_: column, lista, status.

## Tarefa

Unidade de trabalho de um **Quadro**, com título, descrição, responsável, prioridade, prazo e **Coluna**.

_Avoid_: task, card, cartão, issue.

## Cartão

Representação visual de uma **Tarefa** no **Quadro**.

_Avoid_: card.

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
