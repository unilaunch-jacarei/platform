# Platform Companion

Aplicativo desktop leve, escrito em **Rust** com **Tauri 2** e interface **Svelte 5**, para o desenvolvedor iniciar uma tarefa atribuída a ele, contabilizar o tempo de trabalho e enviar capturas periódicas de tela ao Platform.

> O núcleo do aplicativo é Rust. A interface usa o WebView do sistema operacional (WebKitGTK/WebView2/WebKit), sem empacotar um Chromium — por isso o binário e o consumo de memória são muito menores que os de um cliente Electron.

## O que ele faz

1. Login com a mesma conta do Platform.
2. Lista os projetos acessíveis e **somente** as tarefas atribuídas ao usuário cujo status da coluna é `in_progress`.
3. Ao iniciar, abre uma sessão de trabalho no servidor. O tempo é calculado pelo backend, não pelo relógio do cliente.
4. Enquanto a sessão está ativa, captura a tela principal em intervalos aleatórios de 2 a 5 minutos, comprime em JPEG e envia autenticado ao backend, que criptografa os arquivos em repouso.
5. Ao encerrar, o tempo total fica registrado. O cliente do projeto vê as capturas agrupadas por tarefa em `/acompanhamento` no frontend web.
6. O menu da bandeja mostra o estado da captura e permite abrir ou fechar o Companion.

## Desenvolvimento

Pré-requisitos:

- Rust 1.92+ e Cargo;
- Bun 1.3+;
- dependências nativas do Tauri/xcap no Linux:

```bash
sudo apt-get install pkg-config libclang-dev libxcb1-dev libxrandr-dev libdbus-1-dev \
  libpipewire-0.3-dev libwayland-dev libegl-dev libwebkit2gtk-4.1-dev libgtk-3-dev \
  libayatana-appindicator3-dev librsvg2-dev patchelf
```

Com o frontend web e o backend rodando (`bun run dev` em `frontend/` e `uv run backend` em `backend/`):

```bash
bun install   # na raiz do repositório (workspace)
cd companion
bun run tauri dev
```

O endereço do Platform pode ser alterado na tela de login e fica salvo nas configurações do app. Fora de `localhost`, o Companion exige HTTPS. Para embutir outra origem padrão no build, compile com `COMPANION_PLATFORM_URL=https://seu-dominio bun run tauri build`.

Build de produção:

```bash
bun install --frozen-lockfile   # na raiz do repositório (workspace)
cd companion
bun run build
bun run tauri build
```

Os artefatos ficam em `src-tauri/target/release/bundle/`.

A interface reutiliza a marca e os estilos de base do frontend e segue a referência do Figma (o protótipo local fica em `base_estilo/`, que não é versionado). Quando o ícone compartilhado mudar, rode `bun run tauri icon ../packages/ui/src/unilaunch-app-icon.svg` em `companion/` para atualizar os ícones nativos.

## Qualidade

```bash
cd companion
bun run test
bun run check
cargo test --manifest-path src-tauri/Cargo.toml
cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
cargo clippy --manifest-path src-tauri/Cargo.toml --all-targets -- -D warnings
```

## Segurança e privacidade

- O token JWT fica no cofre de credenciais do sistema operacional (`keyring`). Se o cofre não estiver disponível, a sessão permanece apenas em memória e a interface avisa.
- O renderer nunca recebe o token: todo acesso HTTP acontece no processo Rust e chega ao backend pelo endpoint nativo do BFF (`/api/companion/...`), mantendo o FastAPI fora da internet pública.
- Capturas são feitas somente com sessão ativa, após consentimento explícito na tela de início.
- O servidor valida tipo e dimensões da imagem, limita o tamanho, criptografa com AES-256-GCM e só entrega o conteúdo a membros do quadro (`viewer` ou superior).
- Nenhuma captura é gravada em disco no computador do desenvolvedor; o buffer vive apenas em memória e é descartado após o envio.
- Em Linux Wayland, a permissão de captura pode ser solicitada pelo portal/GNOME. Se a captura não responder em 30 segundos ou falhar três vezes, ela é desativada naquela sessão e o desenvolvedor é avisado — o tempo continua sendo contabilizado.

Detalhes completos em [`docs/COMPANION.md`](../docs/COMPANION.md).
