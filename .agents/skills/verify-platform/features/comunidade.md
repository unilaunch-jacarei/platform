# Comunidade

A Comunidade é o feed social autenticado: o usuário publica um texto, vê a publicação aparecer no topo do feed, curte, salva e filtra por tipo de publicação.

## Sub-features

- `comunidade-empty` mostra `Nada por aqui ainda` num banco sem publicações.
- `comunidade-publish` publica um texto e o insere no feed.
- `comunidade-like` curte uma publicação e reflete o estado.
- `comunidade-filter` filtra o feed por tipo pela navegação `Filtrar publicações por tipo`.

## How to get to it (user POV)

- Escolher `Comunidade` na navegação principal depois de autenticado.
- Abrir `http://127.0.0.1:5180/comunidade` direto pela barra de endereço.

## Driving it with drive.ts

Preconditions:

- `doctor.sh` responde `GO`.
- Sessão ativa, criada pela jornada de cadastro.
- O banco descartável ainda não tem publicações.

- **Feed vazio.** `drive.ts goto http://127.0.0.1:5180/comunidade`. O título `O que está acontecendo` aparece e o feed mostra `Nada por aqui ainda`.
- **Escrever a publicação.** `drive.ts fill '#post-content' 'Publicação de verificação <id>'`. O contador passa a mostrar o número de caracteres digitados.
- **Publicar.** `drive.ts click-text 'Publicar'`. A mensagem de erro não aparece e o compositor volta ao placeholder `No que você está trabalhando hoje?`.
- **Confirmar no feed.** `drive.ts wait-text 'Publicação de verificação <id>'`. O texto aparece dentro de `#feed-results` como card novo.
- **Confirmar persistência.** `drive.ts goto http://127.0.0.1:5180/comunidade` e `drive.ts snapshot <evidence>/comunidade/feed.json`. O snapshot mostra a publicação vinda do servidor, não do estado do compositor.
- **Curtir.** `drive.ts click '[aria-label^="Curtir"]'`. `drive.ts wait '[aria-label^="Descurtir"]'` confirma o novo estado, e um `snapshot` mostra a contagem incrementada.
- **Salvar.** `drive.ts click '[aria-label="Salvar publicação"]'`. O botão passa a mostrar `Salvo` e o `aria-label` vira `Remover dos salvos`.
- **Filtrar.** `drive.ts goto 'http://127.0.0.1:5180/comunidade?post_type=status'`. A navegação `Filtrar publicações por tipo` marca `Publicações` como ativa e o feed continua mostrando a publicação criada; em `?post_type=badge` aparece o estado vazio do filtro.

## Gotchas

- O botão `Publicar` fica desabilitado enquanto o texto está vazio; clicar antes de preencher não envia nada.
- O compositor só aparece com sessão: sem cookie, `/comunidade` redireciona para `/login` e o `#post-content` nunca existe.
- A publicação é assíncrona via `use:enhance`; sem `wait-text` o snapshot pode capturar o feed antigo.
- `Publicar` também é o texto do botão de comentário; use `click-text 'Publicar'` só com o compositor visível.
- Os botões de curtir e salvar do card usam `aria-label`; prefira o rótulo ao ícone.
