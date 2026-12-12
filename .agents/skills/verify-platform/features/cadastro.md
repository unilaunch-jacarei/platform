# Cadastro

O cadastro cria uma conta pelo formulário público e entra direto na sessão: quem se cadastra aterrissa na home já autenticado, e um e-mail repetido é recusado com mensagem clara.

## Sub-features

- `cadastro-open` abre o formulário em `/cadastro`, também alcançável pelo link `Criar nova conta` em `/login`.
- `cadastro-create` cria a conta e autentica na mesma navegação.
- `cadastro-duplicate` recusa um e-mail já cadastrado e preserva o que foi digitado.
- `cadastro-mismatch` recusa senhas diferentes.

## How to get to it (user POV)

- Abrir `http://127.0.0.1:5180/cadastro`.
- Em `/login`, escolher o link `Criar nova conta`.

## Driving it with drive.ts

Preconditions:

- `doctor.sh` responde `GO`.
- O e-mail `verify+<id>@example.com` ainda não existe no banco descartável.

- **Abrir o formulário.** `drive.ts goto http://127.0.0.1:5180/cadastro`. A página mostra o título `Crie sua conta` e os campos `Nome Completo`, `E-mail`, `Senha`, `Confirmar Senha`.
- **Preencher.** `drive.ts fill '#nome' 'Verificação Plataforma'`, `drive.ts fill '#email' 'verify+<id>@example.com'`, `drive.ts fill '#password' 'senha-de-verificacao-123'`, `drive.ts fill '#passwordConfirmation' 'senha-de-verificacao-123'`. Cada comando imprime `preenchido #<campo>`.
- **Enviar.** `drive.ts click-text 'Criar conta'`. A URL vira `http://127.0.0.1:5180/` e a home de uma conta nova mostra o título `Nenhum quadro por aqui`.
- **Confirmar a sessão.** `drive.ts snapshot <evidence>/cadastro/home.json` e `drive.ts shot <evidence>/cadastro/home.png`. O snapshot contém `Nenhum quadro por aqui` e o botão `Sair da conta`, que só existe autenticado.
- **E-mail repetido.** `drive.ts goto http://127.0.0.1:5180/logout`, depois `drive.ts goto http://127.0.0.1:5180/cadastro`, repita o preenchimento com o mesmo e-mail e `drive.ts click-text 'Criar conta'`. Aparece a mensagem `Este e-mail já está cadastrado.` e o campo `E-mail` mantém o valor.
- **Senhas diferentes.** Repita o preenchimento com um e-mail novo e `#passwordConfirmation` diferente. Aparece `Revise os dados informados.` e o campo `Confirmar Senha` mostra `As senhas não conferem.`

## Gotchas

- O envio usa `use:enhance`; o `drive.ts` preenche com eventos `input` e `change`, que é o que o `bind:value` escuta. Escrever direto no DOM sem esses eventos deixa o formulário vazio para o servidor.
- O cadastro bem-sucedido redireciona para `/`, não para `/login`; esperar o formulário de login invalida a prova.
- A home exige token: se a URL final for `/login`, a sessão não foi criada e a prova falhou, mesmo que a conta exista no banco.
- A senha mínima é 8 caracteres e o `minlength` do HTML não bloqueia o envio via `fill`; use sempre a mesma senha de 8+.
