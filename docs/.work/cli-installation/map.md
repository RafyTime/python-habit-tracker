# CLI installation and updates

[Spec](spec.md)

## Tasks

1. [Install a working habit command with uv](tasks/01-install-with-uv.md) can start immediately.
2. [Open the same Habit history from any directory](tasks/02-stable-habit-history.md) depends on 01.
3. [Install and update from GitHub Releases](tasks/03-install-and-update-from-releases.md) depends on 02.

## Decisions

- [Use a stable per-user database for the CLI](../../adr/0001-stable-per-user-database.md)
- Pin SQLModel `<0.0.45` so fresh installs can create a Profile; see [01](tasks/01-install-with-uv.md).
- Default database is `habits.db` under the platformdirs per-user data directory; see [02](tasks/02-stable-habit-history.md).
- Install and update by running `uv tool install` with a release wheel; see [03](tasks/03-install-and-update-from-releases.md).
