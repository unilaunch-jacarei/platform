#!/usr/bin/env bash
# Roda o TLC sobre o modelo das sessões de trabalho, uma invariante por execução.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$here/../../.." && pwd)"
jar="$repo_root/.runtime/formal/tla2tools-1.8.0.jar"
work="$repo_root/.runtime/formal/last-run"
tla_url="https://github.com/tlaplus/tlaplus/releases/download/v1.8.0/tla2tools.jar"
tla_sha="f2f243b0a8207e164e7291ef14d0c1fae7be9c7ff00f3b613a72fc407ac4e22a"

invariants=(OnlyOneActive EndedAfterLastSignal DurationMatchesSpan)

if [ ! -f "$jar" ]; then
  mkdir -p "$(dirname "$jar")"
  echo "baixando TLA+ 1.8.0 para $jar"
  curl -sSL -o "$jar.tmp" "$tla_url"
  echo "$tla_sha  $jar.tmp" | sha256sum -c - >/dev/null \
    || { echo "ERRO: checksum do tla2tools.jar não confere." >&2; rm -f "$jar.tmp"; exit 1; }
  mv "$jar.tmp" "$jar"
fi

rm -rf "$work"
mkdir -p "$work/spec" "$work/metadir"

cp "$here/spec/WorkSessions.tla" "$work/spec/"

failed=()
for invariant in "${invariants[@]}"; do
  awk -v inv="$invariant" '
    /^INVARIANTS$/ { print; print "  " inv; skip = 1; next }
    skip && /^  / { next }
    { skip = 0; print }
  ' "$here/spec/WorkSessions.cfg" > "$work/spec/$invariant.cfg"

  if java -cp "$jar" tlc2.TLC \
      -config "$work/spec/$invariant.cfg" \
      -metadir "$work/metadir/$invariant" \
      -workers 1 -deadlock \
      "$work/spec/WorkSessions.tla" >"$work/$invariant.log" 2>&1; then
    echo "PASSOU $invariant"
  else
    echo "FALHOU $invariant -> $work/$invariant.log"
    failed+=("$invariant")
  fi
done

echo
if [ "${#failed[@]}" -eq 0 ]; then
  echo "modelo satisfaz as ${#invariants[@]} invariantes."
  exit 0
fi

# Achados já rastreados numa issue que o CI tolera até a correção. Qualquer outra falha bloqueia.
allowed="${VERIFY_ALLOW_FINDINGS:-}"
unexpected=()
for invariant in "${failed[@]}"; do
  case " $allowed " in
    *" $invariant "*) ;;
    *) unexpected+=("$invariant") ;;
  esac
done

if [ "${#unexpected[@]}" -eq 0 ]; then
  echo "modelo viola ${#failed[@]} invariante(s), todas achados conhecidos: ${failed[*]}."
  echo "Trace em $work."
  exit 0
fi

echo "modelo viola ${#unexpected[@]} invariante(s) inesperada(s): ${unexpected[*]}."
echo "Trace em $work."
exit 1
