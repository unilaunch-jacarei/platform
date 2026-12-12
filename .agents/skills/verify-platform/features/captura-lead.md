# Captura de lead

A página `Fale com a UniLaunch` recebe contato comercial de quem ainda não tem conta e confirma o recebimento na própria página, sem exigir login.

## Sub-features

- `lead-open` abre `/captura-lead` publicamente.
- `lead-consent` não envia enquanto o aceite de privacidade não estiver marcado.
- `lead-submit` grava o lead e mostra `Mensagem recebida`.
- `lead-origin` aceita o parâmetro `o` de origem sem quebrar o formulário.

## How to get to it (user POV)

- Abrir `http://127.0.0.1:5180/captura-lead` pela barra de endereço, sem sessão.
- Abrir `http://127.0.0.1:5180/captura-lead?o=verificacao` para simular uma origem de campanha.

## Driving it with drive.ts

Preconditions:

- `doctor.sh` responde `GO`.
- Nenhuma sessão ativa (o formulário é público e não depende dela).

- **Abrir a página.** `drive.ts goto http://127.0.0.1:5180/captura-lead`. O título da aba é `Fale com a UniLaunch` e o formulário mostra `Conte sobre você` com `Leva menos de dois minutos.`
- **Enviar sem o aceite.** Preencha os campos obrigatórios, deixe o aceite desmarcado e escolha `Enviar para análise`. O navegador barra o envio: `drive.ts eval "document.querySelector('#privacy_consent').validationMessage"` retorna uma mensagem não vazia, nenhuma requisição `POST /captura-lead` aparece no log do frontend e `Mensagem recebida` não surge.
- **Preencher.** `drive.ts fill '#full_name' 'Verificação Plataforma'`, `drive.ts fill '#email' 'lead+<id>@example.com'`, `drive.ts fill '#company_name' 'Empresa de Verificação'`, `drive.ts fill '#message' 'Precisamos de um sistema de gestão para o projeto social.'`. Cada comando imprime `preenchido #<campo>`.
- **Aceitar a privacidade.** `drive.ts click '#privacy_consent'`. O checkbox fica marcado e a `validationMessage` fica vazia.
- **Enviar.** `drive.ts click-text 'Enviar para análise'`. `drive.ts wait-text 'Mensagem recebida'` confirma a troca do formulário pelo estado de sucesso, que também mostra `Obrigado pelo interesse. Nossa equipe entrará em contato em breve.`
- **Prova.** `drive.ts snapshot <evidence>/captura-lead/success.json` e `drive.ts shot <evidence>/captura-lead/success.png`. O `snapshot` contém `Mensagem recebida` e não contém `Conte sobre você`.
- **Origem de campanha.** `drive.ts goto 'http://127.0.0.1:5180/captura-lead?o=verificacao'`. O formulário volta a aparecer normalmente; a origem não altera a tela.

## Gotchas

- O aceite de privacidade é obrigatório e não é um campo de texto: use o `#privacy_consent` e confirme o estado marcado.
- Os campos obrigatórios usam `required` do HTML, então um envio vazio nunca chega ao servidor: o navegador barra e mostra a mensagem nativa, que o Chromium entrega em inglês. A validação de servidor só é alcançável sem JavaScript.
- O sucesso substitui o formulário inteiro; procurar `#full_name` depois do envio falha de propósito.
- A página registra a origem com um POST de `views` que pode falhar sem bloquear o formulário; um aviso no log do backend não invalida a prova.
- Não existe confirmação por e-mail neste ambiente: o SMTP de dev é um exemplo e não envia nada.
