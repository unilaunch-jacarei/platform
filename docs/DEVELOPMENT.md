# Desenvolvimento local

O código deste repositório é distribuído sob a [UniLaunch Platform Source-Available Non-Commercial License](../LICENSE). Consulte a licença antes de reutilizar ou redistribuir qualquer parte do projeto.

## Stacks

- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2.0 (async), `fastapi-users`, `uv` e PostgreSQL (ou SQLite para dev local).
- **Frontend:** SvelteKit, Svelte 5, TypeScript e Bun.
- **Companion:** Rust, Tauri 2, Svelte 5 no WebView do sistema e captura com `xcap`.
- **Segurança:** Cookies HttpOnly/Secure/SameSite Lax, JWT Bearer, Rate Limiting (SlowAPI), Argon2id, Headers OWASP e criptografia AES-256-GCM das capturas.

---

## Backend

Requisitos: [uv](https://docs.astral.sh/uv/) (gerenciador rápido de pacotes Python).

```bash
cd backend
cp .env.example .env
```

Configure o arquivo `.env`:

```env
DATABASE_URL=sqlite+aiosqlite:///platform.db
JWT_SECRET=platform-dev-super-secret-jwt-key-32chars!
INTERNAL_SECRET=change-me-in-production
BIND_ADDR=0.0.0.0:8000
PUBLIC_APP_URL=http://localhost:5173

# Capturas do Platform Companion
SCREENSHOT_DIR=var/screenshots
SCREENSHOT_ENCRYPTION_KEY=dW5pbGF1bmNoLWRldi1zY3JlZW5zaG90LWtleS0zMmI=
SCREENSHOT_MAX_BYTES=8388608
WORK_SESSION_STALE_SECONDS=300

# Variantes WebP da imagem de perfil (armazenamento local)
PROFILE_IMAGE_DIR=var/imagens-de-perfil
```

A chave acima é **somente para desenvolvimento**. Em staging e produção gere uma chave própria:

```bash
openssl rand -base64 32
```

O volume de capturas é criptografado em repouso. O PostgreSQL/SQLite guarda apenas os metadados.

O SQLite é o padrão em desenvolvimento e salva os dados em `backend/platform.db`. Não é
necessário instalar ou iniciar PostgreSQL. Se `DATABASE_URL` não for informada, esse mesmo
valor será usado automaticamente.

Crie ou atualize as tabelas locais:

```bash
uv run alembic upgrade head
```

Para rodar o servidor em modo de desenvolvimento (com auto-reload):

```bash
uv run backend
```

A documentação interativa Swagger estará disponível em: [http://localhost:8000/docs](http://localhost:8000/docs).

Para usar PostgreSQL também no desenvolvimento, basta trocar a variável e executar as mesmas
migrações:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/platform
```

SQLite é destinado somente ao desenvolvimento e aos testes. Staging e produção rejeitam essa
configuração e exigem uma URL PostgreSQL explícita.

---

## Frontend

Requisitos: [Bun](https://bun.sh/).

```bash
bun install   # na raiz do repositório (workspace)
cd frontend
cp .env.example .env
bun run dev
```

Configure o arquivo `.env` do frontend:

```env
BACKEND_URL=http://127.0.0.1:8000
INTERNAL_SECRET=change-me-in-production
```

Acesse no navegador: [http://localhost:5173](http://localhost:5173).

O painel de capturas do cliente fica em [http://localhost:5173/acompanhamento](http://localhost:5173/acompanhamento). Adicione o usuário cliente ao quadro com papel `viewer` para que ele veja as evidências.

---

## Platform Companion

O Companion é um app desktop Rust/Tauri. O frontend web precisa estar rodando para o BFF nativo (`/api/companion/...`), e o backend para as regras de negócio.

### Requisitos

- Rust 1.92+ e Cargo;
- Bun;
- dependências nativas do Tauri/xcap (Linux):

```bash
sudo apt-get install pkg-config libclang-dev libxcb1-dev libxrandr-dev libdbus-1-dev \
  libpipewire-0.3-dev libwayland-dev libegl-dev libwebkit2gtk-4.1-dev libgtk-3-dev \
  libayatana-appindicator3-dev librsvg2-dev patchelf
```

### Rodar

Com backend e frontend no ar:

```bash
bun install   # na raiz do repositório (workspace)
cd companion
bun run tauri dev
```

O app fala com `http://localhost:5173` por padrão. Também é possível alterar o endereço na tela de login. Fora de `localhost` o Companion exige HTTPS.

### Build e testes

```bash
cd companion
bun run test
bun run check
bun run build
cargo test --manifest-path src-tauri/Cargo.toml
cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
cargo clippy --manifest-path src-tauri/Cargo.toml --all-targets -- -D warnings
bun run tauri build
```

Em Linux Wayland pode ser necessário autorizar a captura no diálogo do portal. Se a captura não responder em 30s ou falhar três vezes, o Companion desativa as capturas naquela sessão e informa o desenvolvedor.

---

## Qualidade e Testes

Para validar a formatação, o linter e a suíte completa de testes:

```bash
# Frontend
cd frontend
bun run test
bun run check
bun run build

# Backend
cd backend
uv run ruff format --check .
uv run ruff check .
uv run pytest

# Companion (a partir da raiz)
cd companion
bun run test
bun run check
cargo test --manifest-path src-tauri/Cargo.toml
```
