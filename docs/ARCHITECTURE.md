# Arquitetura

O SvelteKit funciona como **BFF (Backend-For-Frontend)**: o navegador conversa exclusivamente com o SvelteKit, e o SvelteKit faz requisições *server-to-server* autenticadas para o **FastAPI Backend**.

---

## Estrutura do Projeto

```text
package.json                     # Workspace Bun (frontend, companion, packages/*)
bun.lock

packages/ui/                     # UI compartilhada entre web e Companion
├── src/BrandIcon.svelte         # Ícone de marca usado nos dois apps
├── src/unilaunch-app-icon.svg
└── src/styles/                  # Tokens visuais (themes, typography, radius, shadow)

backend/
├── src/
│   ├── backend/
│   │   ├── domains/
│   │   │   ├── usuarios/        # Modelos ORM, schemas Pydantic, manager e rotas
│   │   │   ├── boards/          # Kanban, colunas, tarefas, responsáveis e auditoria
│   │   │   ├── companion/       # Sessões por tarefa, capturas e painel do cliente
│   │   │   ├── ponto/           # Ponto legado (contabilização migrou para o Companion)
│   │   │   ├── badges/          # Catálogo de conquistas e concessões aos usuários
│   │   │   ├── social/          # Feed, publicações, comentários, curtidas e salvamentos
│   │   │   ├── dashboard/       # Read model dos indicadores do Dashboard
│   │   │   ├── configuracoes/   # Preferências por usuário (tema e notificações)
│   │   │   ├── notificacoes/    # Lista por destinatário, idempotente por evento
│   │   │   └── leads/           # Captação e catálogos de leads
│   │   ├── infra/               # Rate limiter (SlowAPI), e-mail e métricas
│   │   ├── config.py            # Pydantic Settings e validações de produção
│   │   ├── database.py          # SQLAlchemy 2.0 async engine & sessions
│   │   ├── error.py             # AppExceptions e handlers seguros
│   │   └── main.py              # Entrypoint FastAPI, CORS, Lifespan e routers
├── tests/                       # Suíte de testes Pytest (cobertura mínima de 90% no CI)
├── Dockerfile                   # Build multi-stage enxuto com uv
└── pyproject.toml               # Dependências Python

frontend/
├── src/
│   ├── lib/server/backend.ts    # Helper backendFetch com Bearer token
│   ├── lib/server/companion-proxy.ts  # Allowlist de rotas nativas do companion
│   ├── routes/                  # Páginas, form actions e endpoints de proxy
│   ├── routes/acompanhamento/   # Painel de capturas agrupadas por tarefa
│   ├── hooks.server.ts          # Validação de sessão SSR e headers OWASP
│   └── app.d.ts                 # Tipagem de locals.user e locals.token
├── Dockerfile
└── package.json

companion/                       # Platform Companion (Rust + Tauri 2)
├── src/                         # UI Svelte 5 no WebView do sistema
├── src-tauri/src/               # Núcleo Rust: auth, API, timer, captura, IPC
├── src-tauri/tauri.conf.json    # Janela, CSP e empacotamento
└── src-tauri/Cargo.toml         # Dependências Rust
```

## Responsabilidades dos domínios

| Domínio | Responsabilidade |
| --- | --- |
| Boards | Projetos, tarefas, status de colunas, permissões e auditoria. Expõe o detalhe individual da **Tarefa**, a conversa (**Comentários de tarefa** com **Respostas** de um nível e **Menções**) e a **Atividade da tarefa**, que une auditoria e comentários na leitura. O dashboard usa o status da coluna para calcular o progresso. |
| Ponto | **Descontinuado na interface.** Os endpoints e a tabela seguem como legado, sem uso pelo web. |
| Companion | Sessão por tarefa atribuída e em andamento, com heartbeat, encerramento por inatividade e evidências. É a **fonte única de horas trabalhadas**. |
| Badges | Catálogo de conquistas automáticas (critério mensurável) e por mérito. Conquistas de projeto podem ser criadas/concedidas por owner/admin; globais, pelo moderador. Cada concessão recebe um certificado Ed25519 verificável. A avaliação automática de critérios de tempo está pendente. |
| Social | Publicações do feed, comentários (um nível de resposta), curtidas e salvamentos. Distingue conteúdo escrito por usuários de atividades geradas pela plataforma, com vínculo opcional a projeto e referência ao evento de origem. |
| Dashboard | Read model dos indicadores do Dashboard, agregado em consulta sobre Boards, Companion, Badges e Social a cada leitura. Não tem tabela própria, migration de dados nem escrita; é exposto por uma única rota autenticada `GET /api/v1/dashboard`, sem identificador de usuário por parâmetro e com os limites `recent_limit` e `badges_limit` validados. Ver [ADR 0004](adr/0004-dashboard-indicadores.md). |
| Configurações | Preferências por conta — tema e grupos de notificação — em tabela um para um com o usuário. A ausência de linha significa preferências padrão. Ver [ADR 0007](adr/0007-configuracoes-preferencias.md). |
| Notificações | Lista persistida por **destinatário**, gerada na transação do evento de origem (comentário, resposta, curtida, conquista, tarefa atribuída e concluída, comentário, resposta e menção de tarefa), com idempotência por evento e curtidas agregadas. A leitura recalcula o acesso ao quadro e a visibilidade da publicação; o grupo **Tarefas** das preferências filtra os tipos de tarefa. Ver [ADR 0006](adr/0006-notificacoes.md). |

