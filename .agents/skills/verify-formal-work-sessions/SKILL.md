---
name: verify-formal-work-sessions
description: "Verifica formalmente o ciclo de vida das sessões de trabalho do Companion (início, heartbeat, encerramento e corte por obsolescência) em backend/src/backend/domains/companion/manager.py, cobrindo toda ordem de passos concorrentes num modelo TLA+ pequeno. Use quando uma mudança tocar em heartbeat, encerramento, horas trabalhadas ou sessões do Companion."
---

# Verificação formal das sessões de trabalho

O Companion conta horas pelo servidor: o app inicia uma sessão, envia heartbeats e encerra. O servidor também encerra sozinho uma sessão que ficou sem sinal por mais de `WORK_SESSION_STALE_SECONDS`, e nesse caso a hora final é o último sinal, não o instante do corte.

**A promessa:** horas contadas nunca passam do último sinal de vida da sessão, e nenhum usuário tem duas sessões abertas ao mesmo tempo.

**O dano quando quebra:** um heartbeat concorrente com o encerramento grava por cima da linha que o encerramento acabou de fechar, e as horas passam a contar depois do fim. Isso é dinheiro e carga de estágio: o relatório de horas apresentado à instituição fica maior do que o trabalho feito.

## O que é verificado

Modelo: [`spec/WorkSessions.tla`](./spec/WorkSessions.tla), com o relógio limitado a `MAX_TIME = 6` segundos e `STALE = 2`.

| Invariante | Em português | Situação no commit de sincronia |
| --- | --- | --- |
| `OnlyOneActive` | No máximo uma sessão aberta por usuário. | passa |
| `EndedAfterLastSignal` | Sessão encerrada tem `ended_at >= last_heartbeat_at`. | **falha — achado F1** |
| `DurationMatchesSpan` | A duração gravada cobre exatamente `ended_at - started_at`. | **falha — mesmo achado F1** |

Cada chamada de API aparece no modelo como dois passos: `Open` copia a linha lida (o `SELECT` do ORM) e `Commit` grava usando só o que foi lido (o `UPDATE` sem `FOR UPDATE`). É essa separação que cria a corrida. `Start` é atômico, porque o índice único parcial `uq_work_sessions_active_user` serializa a criação de sessões.

## Achado F1: heartbeat depois do encerramento

Encontrado pelo TLC no commit de sincronia. Trace mais curto, nos termos do código:

1. `start_session` cria a sessão; `started_at = last_heartbeat_at = 1`.
2. `stop_session` lê a linha quando ela ainda está aberta, com o relógio em `now = 1`.
3. `heartbeat` lê a mesma linha com `now = 2`, também aberta.
4. `stop_session` grava `ended_at = 1`.
5. `heartbeat` grava `last_heartbeat_at = 2`, porque só conferiu o `ended_at` que leu no passo 3.

Resultado: sessão encerrada com `ended_at = 1` e `last_heartbeat_at = 2`, e `duration_seconds` recalculada à revelia do encerramento. A corrida é simétrica: quando o `stop_session` é o último a gravar, ele escreve um `ended_at` anterior ao último heartbeat.

Isto é um achado, não um modelo errado. O código de produto não foi alterado por esta skill. Quem for corrigir precisa fechar a escrita numa transação com a linha travada (`SELECT ... FOR UPDATE`) ou condicionar o `UPDATE` a `ended_at IS NULL` e reclampar o encerramento ao último sinal. Não enfraqueça a invariante depois da correção.

## Como rodar

```bash
bash .agents/skills/verify-formal-work-sessions/run.sh
```

O script baixa `tla2tools.jar` 1.8.0 na primeira execução (SHA-256 fixo no script), copia a spec para `.runtime/formal/last-run/` e roda o TLC uma vez por invariante. Requer `java` e `curl`. Depois do primeiro download, leva cerca de três segundos. Código de saída `0` quando as três invariantes passam; `1` quando alguma falha, com o trace em `.runtime/formal/last-run/<invariante>.log`.

O CI roda o mesmo comando quando o código coberto muda. Ele declara `VERIFY_ALLOW_FINDINGS` com as invariantes do achado aberto: falha tolerada sai com `0`, mas qualquer invariante fora dessa lista continua bloqueando. Ao corrigir o achado, apague a variável do workflow para a checagem virar estrita.

O jar e os traces ficam em `.runtime/`, que é ignorado pelo git. Nada é escrito dentro da skill.

## Como ler um contraexemplo

Ao violar uma invariante, o TLC imprime a sequência de estados mais curta até o erro. Leia esse trace com a skill `/statechart` do pstack: ela mostra cada violação como o caminho mais curto em palavras, e desenha o grafo de estados quando o check passa. Não copie comandos do `/statechart` para cá; a skill é que conhece as opções atuais.

Para distinguir bug de erro de modelagem: se o trace fizer um passo que o código não permite, o modelo está errado e precisa de ajuste antes de qualquer conclusão. Se cada passo corresponder a um `SELECT`, `UPDATE` ou `commit` real de `manager.py`, o achado é do código.

## Quando uma mudança toca o código coberto

Refaça a leitura do modelo contra o código antes de confiar no resultado.

- Ações cobertas: `CompanionManager.start_session`, `CompanionManager.heartbeat`, `CompanionManager.stop_session` e `CompanionManager._close_stale_sessions` em `backend/src/backend/domains/companion/manager.py`; o índice `uq_work_sessions_active_user` em `backend/src/backend/domains/companion/models.py`; `elapsed_seconds` em `backend/src/backend/durations.py`.
- Se o código mudar a ordem de leitura e escrita, o valor de `ended_at` no corte por obsolescência ou a regra do índice único, atualize o modelo.
- Só avance o commit de sincronia depois de confirmar que o modelo descreve o código no novo commit.

**Commit de sincronia:** `b082c3a`.

## O que fica de fora

- O modelo usa tempo discreto de 1 segundo e `MAX_TIME = 6`; ele cobre toda ordem de passos nesse intervalo, não durações reais.
- `Start` é atômico no modelo; a intercalação entre `_close_stale_sessions` e um heartbeat concorrente dentro do `start_session` não é modelada.
- Um usuário por modelo; a interação entre usuários é irrelevante para as invariantes.
- Banco real, SQLite versus PostgreSQL, timezone e precisão de relógio não entram: a invariante é sobre a ordem dos valores gravados.
- `get_active_session`, telas, capturas e criptografia não são cobertos.
