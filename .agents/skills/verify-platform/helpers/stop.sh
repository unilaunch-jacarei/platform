#!/usr/bin/env bash
# Encerra a execução de verificação pelos PIDs registrados e apaga o estado descartável.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$here/../../../.." && pwd)"
base="$repo_root/.runtime/verify"
run_id="${1:-$(cat "$base/last-run" 2>/dev/null || true)}"

if [ -z "$run_id" ]; then
  echo "nada a encerrar: nenhuma execução registrada."
  exit 0
fi

state="$base/run-$run_id/state.json"
if [ ! -f "$state" ]; then
  echo "nada a encerrar: state.json ausente para a execução $run_id."
  exit 0
fi

for key in browser frontend backend; do
  pid="$(jq -r ".$key.pid" "$state")"
  [ -n "$pid" ] && [ "$pid" != "null" ] || continue
  if kill -0 "$pid" 2>/dev/null; then
    kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
  fi
done

for _ in $(seq 1 30); do
  alive=0
  for key in browser frontend backend; do
    pid="$(jq -r ".$key.pid" "$state")"
    [ -n "$pid" ] && [ "$pid" != "null" ] || continue
    kill -0 "$pid" 2>/dev/null && alive=1
  done
  [ "$alive" -eq 0 ] && break
  sleep 0.5
done

for key in browser frontend backend; do
  pid="$(jq -r ".$key.pid" "$state")"
  [ -n "$pid" ] && [ "$pid" != "null" ] || continue
  if kill -0 "$pid" 2>/dev/null; then
    kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
  fi
done

evidence_dir="$(jq -r '.evidence_dir' "$state")"
rm -rf "$base/run-$run_id"
rm -f "$base/last-run"

echo "execução $run_id encerrada."
echo "evidências preservadas em $evidence_dir"
