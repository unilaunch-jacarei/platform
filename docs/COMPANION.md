# Platform Companion

O Platform Companion é o cliente desktop do Platform para desenvolvedores. Ele foi escolhido como **Tauri 2 + Rust** para manter o processo pequeno e leve: o binário usa o WebView do sistema e não embarca um navegador completo.

![Tela de login do Platform Companion](assets/companion-login.png)

![Projetos e tarefas em andamento no Companion](assets/companion-workspace.png)

![Sessão de trabalho ativa com cronômetro e capturas](assets/companion-active.png)

## Arquitetura

```text
┌──────────────────────────────┐        HTTPS + Bearer        ┌───────────────────────────┐
│ Platform Companion (Rust)    │ ───────────────────────────► │ SvelteKit (BFF público)   │
│                              │                              │                           │
│ UI Svelte no WebView         │                              │ /api/companion/auth/login │
│ comandos Tauri (IPC)         │                              │ /api/companion/[...path]  │
│ token no cofre do SO         │                              │ valida rota e encaminha   │
│ captura via xcap             │                              └─────────────┬─────────────┘
│ timer orientado pelo server  │                                            │ HTTP interno
└──────────────────────────────┘                                            ▼
                                                               ┌───────────────────────────┐
                                                               │ FastAPI (rede privada)    │
                                                               │ companion + screenshots   │
                                                               │ PostgreSQL/SQLite + disco │
                                                               └───────────────────────────┘
```

O FastAPI continua sem exposição pública. O Companion autentica no BFF, que devolve o JWT apenas para o processo Rust; o token nunca chega ao WebView. O BFF aceita somente as rotas allowlistadas do companion e assina o IP do cliente para o rate limit do backend.

## Modelo de dados

### Tarefa em andamento

- `tasks.assignee_id`: responsável atual pela tarefa.
- `board_columns.status`: `backlog`, `in_progress`, `review` ou `done`.
- O Companion lista apenas tarefas com `assignee_id = usuário` em uma coluna `in_progress`. O vínculo de responsável precisa ser um membro do quadro.

### Sessão de trabalho (`work_sessions`)

| Campo                | Papel                                                              |
| -------------------- | ------------------------------------------------------------------ |
| `task_id`            | Tarefa trabalhada (`SET NULL` se a tarefa for excluída).           |
| `board_id`           | Projeto, para consultas do cliente.                                |
| `user_id`            | Desenvolvedor; único índice parcial garante **uma sessão ativa**.  |
| `task_title`         | Snapshot do título para preservar o histórico.                     |
| `started_at`         | Início, definido pelo servidor.                                    |
| `last_heartbeat_at`  | Último sinal de vida do Companion (a cada 60s).                    |
| `ended_at`           | Fim da sessão.                                                     |
| `duration_seconds`   | Duração autoritativa calculada pelo servidor.                      |

Regras:

- Apenas o próprio usuário pode enviar heartbeat, encerrar ou enviar capturas.
- O tempo é sempre `ended_at - started_at` no servidor. O cliente não informa duração.
- Sessões sem heartbeat por `WORK_SESSION_STALE_SECONDS` (padrão 300s) são encerradas no último heartbeat, evitando horas infladas após fechar o app ou suspender o computador.
- Fechar a janela ou usar **Fechar Companion** na bandeja interrompe as capturas e tenta encerrar a sessão no servidor em até 5 segundos. Se o servidor estiver indisponível, ele encerra a sessão pela regra de heartbeat.
- **Consolidação de horas:** a soma considera apenas sessões encerradas, agrupadas por `user_id` e `board_id`. O usuário vê os próprios totais; owner/admin do quadro vê o total por membro e o total do projeto. Sessões ativas não entram no acumulado. O web é somente leitura — a marcação de ponto pelo navegador foi removida (ver [ADR 0002](adr/0002-companion-fonte-unica-de-horas.md)).

### Capturas (`screenshots`)

| Campo              | Papel                                                       |
| ------------------ | ----------------------------------------------------------- |
| `work_session_id`  | Sessão de origem.                                           |
| `client_capture_id`| UUID idempotente gerado no cliente (retry não duplica).     |
| `board_id/task_id` | Agrupamento do painel; `task_id` vira `NULL` se excluída.   |
| `storage_key`      | Nome UUID no disco (nunca vem do cliente).                  |
| `content_type`     | Detectado pelo magic bytes (JPEG/PNG).                      |
| `size_bytes/sha256`| Integridade e auditoria.                                    |
| `width/height`     | Extraídos do cabeçalho da imagem.                           |
| `captured_at`      | Horário da captura, validado contra a janela da sessão.     |

O arquivo não fica no banco: é gravado com criptografia **AES-256-GCM** (nonce aleatório, cabeçalho versionado) em `SCREENSHOT_DIR`, fora da árvore pública servida pelo frontend.

## API

Endpoints do backend (todos exigem JWT; o Companion os acessa pelo BFF):

```text
GET  /api/v1/companion/me
GET  /api/v1/companion/projects
GET  /api/v1/companion/tasks
GET  /api/v1/companion/sessions/active
GET  /api/v1/companion/hours                        (minhas horas por projeto)
GET  /api/v1/companion/boards/{board_id}/hours      (owner/admin: total por membro)
POST /api/v1/companion/sessions
POST /api/v1/companion/sessions/{id}/heartbeat
POST /api/v1/companion/sessions/{id}/stop
POST /api/v1/companion/sessions/{id}/screenshots   (multipart)
GET  /api/v1/boards/{board_id}/screenshots         (cliente, viewer+)
GET  /api/v1/screenshots/{id}                      (conteúdo, privado)
```

