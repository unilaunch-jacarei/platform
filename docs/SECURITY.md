# Segurança

## Zero-Trust interno

O backend Python/FastAPI é um Resource Server em rede privada. Ele não deve ser exposto diretamente à internet ou ao navegador. O único consumidor autorizado é o servidor SvelteKit (BFF).

## Autenticação interna

O SvelteKit autentica no backend com JWT Bearer:

```text
Authorization: Bearer <access_token>
```

O token é emitido por `POST /api/v1/auth/jwt/login` (fastapi-users) e armazenado pelo BFF em cookie `HttpOnly`. O navegador nunca recebe o token nem chama o backend diretamente.

### Assinatura do IP do cliente

Para o rate limit usar o IP real atrás do proxy, o BFF envia:

```text
X-Client-IP
X-Client-IP-Signature
```

A assinatura é `HMAC-SHA256(INTERNAL_SECRET, client_ip)`. O backend ([`backend/infra/limiter.py`](../backend/src/backend/infra/limiter.py)) só aceita o IP encaminhado quando ele é um IP válido e a assinatura confere em tempo constante; caso contrário, usa o IP da conexão.

## Senhas

Senhas são armazenadas apenas como hash Argon2id (via fastapi-users/pwdlib). O valor puro nunca é logado, retornado ou salvo no banco. A troca de senha usa `PUT /api/v1/usuarios/me/senha`, exige a senha atual, recusa nova senha com menos de 8 caracteres ou igual à atual e não altera permissões.

A própria conta só altera nome e dados do Perfil por `PATCH /api/v1/usuarios/me/perfil` ou `PATCH /api/v1/usuarios/me`. Essas rotas recusam `email` e `password` com `422`; o e-mail é somente leitura e a senha só muda pela rota dedicada. Editar outra conta, incluindo e-mail e senha, continua restrito a superusuário em `PATCH /api/v1/usuarios/{id}`.

## Sessões

- JWT com validade de 7 dias (`JWT_LIFETIME_SECONDS`), emitido pelo backend.
- Cookie `session_token` `HttpOnly` e `SameSite=Lax`.
- Cookie `Secure` fora do ambiente de desenvolvimento.
- Logout remove o cookie no BFF e chama `POST /api/v1/auth/jwt/logout`.
- O backend não mantém sessão em banco; a validade é a do JWT.
- Trocar a senha não invalida tokens já emitidos: a sessão atual e as outras, inclusive a do Companion, seguem válidas até expirarem.

## SSR e segredos

O segredo interno usa `$env/dynamic/private` e só é acessado por módulos server-side do SvelteKit. As actions `+page.server.ts` processam login e cadastro no servidor. O browser não recebe `INTERNAL_SECRET` nem chama o backend diretamente.

## Rate limit

Limites aplicados hoje (SlowAPI):

- `POST /api/v1/public/leads/views`: 30/minuto
- `POST /api/v1/public/leads`: 5/hora
- `POST /api/v1/public/leads/students`: 5/hora
- `GET /api/v1/public/leads/catalog/*`: 60/minuto
- `POST /api/v1/companion/sessions/{id}/screenshots`: 12/minuto
- `POST /api/v1/posts`: 5/minuto
- `DELETE /api/v1/posts/{id}`: 20/minuto
- `POST/DELETE /api/v1/posts/{id}/like`: 30/minuto
- `POST/DELETE /api/v1/posts/{id}/bookmark`: 30/minuto
- `POST /api/v1/posts/{id}/comments`: 20/minuto
- `POST /api/v1/posts/{id}/comments/{comment_id}/reply`: 20/minuto
- `POST/DELETE /api/v1/comments/{id}/like`: 30/minuto
- `POST/DELETE /api/v1/boards/tasks/{task_id}/comments`: 20/minuto por conta
- `PATCH /api/v1/boards/tasks/{task_id}/comments/{comment_id}`: 20/minuto por conta
- `POST /api/v1/markdown/preview`: 300/minuto por conta
- `PUT /api/v1/usuarios/me/senha`: 5/minuto por conta
- `POST /api/v1/usuarios/me/imagem`: 10/minuto por IP
- Limite global padrão: 120/minuto por IP

As cotas do feed e da conversa de tarefa usam o `sub` do JWT (por conta); sem JWT válido, caem no IP assinado do cliente. O limite global do SlowAPI não alcança as rotas registradas via `include_router` no FastAPI atual, então login e cadastro ainda não têm limite dedicado. Em múltiplas réplicas o storage compartilhado deve usar Redis (`RATE_LIMIT_STORAGE_URI`).

## Imagens de perfil

