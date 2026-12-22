# Arquitetura

O SvelteKit funciona como **BFF (Backend-For-Frontend)**: o navegador conversa exclusivamente com o SvelteKit, e o SvelteKit faz requisições *server-to-server* autenticadas para o **FastAPI Backend**.

---

## Estrutura do Projeto

```text
backend/
├── src/
│   ├── backend/
│   │   ├── domains/
│   │   │   ├── usuarios/        # Modelos ORM, schemas Pydantic, manager e rotas
│   │   │   ├── boards/          # Quadro, colunas, tarefas, responsáveis e auditoria
│   │   │   ├── contratacao/     # Contratação: Vagas, Constraints e Candidaturas
│   │   │   ├── companion/       # Sessões por tarefa, tempo e Evidências (Auditoria do Moderador)
│   │   │   ├── ponto/           # Ponto manual por projeto
│   │   │   ├── badges/          # Catálogo de conquistas e concessões aos usuários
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
│   ├── routes/acompanhamento/   # Rota legada: redireciona para Métricas do Projeto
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
| Boards | Projetos, tarefas, status de colunas, permissões e auditoria. O dashboard usa o status da coluna para calcular o progresso. |
| Ponto | Registro manual de tempo por usuário e projeto. O registro fica aberto até o encerramento explícito. |
| Companion | Sessão por tarefa atribuída e em andamento, com heartbeat, encerramento por inatividade e evidências. |
| Badges | Catálogo de conquistas, critérios cadastrados e concessões. A avaliação automática de critérios de tempo está pendente. |

Ponto e Companion reutilizam a hierarquia de permissões de Boards e calculam a duração no servidor. Cada fluxo aceita um intervalo ativo por usuário, de forma independente. Um usuário pode manter os dois ativos ao mesmo tempo, por isso somar as duas fontes diretamente pode contar as mesmas horas duas vezes. Antes de usar horas para relatórios ou concessões automáticas, é preciso definir como tratar períodos sobrepostos e quais registros contam para cada finalidade.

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
PATCH  /api/v1/usuarios/me              # Atualização de perfil
GET    /api/v1/usuarios/me/presenca     # Estado da própria Presença (online|focado|invisivel)
PATCH  /api/v1/usuarios/me/presenca     # Altera a própria Presença (online|focado|invisivel)
GET    /api/v1/usuarios/me/conexoes     # Conexões: quem sigo, quem me segue e colegas de Projeto
GET    /api/v1/boards                   # Quadros acessíveis
PATCH  /api/v1/boards/tasks/{id}        # Inclui responsável e coluna (status)
GET    /api/v1/vagas                    # Vitrine de Vagas em Contratação (autenticados)
GET    /api/v1/contratacao/boards/{id}/vagas        # Vagas do Projeto (membro+)
POST   /api/v1/contratacao/boards/{id}/vagas        # Publica Vaga (Gerente)
PATCH  /api/v1/contratacao/vagas/{id}              # Edita Vaga (Gerente)
DELETE /api/v1/contratacao/vagas/{id}              # Remove Vaga (Gerente)
POST   /api/v1/contratacao/vagas/{id}/constraint   # Associa Constraint à Vaga (Gerente)
PATCH  /api/v1/contratacao/constraints/{id}        # Edita Constraint (Gerente)
DELETE /api/v1/contratacao/constraints/{id}        # Remove Constraint (Gerente)
POST   /api/v1/vagas/{id}/candidaturas             # Candidata-se a uma Vaga (Desenvolvedor)
GET    /api/v1/candidaturas                        # Próprias Candidaturas
DELETE /api/v1/candidaturas/{id}                   # Retira a própria Candidatura
GET    /api/v1/contratacao/boards/{id}/candidaturas # Candidaturas do Projeto (membro+)
GET    /api/v1/contratacao/boards/{id}/candidatos   # Candidatos do Projeto (membro+)
GET    /api/v1/contratacao/vagas/{id}/candidaturas  # Candidaturas da Vaga (Gerente; member: as suas)
POST   /api/v1/contratacao/candidaturas/{id}/selecionar  # Seleciona candidato -> member (Gerente)
POST   /api/v1/contratacao/candidaturas/{id}/rejeitar    # Rejeita Candidatura (Gerente)
GET    /api/v1/badges                   # Catálogo de conquistas
POST   /api/v1/badges                   # Cadastra conquista (moderador)
PATCH  /api/v1/badges/{id}              # Atualiza conquista (moderador)
DELETE /api/v1/badges/{id}              # Remove conquista (moderador)
GET    /api/v1/badges/me                # Conquistas do usuário autenticado
POST   /api/v1/badges/{id}/conceder     # Concede a conquista a um usuário (moderador)
GET    /api/v1/badges/{id}/concedidas   # Quem conquistou, com moderador e justificativa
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
GET    /api/v1/boards/{id}/companion-time # Tempo do Companion por Tarefa (sem imagens; nunca somado ao Ponto)
GET    /api/v1/ponto/boards/{id}/ponto-time  # Tempo do Ponto por Projeto (membro+; nunca somado ao Companion)
GET    /api/v1/boards/{id}/screenshots  # Evidências para Auditoria (apenas Moderador)
GET    /api/v1/screenshots/{id}         # Conteúdo descriptografado (apenas Moderador)
GET    /health                          # Endpoint de verificação de integridade
```
