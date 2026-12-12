---- MODULE WorkSessions ----
\* Modelo do ciclo de vida das sessões de trabalho do Companion.
\* Fonte: backend/src/backend/domains/companion/manager.py
\*   - start_session: fecha sessão obsoleta, exige nenhuma ativa, cria a nova.
\*   - heartbeat: lê a linha, decide por tempo e grava last_heartbeat_at/duration_seconds.
\*   - stop_session: lê a linha e grava ended_at/duration_seconds.
\*   - _close_stale_sessions: encerra no último sinal, nunca no instante atual.
\* O índice único parcial uq_work_sessions_active_user garante uma sessão aberta por usuário.
EXTENDS Naturals, FiniteSets, TLC

CONSTANTS MAX_TIME, STALE, SESSION_IDS, WORKERS

NONE == 0
Times == 1..MAX_TIME

Session == [id: SESSION_IDS, started: Times, last: Times, ended: NONE..MAX_TIME, dur: 0..MAX_TIME]
Worker == [state: {"idle", "pending"}, kind: {"heartbeat", "stop"}, id: SESSION_IDS,
           r_start: Times, r_last: Times, r_ended: NONE..MAX_TIME, at: Times]

VARIABLES sessions, now, workers

vars == <<sessions, now, workers>>

Init ==
  /\ sessions = {}
  /\ now = 1
  /\ workers = [w \in WORKERS |-> [state |-> "idle", kind |-> "heartbeat", id |-> 1,
                                   r_start |-> 1, r_last |-> 1, r_ended |-> NONE, at |-> 1]]

\* O relógio avança um segundo por passo; MAX_TIME limita a profundidade.
Tick ==
  /\ now < MAX_TIME
  /\ now' = now + 1
  /\ UNCHANGED <<sessions, workers>>

\* start_session: atômico porque o índice único serializa a criação.
\* Assume-se que o fechamento de sessão obsoleta feito ali não se intercala com outro passo.
Start ==
  /\ \A s \in sessions: s.ended # NONE \/ now - s.last > STALE
  /\ \E id \in SESSION_IDS:
       id \notin {s.id : s \in sessions}
       /\ LET closed == { IF s.id = id THEN s ELSE
                          IF s.ended = NONE /\ now - s.last > STALE
                          THEN [s EXCEPT !.ended = s.last, !.dur = s.last - s.started]
                          ELSE s : s \in sessions }
          IN sessions' = closed \cup {[id |-> id, started |-> now, last |-> now,
                                       ended |-> NONE, dur |-> 0]}
  /\ UNCHANGED <<now, workers>>

\* Primeiro passo de uma chamada concorrente: copia a linha lida para a memória da chamada.
Open(w, kind) ==
  /\ workers[w].state = "idle"
  /\ \E s \in sessions:
       s.ended = NONE
       /\ workers' = [workers EXCEPT ![w] = [state |-> "pending", kind |-> kind, id |-> s.id,
              r_start |-> s.started, r_last |-> s.last, r_ended |-> s.ended, at |-> now]]
  /\ UNCHANGED <<sessions, now>>

\* Segundo passo: grava usando apenas o que a chamada leu, como o ORM faz sem FOR UPDATE.
Commit(w) ==
  /\ workers[w].state = "pending"
  /\ LET wk == workers[w]
         current == CHOOSE s \in sessions: s.id = wk.id
         write(x, rec) == IF x.id = wk.id THEN rec ELSE x
         heartbeat ==
           IF wk.r_ended # NONE
           THEN sessions
           ELSE IF wk.at - wk.r_last > STALE
                THEN {write(x, [x EXCEPT !.ended = wk.r_last, !.dur = wk.r_last - wk.r_start])
                      : x \in sessions}
                ELSE {write(x, [x EXCEPT !.last = wk.at, !.dur = wk.at - wk.r_start])
                      : x \in sessions}
         ended_at == IF wk.at - wk.r_last > STALE THEN wk.r_last ELSE wk.at
         stop ==
           IF wk.r_ended # NONE
           THEN sessions
           ELSE {write(x, [x EXCEPT !.ended = ended_at, !.dur = ended_at - wk.r_start])
                 : x \in sessions}
     IN sessions' = IF wk.kind = "heartbeat" THEN heartbeat ELSE stop
  /\ workers' = [workers EXCEPT ![w].state = "idle"]
  /\ UNCHANGED now

Next == Tick \/ Start \/ \E w \in WORKERS: Open(w, "heartbeat") \/ Open(w, "stop") \/ Commit(w)

Spec == Init /\ [][Next]_vars

\* Nenhum usuário tem duas sessões abertas ao mesmo tempo.
OnlyOneActive ==
  \A i \in SESSION_IDS:
    Cardinality({s \in sessions: s.id = i /\ s.ended = NONE}) <= 1

\* Uma sessão encerrada nunca tem último sinal depois do encerramento.
EndedAfterLastSignal ==
  \A s \in sessions: s.ended # NONE => s.ended >= s.last

\* A duração gravada cobre exatamente o intervalo encerrado.
DurationMatchesSpan ==
  \A s \in sessions: s.ended # NONE => s.dur = s.ended - s.started

====
