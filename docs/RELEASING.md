# Releasing

Releases are published by hand. Each one is a versioned GitHub Release with
the `habit` wheel attached. Users install that wheel as described in the
[user guide](USER_GUIDE.md#install-a-release).

1. Bump `version` in `pyproject.toml`, run `uv lock`, and commit. `habit
   --version` reads this value from the package metadata.

2. From a clean checkout of that commit, run the checks and build the wheel:

   ```bash
   uv run scripts/quality.py && rm -rf dist && uv build --wheel
   ```

3. Smoke-test the exact wheel you will attach. Install it into a throwaway
   uv tool directory, with a throwaway database, from outside the checkout:

   ```bash
   wheel="$(realpath dist/*.whl)"
   tmp="$(mktemp -d)"
   # The subshell stops at the first failure and keeps your shell unchanged.
   (
     set -euo pipefail
     test -f "$wheel"  # exactly one wheel in dist/
     cd "$tmp"
     export UV_TOOL_DIR="$tmp/tools" UV_TOOL_BIN_DIR="$tmp/bin"
     export DATABASE_URL="sqlite:///$tmp/habits.db"
     uv tool install "$wheel"
     bin/habit --help     # shows usage
     bin/habit --version  # vX.Y.Z
     bin/habit today      # shows "No habits yet."
     echo "Smoke test passed"
   )
   rm -rf "$tmp"
   ```

   Continue only if it prints `Smoke test passed`.

   `uv tool install` resolves dependencies from the wheel's metadata, not
   `uv.lock`, so this catches dependency ranges that the checkout tests miss.

4. Push the commit, then publish the release with the wheel attached.
   `--target` tags the commit you built, not whatever the default branch
   points to by then:

   ```bash
   gh release create vX.Y.Z dist/*.whl --target "$(git rev-parse HEAD)" \
     --title vX.Y.Z --notes "..."
   ```
