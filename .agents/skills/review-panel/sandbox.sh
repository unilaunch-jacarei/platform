#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "usage: sandbox.sh add <angle> | remove-all   (run from the reviewed checkout)" >&2
  exit 2
}

checkout=$(git rev-parse --show-toplevel)
slug=$(basename "$checkout")
root=${TMPDIR:-/tmp}/review-panel/$slug

case "${1:-}" in
  add)
    [ $# -eq 2 ] || usage
    angle=$2
    path=$root/$angle
    [ ! -e "$path" ] || { echo "$path exists; run remove-all first" >&2; exit 1; }
    mkdir -p "$root"
    git -C "$checkout" worktree add -q --detach "$path" HEAD
    # Carries the uncommitted part of the review scope, untracked files included.
    git -C "$checkout" diff HEAD --binary | git -C "$path" apply --allow-empty
    git -C "$checkout" ls-files --others --exclude-standard -z |
      (cd "$checkout" && xargs -0 -r cp --parents -t "$path")
    echo "$path"
    ;;
  remove-all)
    [ $# -eq 1 ] || usage
    for path in "$root"/*/; do
      [ -d "$path" ] || continue
      git -C "$checkout" worktree remove --force "$path"
    done
    rm -rf "$root"
    ;;
  *) usage ;;
esac
