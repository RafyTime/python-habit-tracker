# Releasing

Each release is a versioned GitHub Release with the `habit` wheel attached.
Users install that wheel as described in the
[user guide](USER_GUIDE.md#install-a-release).

The release tag is the version. `pyproject.toml` has no version number:
hatch-vcs reads it from the latest `vX.Y.Z` tag at build time, and
`habit --version` reads it from the package metadata. Builds between releases
get a development version such as `0.1.1.dev3+g5860b7d`.

## Publish with the workflow

1. Merge the changes you want to release into `main`.
2. In GitHub, open **Actions → Release → Run workflow** on `main`.
3. Choose which part of the latest tag to increase: `patch`, `minor`, or
   `major`. With no release yet, `minor` publishes `v0.1.0`.
4. Leave **dry run** checked to build and smoke-test without publishing. The
   run summary shows the version it would release. Run it again unchecked to
   publish.

The workflow runs the quality gates, builds the wheel with the chosen version,
and runs `scripts/smoke-wheel.sh`. That script installs the wheel with
`uv tool install` into a throwaway tool directory, with a throwaway database,
and checks `habit --help`, `habit --version`, and that `habit today` creates a
fresh Profile. uv resolves dependencies from the wheel's metadata, not
`uv.lock`, so this catches dependency ranges that the checkout tests miss.
Only then does it tag the commit it built and publish the release.

## Publish by hand

If the workflow is unavailable, do the same steps from a clean checkout of
`main`, with `vX.Y.Z` as the next version:

```bash
uv run scripts/quality.py && rm -rf dist &&
  SETUPTOOLS_SCM_PRETEND_VERSION=X.Y.Z uv build --wheel &&
  scripts/smoke-wheel.sh dist/*.whl X.Y.Z &&
  gh release create vX.Y.Z dist/*.whl --target "$(git rev-parse HEAD)" \
    --title vX.Y.Z --generate-notes
```
