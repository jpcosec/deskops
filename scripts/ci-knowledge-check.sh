#!/usr/bin/env bash
# Knowledge-integrity checks for a desk, run by CI after pytest.
# usage: scripts/ci-knowledge-check.sh [root]
#
# doctor and the sldb store check gate: the first non-zero exit fails the script.
set -u

root="${1:-.}"
# The interpreter with deskops and sldb installed; tests pass their own (sys.executable).
py="${PYTHON:-python3}"

gate() {
  echo "== $*"
  "$@" || { echo "FAILED: $*" >&2; exit 1; }
}

gate "$py" -m deskops doctor --root "$root"
gate "$py" -m sldb stores check --store "$root/.sldb"
