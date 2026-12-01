# 01. Install a working habit command with uv

Type: task
Status: done
Blocked by: none

## What to build

Make the packaged `habit` command installable with uv and usable outside the checkout. A fresh installation can initialize a Profile and report the version of the package it is running.

## Acceptance criteria

- [ ] A wheel built with the existing packaging setup installs as `habit` in an isolated uv tool environment using only the wheel's dependency metadata.
- [ ] From outside the checkout, `habit --help` runs and `habit --version` matches the wheel's version.
- [ ] With an explicit temporary SQLite database, `habit today` initializes a Profile and displays the empty habit list.
- [ ] Relevant existing CLI checks pass.

## Answer

`habit --version` reads the version from package metadata. SQLModel is pinned to `<0.0.45` because 0.0.45 rejects the naive datetimes stored at Profile creation; that range also keeps SQLAlchemy below 2.1. `tests/cli/test_wheel_install.py` builds the wheel, installs it in an isolated uv tool environment, and checks help, version, and first-launch Profile creation from outside the checkout.
