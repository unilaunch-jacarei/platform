# Glossário

Termos canônicos da plataforma. Use estas palavras em código, testes, issues e documentação.

## Comunidade

Área social da plataforma onde os membros publicam texto, comentam e respondem.

## Publicação

Conteúdo do feed da Comunidade. Pode ser escrita por um usuário ou registrada automaticamente pela plataforma. Uma publicação tem um único **Autor** exibido.

## Publicação automática

Publicação gerada pela plataforma a partir de uma atividade (tarefa concluída, badge conquistada, atualização de projeto ou validação de horas). Tem `author_type` igual a `system` e nunca é **minha publicação**, mesmo quando o **Sujeito da atividade** é o usuário autenticado.

## Comentário

Resposta de topo a uma **Publicação**. Tem um **Autor** e pode receber **Respostas**.

## Resposta

Comentário de primeiro nível vinculado a um **Comentário** de topo. No MVP, uma **Resposta** não recebe outras respostas.

## Autor

Usuário exibido ao lado de uma **Publicação**, **Comentário** ou **Resposta**. No feed, o **Autor** é exposto apenas com identificador, **Nome** e e-mail.

## Nome

Identificação principal do **Autor** na interface. É exibido aparado; quando vazio, o e-mail assume como fallback público. Quando ambos estão vazios, a identidade exibida é "Pessoa da comunidade".

## imagem de perfil

Inicial derivada do **Nome** ou, na ausência dele, do e-mail do **Autor**. É decorativa para leitores de tela porque o **Nome** já está visível. Quando não há **Nome** nem e-mail, a inicial é "?".

## minha publicação

**Publicação** escrita pelo usuário autenticado, com `author_type` igual a `user` e `user_id` igual ao da sessão. Recebe o selo "Você" ao lado do **Nome**.

## Sujeito da atividade

Usuário a quem uma **Publicação automática** se refere. Não é o autor do texto: é o sujeito do evento registrado pela plataforma.

## selo "Você"

Texto visível e acessível exibido ao lado do **Nome** em **minha publicação**, **Comentário** próprio ou **Resposta** própria. Nunca substitui o **Nome** e nunca aparece em **Publicação automática**.

## is_own

Booleano calculado pelo servidor a partir da sessão. É `true` apenas quando o conteúdo é do usuário autenticado. Em **Publicação**, exige `author_type` igual a `user` e o mesmo `user_id`; em **Comentário** e **Resposta**, exige o mesmo autor. Ausência ou valor inválido no cliente é normalizado para `false`.