- O upload exige JWT e aceita apenas JPEG, PNG ou WebP de até 2 MB.
- O servidor abre a imagem com Pillow e ignora `Content-Type` e nome do arquivo; formatos desconhecidos, arquivos corrompidos e dimensões fora do limite são recusados com mensagem clara.
- O recorte é quadrado; o cliente envia o enquadramento escolhido pela pessoa e o servidor recorta de novo a partir do centro. As variantes WebP (64, 128 e 512 px) ficam em `PROFILE_IMAGE_DIR`, fora da árvore pública, sob uma versão UUID gerada pelo servidor.
- A entrega passa pelo BFF autenticado, com `Cache-Control: private, max-age=31536000, immutable`, ETag e `X-Content-Type-Options: nosniff`. O ETag muda a cada troca de foto.
- A variante é endereçada pela versão UUID já publicada na identidade do **Autor**; a rota não recebe identificador de conta e responde 404 para versão desconhecida ou malformada. A versão só chega a quem vê a **Publicação**, o **Comentário** ou a **Resposta**.
- O BFF encaminha a requisição com o IP assinado do cliente e o limite de upload é de 10/minuto por IP.

## Markdown

- A descrição da Tarefa e a prévia de edição são renderizadas no servidor por [`backend/markdown.py`](../backend/src/backend/markdown.py): markdown-it-py com `html=False` e imagens desabilitadas, e nh3 com lista fechada de tags (`p`, `br`, `strong`, `em`, `ul`, `ol`, `li`, `code`, `pre`, `blockquote`, `a`, `hr`).
- Em links sobram apenas `href` e `title`, restritos a `http`, `https` e `mailto`, sempre com `rel="nofollow noopener noreferrer"`. Scripts, imagens embutidas e HTML cru viram texto na tela.
- O cliente só insere HTML vindo de `description_html` ou de `POST /api/v1/markdown/preview`; não existe parser de markdown no navegador.
- A descrição aceita até 20.000 caracteres e valores acima são recusados com `422`.

## Platform Companion (cliente desktop)

### Modelo de confiança

O Companion é um cliente nativo em Rust/Tauri. Ele **não** acessa o FastAPI diretamente: usa o BFF público em `/api/companion/...`, que valida o caminho contra uma allowlist e encaminha o Bearer ao backend. Assim o FastAPI continua sem exposição à internet.

O processo Rust é o único que conhece o JWT. O WebView recebe somente dados de negócio via IPC (`invoke`); o token nunca é enviado ao renderer. Requisições HTTP no renderer estão bloqueadas pela CSP e não há `fetch` no código da UI.

### Armazenamento do token

- O token é gravado no cofre do sistema operacional via crate `keyring` (Keychain, Credential Manager ou Secret Service/KWallet).
- Se o cofre não estiver disponível, o login continua, mas a sessão fica apenas em memória e a interface avisa.
- Logout remove o token do cofre e encerra a sessão de trabalho, se houver.
- Trocar o endereço do servidor exige logout, para impedir que o token seja enviado a outra origem.

### Transporte

- Fora de `localhost`, o Companion exige HTTPS; `http` é aceito apenas para loopback.
- URLs com usuário/senha embutidos, caminhos, query ou fragmento são rejeitadas.
- O BFF adiciona ao backend a assinatura `X-Client-IP` do cliente, quando `INTERNAL_SECRET` está configurado, preservando o rate limit por IP real.

### Capturas de tela

- Só são coletadas durante uma sessão de trabalho ativa, após consentimento explícito na tela de início.
- A captura é feita em memória, reduzida para até 1280px e codificada em JPEG; nenhum arquivo é gravado no computador do desenvolvedor.
- O servidor valida magic bytes (JPEG/PNG), dimensões e tamanho máximo (`SCREENSHOT_MAX_BYTES`, padrão 8 MB), ignorando `Content-Type` e nome de arquivo do cliente.
- Os arquivos são gravados fora da árvore pública do frontend, com nome UUID gerado pelo servidor e criptografia **AES-256-GCM** (`SCREENSHOT_ENCRYPTION_KEY`, 32 bytes em base64). A chave é obrigatória e não pode ser a de desenvolvimento em staging/produção.
- O endpoint de conteúdo exige JWT e papel `viewer` ou superior no quadro; responde com `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff` e `Content-Disposition: inline`.
- O upload é idempotente por `client_capture_id` e limitado a 12 uploads/minuto por IP.
- Sessões sem heartbeat por 5 minutos são fechadas no último sinal de vida; não há extensão de horas por inatividade.

### Consentimento e LGPD

O Companion exibe a política de captura antes de iniciar e mantém o indicador “Captura ativa” durante o trabalho. O cliente do projeto só vê evidências do próprio quadro. A operação deve definir prazo de retenção e procedimento de exclusão antes de uso em produção.

### Rotação da chave de capturas

`SCREENSHOT_ENCRYPTION_KEY` deve ser gerada com `openssl rand -base64 32` e armazenada como segredo do deploy. A rotação exige reencriptar os arquivos existentes; sem isso, capturas antigas ficam ilegíveis. Faça backup do volume `screenshots` junto com a chave.
