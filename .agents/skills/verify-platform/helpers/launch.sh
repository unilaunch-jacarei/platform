#!/usr/bin/env bash
# Sobe backend, frontend e Chromium numa execução de verificação isolada.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$here/../../../.." && pwd)"
base="$repo_root/.runtime/verify"
run_id="${1:-$(date +%Y%m%d-%H%M%S)}"
run_dir="$base/run-$run_id"
evidence_dir="$base/evidence/$run_id"
backend_port="${VERIFY_BACKEND_PORT:-8010}"
frontend_port="${VERIFY_FRONTEND_PORT:-5180}"
cdp_port="${VERIFY_CDP_PORT:-9333}"
backend_url="http://127.0.0.1:$backend_port"
frontend_url="http://127.0.0.1:$frontend_port"

mkdir -p "$run_dir/logs" "$evidence_dir"

if [ -f "$base/last-run" ]; then
  previous="$(cat "$base/last-run")"
  previous_state="$base/run-$previous/state.json"
  if [ -f "$previous_state" ] && kill -0 "$(jq -r '.backend.pid' "$previous_state")" 2>/dev/null; then
    echo "ERRO: a execução $previous ainda está ativa. Rode helpers/stop.sh antes." >&2
    exit 1
  fi
fi

port_busy() {
  (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null && exec 3>&- && return 0
  return 1
}

for port in "$backend_port" "$frontend_port" "$cdp_port"; do
  if port_busy "$port"; then
    echo "ERRO: a porta $port já está em uso. Feche o processo ou defina VERIFY_*_PORT." >&2
    exit 1
  fi
done

for pair in "backend/.env:backend/.env.example" "frontend/.env:frontend/.env.example"; do
  target="${pair%%:*}"
  example="${pair##*:}"
  if [ ! -f "$repo_root/$target" ] && [ -f "$repo_root/$example" ]; then
    cp "$repo_root/$example" "$repo_root/$target"
    echo "scaffolding: criado $target a partir de $example"
  fi
done

rev="$(git -C "$repo_root" rev-parse --short HEAD)"
internal_secret="$(grep -E '^INTERNAL_SECRET=' "$repo_root/backend/.env" 2>/dev/null | cut -d= -f2- || true)"
internal_secret="${internal_secret:-change-me-in-production}"

echo "migrando o SQLite descartável"
env -C "$repo_root/backend" \
  DATABASE_URL="sqlite+aiosqlite:///$run_dir/platform.db" \
  uv run alembic upgrade head >"$run_dir/logs/alembic.log" 2>&1 \
  || { echo "ERRO: alembic falhou, veja $run_dir/logs/alembic.log" >&2; exit 1; }

setsid env -C "$repo_root/backend" \
  DATABASE_URL="sqlite+aiosqlite:///$run_dir/platform.db" \
  BIND_ADDR="127.0.0.1:$backend_port" \
  PUBLIC_APP_URL="$frontend_url" \
  SCREENSHOT_DIR="$run_dir/screenshots" \
  uv run backend >>"$run_dir/logs/backend.log" 2>&1 &
backend_pid=$!

setsid env -C "$repo_root/frontend" \
  BACKEND_URL="$backend_url" \
  INTERNAL_SECRET="$internal_secret" \
  bun run dev -- --host 127.0.0.1 --port "$frontend_port" --strictPort >>"$run_dir/logs/frontend.log" 2>&1 &
frontend_pid=$!

setsid env -C "$run_dir" \
  "$(command -v chromium-browser || command -v chromium || command -v google-chrome)" \
  --headless=new --no-sandbox --disable-gpu --no-first-run \
  --remote-debugging-port="$cdp_port" \
  --user-data-dir="$run_dir/chrome-profile" \
  about:blank >>"$run_dir/logs/chromium.log" 2>&1 &
browser_pid=$!

# O state.json é gravado antes da espera para que o stop.sh consiga limpar um launch que falhou.
cat >"$run_dir/state.json" <<JSON
{
  "run_id": "$run_id",
  "rev": "$rev",
  "run_dir": "$run_dir",
  "evidence_dir": "$evidence_dir",
  "backend": { "url": "$backend_url", "port": $backend_port, "pid": $backend_pid },
  "frontend": { "url": "$frontend_url", "port": $frontend_port, "pid": $frontend_pid },
  "browser": { "cdp": "http://127.0.0.1:$cdp_port", "port": $cdp_port, "pid": $browser_pid }
}
JSON

printf '%s' "$run_id" >"$base/last-run"

deadline=$((SECONDS + 180))
wait_for() {
  local url="$1" label="$2"
  until curl -sf -m 5 -o /dev/null "$url"; do
    if [ "$SECONDS" -gt "$deadline" ]; then
      echo "ERRO: $label não respondeu em 180s. Veja $run_dir/logs/" >&2
      exit 1
    fi
    sleep 1
  done
}

wait_for "$backend_url/health" "o backend"
echo "backend pronto em $backend_url"

wait_for "$frontend_url/login" "o frontend"
echo "frontend pronto em $frontend_url"

wait_for "http://127.0.0.1:$cdp_port/json/version" "o Chromium"
echo "Chromium CDP pronto em http://127.0.0.1:$cdp_port"

echo
echo "execução: $run_id"
echo "evidências: $evidence_dir"
echo "dirigir o app: bun .agents/skills/verify-platform/helpers/drive.ts goto $frontend_url/"
