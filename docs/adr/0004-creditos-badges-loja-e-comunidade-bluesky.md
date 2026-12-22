# ADR 0004 — Créditos, Badges em vitrine, Loja de Cosméticos, Card de Perfil e Feed social estilo Bluesky

Estendemos a comunidade do [ADR 0003](0003-shell-discord-bluesky-e-presenca-viva.md) com um sistema de **Créditos** acoplado a **Badges**, uma **Loja** de **Cosméticos** inspirada em Steam Points Shop / Discord Shop, um **Card de Perfil** flutuante no hover/foco e publicações sociais estilo Bluesky no feed de **Atividade**. A separação entre **Créditos** (moeda virtual gastável) e **Ponto** (horas trabalhadas, [ADR 0001](0001-contagem-de-horas.md)) evita qualquer ambiguidade conceitual ou contábil.

## Considered Options

- **Usar o termo "Pontos" para a moeda da loja**: conflitaria diretamente com **Ponto** (registro manual de horas no **Projeto**), gerando confusão na UI e no domínio.
- **Saldo mutável sem livro-razão (ledger)**: dificultaria auditoria, backfill de **Badges** antigas e proteção contra cobrança dupla; o ledger idempotente garante que o saldo seja sempre derivável e nunca negativo.
- **Curtidas/comentários diretamente sobre tabelas de auditoria (`TaskAuditLog`, `TimeEntry`, `WorkSession`)**: acoplaria domínios distintos e duplicaria contratos; mantemos interações sociais (curtidas, salvamentos, respostas em thread) nas publicações, que podem se vincular opcionalmente a um **Projeto**.
- **Upload de imagens para molduras/banners de perfil**: adicionaria custo de armazenamento, moderação e risco de layout quebrado; **Cosméticos** são 100% expressos em CSS/tokens/SVG dentro de `_themes.css`, garantindo Light/Dark Mode, contraste WCAG AA e `prefers-reduced-motion`.

## Consequences

- **Badges** ganham `raridade` (`comum`, `rara`, `epica`, `lendaria`) e `credit_reward` (padrões `50`/`150`/`350`/`750`), além de flag de destaque (até 3 fixadas por usuário). Concessões geram entrada idempotente no ledger de **Créditos**, com backfill para **Badges** já concedidas.
- **Loja** opera com compra atômica e idempotente (sem saldo negativo) sobre 4 categorias de **Cosméticos** (molduras de avatar, capas, efeitos de card e títulos), refletidos no **Currículo Vivo** e no **Card de Perfil** — nunca afetando permissões, métricas ou **Auditoria**.
- **Publicações** (até 500 caracteres, vínculo opcional a **Projeto** respeitando visibilidade de membros) convivem com sinais reais dos **Projetos** no feed de **Atividade** com abas `Tudo`, `Seguindo`, `Publicações`, `Entregas` e `Salvos`.
- A sidebar esquerda ganha os destinos **Badges** (`/badges`) e **Loja** (`/loja`), e o **User Dock** exibe o saldo de **Créditos**.
