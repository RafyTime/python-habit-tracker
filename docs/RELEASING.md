# Releasing

Releases are published by hand. Each one is a versioned GitHub Release with
the `habit` wheel attached. Users install that wheel as described in the
[user guide](USER_GUIDE.md#install-a-release).

1. Bump `version` in `pyproject.toml`, run `uv lock`, and commit. `habit
   --version` reads this value from the package metadata.

2. From a clean checkout of that commit, run the checks and build the wheel:

   ```bash
   uv run scripts/quality.py
   rm -rf dist
   uv build --wheel
   ```

3. Smoke-test the exact wheel you will attach. Install it into a throwaway
   uv tool directory, with a throwaway database, from outside the checkout:

   ```bash
   wheel="$PWD/$(ls dist/*.whl)"
   tmp="$(mktemp -d)"
   cd "$tmp"
   UV_TOOL_DIR="$tmp/tools" UV_TOOL_BIN_DIR="$tmp/bin" uv tool install "$wheel"
   export DATABASE_URL="sqlite:///$tmp/habits.db"
   bin/habit --help     # shows usage
   bin/habit --version  # vX.Y.Z
   bin/habit today      # shows "No habits yet."
   unset DATABASE_URL
   cd - && rm -rf "$tmp"
   ```

   `uv tool install` resolves dependencies from the wheel's metadata, not
   `uv.lock`, so this catches dependency ranges that the checkout tests miss.

4. Push the commit, then publish the release with the wheel attached. `gh`
   creates the tag on the default branch unless you pass `--target`:

   ```bash
   gh release create vX.Y.Z dist/*.whl --title vX.Y.Z --notes "..."
   ```