O Companion reutiliza a hierarquia de permissões de Boards e calcula a duração no servidor. A consolidação soma as sessões **encerradas** por usuário e projeto (`GET /api/v1/companion/hours`). Owner e admin do quadro também veem o total por membro e o total do projeto (`GET /api/v1/companion/boards/{board_id}/hours`); member, viewer e não membros recebem 403. O web é somente leitura: iniciar e encerrar horas é exclusivo do Companion. Ver [ADR 0002](adr/0002-companion-fonte-unica-de-horas.md).

## Zero-trust e o Companion

O FastAPI continua sem exposição pública. O Companion fala apenas com o BFF SvelteKit em `/api/companion/...`; o login nativo devolve o JWT somente ao processo Rust (nunca ao WebView). O BFF valida o caminho contra uma allowlist, limita o corpo e encaminha o Bearer ao backend.

```mermaid
sequenceDiagram
    actor Dev as Companion (Rust)
    participant BFF as SvelteKit (público)
    participant API as FastAPI (privado)
    participant DB as PostgreSQL/SQLite

    Dev->>BFF: POST /api/companion/auth/login
    BFF->>API: POST /api/v1/auth/jwt/login
    API-->>BFF: JWT
    BFF-->>Dev: JWT (processo Rust; cofre do SO)
    Dev->>BFF: GET /api/companion/tasks
    BFF->>API: GET /api/v1/companion/tasks (Bearer)
    API->>DB: tarefas do usuário em coluna in_progress
    API-->>BFF: tarefas
    Dev->>BFF: POST /api/companion/sessions (inicia timer)
    Dev->>BFF: POST .../screenshots (multipart)
    BFF->>API: upload autenticado
    API->>DB: metadados + arquivo AES-256-GCM
```

---

## Fluxo de Autenticação

```mermaid
sequenceDiagram
    actor Browser
    participant Svelte as SvelteKit (SSR/BFF)
    participant FastAPI as FastAPI Backend
    participant DB as PostgreSQL / SQLite

    Browser->>Svelte: POST /login (form action)
    Svelte->>FastAPI: POST /api/v1/auth/jwt/login (OAuth2 Password)
    FastAPI->>DB: Busca usuário por e-mail
    DB-->>FastAPI: hashed_password (Argon2id)
    FastAPI->>FastAPI: Valida senha e emite JWT
    FastAPI-->>Svelte: { "access_token": "...", "token_type": "bearer" }
    Svelte-->>Browser: Set-Cookie: session_token (HttpOnly, Secure, SameSite=Lax)

    Browser->>Svelte: GET / (ou qualquer rota protegida)
    Svelte->>FastAPI: GET /api/v1/usuarios/me [Authorization: Bearer <token>]
    FastAPI-->>Svelte: Dados do usuário autenticado
    Svelte-->>Browser: HTML renderizado via SSR
```

---

## Principais Endpoints da API

