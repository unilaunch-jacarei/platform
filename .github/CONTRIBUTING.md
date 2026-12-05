# Como contribuir

Obrigado pelo interesse em construir o UniLaunch Platform.

## Antes de começar

1. Abra uma issue descrevendo a ideia ou o problema.
2. Para mudanças maiores, aguarde a definição do escopo antes de implementar.
3. Nunca envie `.env`, credenciais, tokens, dumps de banco ou dados pessoais.

## Pull requests

- Use uma branch específica para a mudança.
- Mantenha o escopo pequeno e explique a motivação.
- No backend, execute `uv run ruff format --check .`, `uv run ruff check .` e `uv run pytest`.
- Na raiz, execute `bun install` (workspace) e depois, no frontend, `bun run test`, `bun run check` e `bun run build`.
- No companion, execute `bun run test`, `bun run check`, `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` e `cargo test --manifest-path src-tauri/Cargo.toml`.
- Crie uma migration Alembic quando alterar o schema.
- Não inclua segredos ou dados reais nos testes.

## Comunicação

Use as [Issues](https://github.com/unilaunch-jacarei/platform/issues) e [Discussions](https://github.com/unilaunch-jacarei/platform/discussions). Para assuntos privados, escreva para [unilaunchorg@gmail.com](mailto:unilaunchorg@gmail.com).