Rotas públicas do BFF usadas pelo desktop:

```text
POST /api/companion/auth/login
GET  /api/companion/me
GET  /api/companion/projects
GET  /api/companion/tasks
GET  /api/companion/sessions/active
POST /api/companion/sessions
POST /api/companion/sessions/{id}/heartbeat
POST /api/companion/sessions/{id}/stop
POST /api/companion/sessions/{id}/screenshots
```

O proxy do BFF valida cada caminho contra uma allowlist, limita o corpo a 12 MB, encaminha apenas headers seguros e nunca repassa cookies. O token do companion é um Bearer emitido no login nativo.

## Intervalo e ciclo de captura

- O Companion sorteia um intervalo de **2 a 5 minutos** para a primeira captura, para cada tentativa seguinte e ao retomar uma sessão após reabrir a aplicação.
- A tela de consentimento informa a faixa do intervalo. A interface mostra o estado da captura e o histórico da sessão, sem divulgar o horário da próxima tentativa.
- A imagem é reduzida para no máximo 1280px de largura, codificada em JPEG (qualidade 72) e mantida somente em memória.
- O upload usa `client_capture_id` fixo e até 3 tentativas. Se a captura travar por 30s ou falhar 3 vezes, ela é desativada naquela sessão e a UI mostra o motivo; o timer continua.
- O servidor aceita capturas da sessão até 60s depois do encerramento, para escoar o último envio em trânsito.

## Painel do cliente

O cliente do produto deve ser adicionado ao quadro com o papel `viewer` (ou superior). A página `/acompanhamento` no frontend web:

- lista os projetos acessíveis;
- mostra as capturas agrupadas por tarefa;
- exibe responsável, coluna, tempo total e horário de cada captura;
- carrega imagens sob demanda via `/api/screenshots/{id}`, que valida o cookie de sessão e busca o conteúdo no backend;
- nunca expõe URL pública ou token no navegador.

![Painel do cliente com capturas agrupadas por tarefa](assets/client-screenshots.png)

## Privacidade e consentimento

- No primeiro acesso, depois do login, o setup verifica a permissão de captura de tela com uma captura única de teste, que não é enviada nem salva. A permissão fica registrada nas configurações do aplicativo.
- No Linux com Wayland, o diálogo de autorização do portal só pode ser aberto pelo aplicativo em foco; mantenha a janela do Companion em foco durante o setup.
- A tela de início exige confirmação explícita de que a captura periódica será feita.
- A tela da sessão e o menu da bandeja indicam se as capturas estão ativas ou desativadas.
- As imagens são acessíveis apenas a membros do quadro do projeto.
- Não há captura fora de uma sessão ativa.
- O servidor define `Cache-Control: private, no-store` nas imagens.
- Recomenda-se definir uma política de retenção e um canal de solicitação de exclusão antes de uso em produção; hoje a retenção é responsabilidade operacional do deploy.

## Desenvolvimento e build

```bash
bun install   # na raiz do repositório (workspace)
cd companion
bun run tauri dev        # UI + Rust
bun run test             # utilitários da UI
bun run check            # svelte-check
cargo test --manifest-path src-tauri/Cargo.toml
cargo fmt --manifest-path src-tauri/Cargo.toml -- --check
cargo clippy --manifest-path src-tauri/Cargo.toml --all-targets -- -D warnings
bun run tauri build      # gera .deb/.AppImage/.msi/.dmg conforme o SO
```

O binário Linux compilado com `--release` fica em cerca de 7 MB; o pacote `.deb` gerado neste repositório tem cerca de 3,2 MB e ~7,2 MB instalados, incluindo o plugin GStreamer usado pelo WebView. Bem distante dos ~150 MB de um cliente Electron.

Variáveis de build:

- `COMPANION_PLATFORM_URL`: origem padrão lida do ambiente em tempo de execução ou embutida no build (padrão `http://localhost:5173`). Também pode ser alterada no login e fica salva no app.
- `SCREENSHOT_ENCRYPTION_KEY` etc. pertencem ao backend, não ao Companion.

### Permissões por sistema

O setup após o login faz uma captura única de teste e só libera o workspace depois que a permissão funciona. A imagem de teste não é enviada nem salva.

- **macOS:** o setup solicita “Gravação de Tela”; se a permissão já foi negada, orienta a autorizar em Ajustes do Sistema → Privacidade e Segurança → Gravação de Tela e, se necessário, reabrir o Companion.
- **Windows:** não requer permissão adicional para a tela.
- **Linux X11:** funciona via XCB.
- **Linux Wayland:** usa GNOME Shell/XDG Desktop Portal; o diálogo de autorização exige que o Companion esteja em foco, então o setup deve ser concluído com a janela na frente. Depois de autorizado, o portal lembra a permissão. Ambientes sem suporte recebem o aviso de captura indisponível.

## Limitações conhecidas

- Apenas o monitor principal é capturado.
- Sem fila offline persistente: se o upload falhar após as 3 tentativas, a captura é descartada e um aviso é exibido.
- O timer é online. Encerrar sem rede depende da regra de stale do servidor.
- A sessão nativa não usa refresh token; o JWT tem a validade configurada em `JWT_LIFETIME_SECONDS` (7 dias por padrão).
