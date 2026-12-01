# 04. Publish releases from a workflow

Type: task
Status: done
Blocked by: 03

## What to build

Replace the hand-run release steps with a manually triggered GitHub Actions workflow on `main`. The maintainer picks a patch, minor, or major bump, and the workflow builds, smoke-tests, and publishes the wheel without anyone editing the version by hand.

## Acceptance criteria

- [x] The release version comes from the latest `vX.Y.Z` tag, not a version number committed to `pyproject.toml`.
- [x] A dry run builds and smoke-tests the wheel without publishing, and it is the default.
- [x] The published tag points at the commit the wheel was built from, and the workflow never pushes commits.
- [x] The workflow and the manual fallback share one smoke-test script.

## Answer

`pyproject.toml` uses `hatch-vcs` with a dynamic version. `.github/workflows/release.yml` runs only on `main`. It computes the next version from the latest tag and the chosen bump, runs the quality gates, builds with `SETUPTOOLS_SCM_PRETEND_VERSION`, runs `scripts/smoke-wheel.sh`, and unless it is a dry run, runs `gh release create --target "$GITHUB_SHA"`. With no tags yet, a `minor` bump publishes `v0.1.0`. The workflow itself only runs on GitHub, so local checks covered actionlint, the version arithmetic, and the build and smoke-test steps.
