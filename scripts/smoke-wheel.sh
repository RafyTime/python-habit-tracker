#!/usr/bin/env bash
# Install a built wheel the way users do and check the installed `habit`.
# Usage: scripts/smoke-wheel.sh <wheel> <expected-version>
set -euo pipefail

if [[ $# -ne 2 || ! -f $1 ]]; then
  echo "usage: $0 <wheel> <expected-version>" >&2
  exit 2
fi
wheel="$(realpath "$1")"
expected="v$2"

# Throwaway tool dir and database, outside the checkout, so uv resolves
# dependencies from the wheel's metadata and no real data is touched.
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
export UV_TOOL_DIR="$tmp/tools" UV_TOOL_BIN_DIR="$tmp/bin"
export DATABASE_URL="sqlite:///$tmp/habits.db"

uv tool install --quiet "$wheel"
bin/habit --help > /dev/null
actual="$(bin/habit --version)"
if [[ $actual != "$expected" ]]; then
  echo "habit --version printed $actual, expected $expected" >&2
  exit 1
fi
bin/habit today | grep -q 'No habits yet' || {
  echo 'habit today did not initialize a fresh Profile' >&2
  exit 1
}
echo "Smoke test passed: $actual"
