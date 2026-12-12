---
name: verify-platform
description: "Dirige o web app do UniLaunch Platform (SvelteKit + FastAPI) como um usuário, em navegador real, para provar mudanças de comportamento. Use quando precisar de evidência de ponta a ponta de uma feature do app, e não apenas dos testes unitários."
---

# Verificar o Platform

O Platform tem três superfícies: o web app SvelteKit (`frontend/`), a API FastAPI (`backend/`) e o app desktop Tauri (`companion/`). Esta skill cobre a superfície primária: o web app servido em `http://127.0.0.1:5180` contra a API local em `http://127.0.0.1:8010`. O Companion fica de fora; ele exige `bun run tauri dev` e as receitas de `docs/COMPANION.md`.

Todos os comandos são literais e rodam a partir da raiz do repositório. Uma verificação nunca dirige instância que esta skill não tenha subido.

## Launch

```bash
bash .agents/skills/verify-platform/helpers/launch.sh
```

O script aceita um id de execução opcional (`launch.sh minha-correcao`) e:

- cria o diretório descartável `.runtime/verify/run-<id>/` (ignorado pelo git);
- copia `backend/.env.example` e `frontend/.env.example` para `.env` quando esses arquivos faltam — scaffolding local, ignorado pelo git, que o cleanup não remove;
- roda `uv run alembic upgrade head` num SQLite dentro do diretório descartável, então o banco nasce vazio;
- sobe `uv run backend` na porta `8010` e `bun run dev -- --port 5180` no `frontend/`;
- abre o Chromium headless com CDP na porta `9333` e um perfil próprio.

Pronto significa: `GET http://127.0.0.1:8010/health` responde `200`, `GET http://127.0.0.1:5180/login` responde `200` e `http://127.0.0.1:9333/json/version` responde. O script espera até 180s pelo frontend porque a primeira requisição compila as rotas do Vite.

Num checkout limpo, instale as dependências uma vez antes: `bun install` na raiz e `uv sync` em `backend/`.

Não existe seed. Cada jornada cria a própria conta em `/cadastro`; a conta vive só no banco descartável.

As portas são substituíveis por `VERIFY_BACKEND_PORT`, `VERIFY_FRONTEND_PORT` e `VERIFY_CDP_PORT`, mas `launch.sh` grava as usadas em `.runtime/verify/run-<id>/state.json`, e é de lá que `doctor.sh`, `stop.sh` e `drive.ts` leem.

## Doctor

```bash
bash .agents/skills/verify-platform/helpers/doctor.sh
```

Uma checagem somente leitura: cada PID do `state.json` vivo, as três portas de pé, `/health` e `/login` em `200` e o `git rev-parse --short HEAD` igual ao registrado no launch. Sai com código `0` e uma linha `GO` quando tudo bate; senão imprime `NO-GO` e o motivo. Rode sempre que algo parecer estranho, antes de rodar um diagnóstico novo.

## Drive

O harness é o Chromium headless aberto pelo launch, dirigido por CDP:

```bash
bun .agents/skills/verify-platform/helpers/drive.ts <comando> [args]
```

| Comando | O que faz |
| --- | --- |
| `goto <url>` | navega na aba, espera `readyState` completo e imprime a URL final |
| `url` | imprime a URL atual |
| `text <seletor>` | imprime o `innerText` do primeiro elemento que casa |
| `fill <seletor> <valor>` | escreve no campo com os eventos `input` e `change` (funciona com `bind:value` do Svelte) |
| `click <seletor>` | clica no primeiro elemento que casa |
| `click-text <texto>` | clica no botão ou link cujo texto aparado é exatamente `<texto>` |
| `wait <seletor> [ms]` | espera o seletor existir (padrão 15000ms) |
| `wait-text <texto> [ms]` | espera o corpo da página conter o texto |
| `wait-url <trecho> [ms]` | espera a URL conter o trecho |
| `shot <caminho>` | salva um PNG da viewport (1280x900) |
| `snapshot <caminho>` | salva um JSON com URL, título, texto visível e todos os controles (`id`, `name`, rótulo, valor, texto) |
| `eval <js>` | avalia a expressão na página e imprime o resultado |

Prefira identificadores estáveis: os `id` dos formulários (`#nome`, `#email`, `#password`, `#post-content`), o texto dos botões (`Criar conta`, `Publicar`, `Enviar para análise`) e as rotas (`/login`, `/comunidade`, `/conquistas`). Cada invocação do `drive.ts` reconecta à mesma aba, então cookie de sessão e estado do formulário sobrevivem entre comandos.

O `goto` espera a página parar de mudar antes de voltar, e o `fill` reaplica o valor e os eventos por cerca de 1,5s, porque o Svelte hidrata depois do `load` e reescreveria um campo preenchido cedo demais. Se um `click` falhar com `elemento desabilitado`, o formulário não recebeu o valor: repita o `fill` e confira o contador da tela antes de clicar.

## Evidence

Grave em `.runtime/verify/evidence/<id-da-execução>/<feature>/`. O cleanup nunca apaga esse diretório; ele sobrevive ao teardown e é o que se anexa ao pull request.

Padrões de prova:

- Exercite o caminho do usuário: cliques, digitação e envio de formulário. Não chame endpoint interno nem escreva direto no banco.
- Capture a ação e o estado resultante: o `snapshot` antes do envio, o `shot` depois, e uma segunda visão de leitura que confirme a persistência (recarregar `/comunidade`, voltar para `/`, abrir `/conquistas`).
- Verifique efeitos colaterais junto do que aparece na tela. Publicação na Comunidade só está provada quando reaparece no feed depois de um `goto /comunidade`.
- Só use mock onde a fronteira de produção já isola o sistema externo. A captura de lead grava no banco local e não envia e-mail; não invente um SMTP.
- Uma tela de sucesso sozinha não prova nada. Confirme o dado numa segunda visão.

## Cleanup

```bash
bash .agents/skills/verify-platform/helpers/stop.sh
```

Lê os PIDs do `state.json`, encerra o grupo de processos de cada um e apaga o diretório descartável, incluindo o perfil do Chromium. Nunca mata por nome de processo e nunca toca em instâncias de fora da execução. Rode o cleanup também depois de uma tentativa que falhou, para não deixar porta ocupada. O diretório de evidências permanece.

## Helpers

- `helpers/launch.sh`: sobe banco migrado, backend, frontend e Chromium; grava `state.json` e `last-run`.
- `helpers/doctor.sh`: diagnóstico somente leitura sobre a execução corrente.
- `helpers/stop.sh`: teardown pelos PIDs registrados, preservando as evidências.
- `helpers/drive.ts`: o harness CDP usado por todas as receitas.

## Features

O índice e a receita de cada jornada ficam em [`features/README.md`](./features/README.md). Leia o índice antes de dirigir o app e use o arquivo da feature como receita.
