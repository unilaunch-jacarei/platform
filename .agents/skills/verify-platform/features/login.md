# Login e logout

O login autentica uma conta existente e devolve o usuário para a rota pedida; o logout encerra a sessão e manda de volta para o formulário de entrada.

## Sub-features

- `login-success` autentica e aterrissa em `/`.
- `login-invalid` recusa credenciais erradas sem vazar qual campo falhou.
- `login-next` respeita o `next` interno ao voltar de uma rota protegida.
- `logout` encerra a sessão e bloqueia a volta para `/`.

## How to get to it (user POV)

- Abrir `http://127.0.0.1:5180/login` e escolher `Entrar →`.
- Visitar `/` sem sessão: o app redireciona para `/login?next=/`.
- Escolher o avatar `Sair da conta` no topo, autenticado.

## Driving it with drive.ts

Preconditions:

- `doctor.sh` responde `GO`.
- Existe uma conta criada pela jornada de cadastro nesta execução, com e-mail e senha conhecidos.

- **Rota protegida sem sessão.** `drive.ts goto http://127.0.0.1:5180/`. A URL vira `http://127.0.0.1:5180/login?next=%2F` e aparece `Bem-vindo de volta`.
- **Credencial errada.** `drive.ts fill '#email' 'verify+<id>@example.com'`, `drive.ts fill '#password' 'senha-errada'` e `drive.ts click-text 'Entrar →'`. A mensagem `E-mail ou senha inválidos.` aparece e a URL continua em `/login`.
- **Login correto.** `drive.ts fill '#password' 'senha-de-verificacao-123'` e `drive.ts click-text 'Entrar →'`. A URL vira `http://127.0.0.1:5180/` e a home mostra `Nenhum quadro por aqui` ou o quadro da conta.
- **Sessão lembrada.** `drive.ts snapshot <evidence>/login/home.json`. O snapshot contém `Sair da conta` e o título da home.
- **Logout.** `drive.ts click '[aria-label="Sair da conta"]'` (não existe um `#logout` para clicar). A URL vira `http://127.0.0.1:5180/login` e o formulário de entrada aparece.
- **Sessão encerrada de verdade.** `drive.ts goto http://127.0.0.1:5180/`. A URL volta para `/login?next=%2F`; sem essa segunda visão, o logout não está provado.

## Gotchas

- `Sair da conta` é o `aria-label` do botão; o texto do botão é a inicial do nome (`L`), então `click-text` com o rótulo falha.
- `/logout` aceita `GET` e `POST` e sempre redireciona para `/login`; use `goto` para provar o caminho do avatar, que é `POST` via formulário.
- O `next` só aceita destino interno. Um `next` externo volta para `/`, e isso não é falha.
- O cookie de sessão dura uma semana com `remember`; apagar cookie no meio da execução só é legítimo no passo de logout.