```text
POST   /api/v1/auth/jwt/login           # Login OAuth2 gerando JWT
POST   /api/v1/auth/jwt/logout          # Revogação de token
POST   /api/v1/auth/register            # Cadastro de novo usuário
POST   /api/v1/auth/forgot-password     # Solicitação de recuperação de senha
POST   /api/v1/auth/reset-password      # Redefinição de senha com token
GET    /api/v1/usuarios/me              # Perfil do usuário atual autenticado
PATCH  /api/v1/usuarios/me              # Atualiza só nome e dados do Perfil; recusa e-mail e senha
GET    /api/v1/usuarios/me/perfil       # Perfil próprio: identidade e dados acadêmicos
PATCH  /api/v1/usuarios/me/perfil       # Atualiza nome, curso, semestre e bio do próprio Perfil
POST   /api/v1/usuarios/me/imagem       # Envia a foto, recorta em quadrado e grava as variantes
DELETE /api/v1/usuarios/me/imagem       # Remove a foto e volta à inicial
GET    /api/v1/usuarios/me/imagem/{tamanho}          # Variante da foto do próprio Perfil
GET    /api/v1/usuarios/imagem/{versao}/{tamanho}    # Variante da foto de uma identidade pública
GET    /api/v1/usuarios/me/preferencias # Preferências da conta, com os padrões quando nunca houve escrita
PUT    /api/v1/usuarios/me/preferencias # Substitui tema e grupos de notificação da conta
PUT    /api/v1/usuarios/me/senha        # Troca a senha exigindo a atual (5/minuto por conta)
GET    /api/v1/boards                   # Quadros acessíveis
GET    /api/v1/boards/{id}              # Quadro com colunas, cartões e membros
GET    /api/v1/boards/tasks/{id}        # Detalhe da Tarefa com coluna, responsável e markdown renderizado
PATCH  /api/v1/boards/tasks/{id}        # Inclui responsável e coluna (status)
GET    /api/v1/boards/tasks/{id}/comments            # Conversa da Tarefa em ordem cronológica
POST   /api/v1/boards/tasks/{id}/comments            # Comentário de tarefa ou Resposta (um nível)
PATCH  /api/v1/boards/tasks/{id}/comments/{comment_id}   # Edita o comentário do próprio autor
DELETE /api/v1/boards/tasks/{id}/comments/{comment_id}   # Autor apaga o próprio; admin/owner apagam qualquer um
GET    /api/v1/boards/tasks/{id}/activity            # Atividade da tarefa: auditoria + comentários, por cursor
POST   /api/v1/markdown/preview         # Prévia do markdown sanitizado usado na descrição e na conversa
GET    /api/v1/badges                   # Catálogo de conquistas
POST   /api/v1/badges                   # Cadastra conquista (moderador)
PATCH  /api/v1/badges/{id}              # Atualiza conquista (moderador)
DELETE /api/v1/badges/{id}              # Remove conquista (moderador)
GET    /api/v1/badges/me                # Conquistas do usuário autenticado
POST   /api/v1/badges/{id}/conceder     # Concede a conquista a um usuário (moderador)
GET    /api/v1/badges/{id}/concedidas   # Quem conquistou, com moderador e justificativa
GET    /api/v1/dashboard                # Indicadores, gráfico semanal e listas recentes do usuário
GET    /api/v1/notificacoes             # Notificações visíveis do destinatário, por cursor
GET    /api/v1/notificacoes/contagem    # Total de notificações não lidas visíveis
POST   /api/v1/notificacoes/lidas       # Marca todas as notificações visíveis como lidas
PATCH  /api/v1/notificacoes/{id}/lida   # Marca uma notificação do destinatário como lida
GET    /api/v1/ponto/ativo              # Registro de ponto em aberto do usuário
POST   /api/v1/ponto/iniciar            # Abre o registro de ponto em um projeto
POST   /api/v1/ponto/encerrar           # Encerra o registro ativo e calcula a duração
GET    /api/v1/ponto/registros          # Histórico de registros de ponto do usuário
GET    /api/v1/companion/projects       # Projetos com contagem de tarefas em andamento
GET    /api/v1/companion/tasks          # Tarefas atribuídas ao usuário em andamento
POST   /api/v1/companion/sessions       # Inicia sessão e timer autoritativo
POST   /api/v1/companion/sessions/{id}/heartbeat
POST   /api/v1/companion/sessions/{id}/stop
POST   /api/v1/companion/sessions/{id}/screenshots
GET    /api/v1/boards/{id}/screenshots  # Painel do cliente (viewer+)
GET    /api/v1/screenshots/{id}         # Conteúdo descriptografado e autorizado
GET    /health                          # Endpoint de verificação de integridade
```

O navegador nunca chama essas rotas diretamente. O BFF espelha as do Kanban em
`/api/boards/tasks/{id}` (leitura e escrita), `/api/boards/tasks/{id}/comments`
(leitura e escrita), `/api/boards/tasks/{id}/activity` (leitura por cursor) e
`/api/markdown/preview`, sempre com o Bearer da sessão e o IP assinado do
cliente. A entrega da **imagem de perfil** fica em
`/api/perfil/imagem/{tamanho}?v={versao}`, autenticada, com cache longo e `ETag`;
o backend expõe apenas a versão, não a URL, para não acoplar o FastAPI à origem
pública.
