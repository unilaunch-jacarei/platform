#!/usr/bin/env bash
# Diagnóstico somente leitura da execução de verificação corrente.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$here/../../../.." && pwd)"
base="$repo_root/.runtime/verify"
run_id="${1:-$(cat "$base/last-run" 2>/dev/null || true)}"

if [ -z "$run_id" ]; then
  echo "NO-GO: nenhuma execução registrada. Rode helpers/launch.sh."
  exit 1
fi

state="$base/run-$run_id/state.json"
if [ ! -f "$state" ]; then
  echo "NO-GO: state.json ausente para a execução $run_id."
  exit 1
fi

failures=0
check() {
  local label="$1" result="$2"
  if [ "$result" = "0" ]; then
    echo "PASS $label"
  else
    echo "FAIL $label"
    failures=$((failures + 1))
  fi
}

process_alive() {
  local pid="$1"
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

backend_pid="$(jq -r '.backend.pid' "$state")"
frontend_pid="$(jq -r '.frontend.pid' "$state")"
browser_pid="$(jq -r '.browser.pid' "$state")"
backend_url="$(jq -r '.backend.url' "$state")"
frontend_url="$(jq -r '.frontend.url' "$state")"
cdp_url="$(jq -r '.browser.cdp' "$state")"
recorded_rev="$(jq -r '.rev' "$state")"

process_alive "$backend_pid"; check "backend pid $backend_pid vivo" $?
process_alive "$frontend_pid"; check "frontend pid $frontend_pid vivo" $?
process_alive "$browser_pid"; check "browser pid $browser_pid vivo" $?
curl -sf -m 5 -o /dev/null "$backend_url/health"; check "GET $backend_url/health" $?
curl -sf -m 30 -o /dev/null "$frontend_url/login"; check "GET $frontend_url/login" $?
curl -sf -m 5 -o /dev/null "$cdp_url/json/version"; check "CDP $cdp_url/json/version" $?

current_rev="$(git -C "$repo_root" rev-parse --short HEAD)"
if [ "$current_rev" = "$recorded_rev" ]; then
  check "checkout em $recorded_rev" 0
else
  echo "     checkout em $current_rev, execução registrada em $recorded_rev"
  check "checkout em $recorded_rev" 1
fi

echo
if [ "$failures" -eq 0 ]; then
  echo "GO: execução $run_id pronta para dirigir em $frontend_url"
  exit 0
fi

echo "NO-GO: $failures checagem(ns) falharam na execução $run_id"
exit 1
