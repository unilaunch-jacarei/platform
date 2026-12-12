# Conquistas

Conquistas mostra a jornada do usuário em badges: a coleção já conquistada com certificado verificável e os próximos marcos com barra de progresso.

## Sub-features

- `conquistas-open` abre `/conquistas` pelo menu `Conquistas`.
- `conquistas-empty` mostra `Sua coleção começa aqui` para uma conta sem badge.
- `conquistas-available` lista `Conquistas disponíveis` com progresso por marco.
- `conquistas-unauthenticated` manda para `/login` quem não tem sessão.

## How to get to it (user POV)

- Escolher `Conquistas` na navegação principal depois de autenticado.
- Abrir `http://127.0.0.1:5180/conquistas` direto pela barra de endereço.

## Driving it with drive.ts

Preconditions:

- `doctor.sh` responde `GO`.
- Sessão ativa, criada pela jornada de cadastro, numa conta sem horas trabalhadas.

- **Abrir pela navegação.** `drive.ts goto http://127.0.0.1:5180/` e `drive.ts click-text 'Conquistas'`. A URL vira `http://127.0.0.1:5180/conquistas`, o título da página é `Conquistas` e o `eyebrow` mostra `Sua jornada`.
- **Coleção vazia.** `drive.ts wait-text 'Sua coleção começa aqui'`. A seção `Badges conquistadas` mostra `0 de 0` e o estado `Sua coleção começa aqui`, com `Avance nos requisitos abaixo para conquistar sua primeira badge.`
- **Marcos disponíveis.** `drive.ts text 'body'`. A seção `Conquistas disponíveis` aparece; num banco descartável sem badge cadastrada ela mostra `Ainda não há conquistas disponíveis.`
- **Prova visual.** `drive.ts snapshot <evidence>/conquistas/overview.json` e `drive.ts shot <evidence>/conquistas/overview.png`. Os dois artefatos mostram o título `Conquistas` e o estado da coleção.
- **Sem sessão.** `drive.ts goto http://127.0.0.1:5180/logout`, depois `drive.ts goto http://127.0.0.1:5180/conquistas`. A URL vira `/login?next=%2Fconquistas` e `Conquistas` não renderiza.

## Gotchas

- A conta precisa de sessão; `/conquistas` sempre redireciona para `/login` sem cookie.
- A coleção vazia é o estado esperado numa conta nova. Não crie badge por API para "melhorar" a prova; uma badge conquistada é outra jornada.
- O certificado só abre em badge conquistada, então `Fechar certificado` não existe no estado vazio.
- A seção usa `aria-labelledby`; prefira o texto de `body` a seletores de seção frágeis.
