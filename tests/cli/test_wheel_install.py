"""Install the built wheel with uv and run the `habit` command outside the checkout."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Distinct from the checkout's version so the assertion proves it comes from metadata.
WHEEL_VERSION = '0.0.0.post1'

pytestmark = pytest.mark.skipif(
    shutil.which('uv') is None, reason='uv is not installed'
)
# Windows resolves AppData through the shell API, which these tests cannot redirect.
per_user_data = pytest.mark.skipif(
    sys.platform == 'win32', reason='per-user data location cannot be isolated'
)


def _build_wheel(tmp_path: Path, version: str = WHEEL_VERSION) -> Path:
    source = tmp_path / f'source-{version}'
    shutil.copytree(
        PROJECT_ROOT / 'src',
        source / 'src',
        ignore=shutil.ignore_patterns('__pycache__'),
    )
    for name in ('README.md', 'LICENSE'):
        shutil.copy(PROJECT_ROOT / name, source / name)
    pyproject = (PROJECT_ROOT / 'pyproject.toml').read_text(encoding='utf-8')
    (source / 'pyproject.toml').write_text(
        re.sub(
            r'^version = ".*"$',
            f'version = "{version}"',
            pyproject,
            count=1,
            flags=re.M,
        ),
        encoding='utf-8',
    )
    dist = tmp_path / f'dist-{version}'
    result = subprocess.run(
        ['uv', 'build', '--wheel', '--out-dir', str(dist), str(source)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return next(dist.glob('*.whl'))


def _child_env(**overrides: str | None) -> dict[str, str]:
    """Copy the current environment, setting overrides and removing `None` ones."""
    environment = os.environ.copy()
    for name, value in overrides.items():
        if value is None:
            environment.pop(name, None)
        else:
            environment[name] = value
    return environment


def _install(wheel: Path, tools: Path) -> Path:
    """Install `wheel` as the user guide documents, into a tool dir under `tools`."""
    # Resolve from the wheel's metadata only, ignoring the checkout's lockfile.
    result = subprocess.run(
        ['uv', 'tool', 'install', str(wheel)],
        cwd=tools,
        env=_child_env(
            UV_TOOL_DIR=str(tools / 'tools'), UV_TOOL_BIN_DIR=str(tools / 'bin')
        ),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return tools / 'bin' / 'habit'


@pytest.fixture(scope='module')
def habit(tmp_path_factory: pytest.TempPathFactory) -> Path:
    tmp_path = tmp_path_factory.mktemp('wheel')
    return _install(_build_wheel(tmp_path), tmp_path)


def _environment(home: Path, database: Path | None = None) -> dict[str, str]:
    """Point the per-user data location at `home` so tests never touch real data."""
    return _child_env(
        HOME=str(home),
        XDG_DATA_HOME=str(home / '.local' / 'share'),
        PYTHONUTF8='1',
        VIRTUAL_ENV=None,
        DATABASE_URL=None if database is None else f'sqlite:///{database}',
    )


def _run(habit: Path, cwd: Path, environment: dict[str, str], *args: str) -> str:
    result = subprocess.run(
        [str(habit), *args],
        cwd=cwd,
        env=environment,
        capture_output=True,
        input='',
        encoding='utf-8',
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def _directories(tmp_path: Path) -> tuple[Path, Path]:
    first, second = tmp_path / 'first', tmp_path / 'second'
    first.mkdir()
    second.mkdir()
    return first, second


def _track_daily_reading(habit: Path, cwd: Path, environment: dict[str, str]) -> None:
    _run(habit, cwd, environment, 'settings', '--name', 'Ada')
    _run(habit, cwd, environment, 'add', 'Read 10 pages', '--every', 'daily')
    assert '+1 XP' in _run(habit, cwd, environment, 'done', 'Read 10 pages')


def _default_database(environment: dict[str, str]) -> Path:
    if sys.platform == 'darwin':
        data = Path(environment['HOME']) / 'Library' / 'Application Support'
    else:
        data = Path(environment['XDG_DATA_HOME'])
    return data / 'habit' / 'habits.db'


def _documented_copy() -> str:
    """The user guide's one-time copy command for this platform."""
    guide = (PROJECT_ROOT / 'docs' / 'USER_GUIDE.md').read_text(encoding='utf-8')
    platform = 'macOS' if sys.platform == 'darwin' else 'Linux'
    block = re.search(rf'```bash\n\s*# {platform}\n(.*?)```', guide, re.S)
    assert block is not None, f'no {platform} copy command in the user guide'
    return block[1]


def test_installed_habit_runs_outside_the_checkout(habit: Path, tmp_path: Path) -> None:
    environment = _environment(tmp_path, tmp_path / 'habits.db')
    assert 'Usage' in _run(habit, tmp_path, environment, '--help')
    assert (
        _run(habit, tmp_path, environment, '--version').strip() == f'v{WHEEL_VERSION}'
    )
    assert 'No habits' in _run(habit, tmp_path, environment, 'today')


@per_user_data
def test_same_history_opens_from_any_directory(habit: Path, tmp_path: Path) -> None:
    environment = _environment(tmp_path / 'home')
    first, second = _directories(tmp_path)

    _track_daily_reading(habit, first, environment)

    assert 'Ada' in _run(habit, second, environment, 'settings')
    assert '1 completion' in _run(habit, second, environment, 'stats', 'Read 10 pages')
    assert re.search(r'Total\s+1\b', _run(habit, second, environment, 'xp'))
    assert _default_database(environment).is_file()
    assert list(first.iterdir()) == list(second.iterdir()) == []


@per_user_data
def test_checkout_env_selects_a_separate_database(habit: Path, tmp_path: Path) -> None:
    environment = _environment(tmp_path / 'home')
    checkout, elsewhere = tmp_path / 'checkout', tmp_path / 'elsewhere'
    checkout.mkdir()
    elsewhere.mkdir()
    (checkout / '.env').write_text(
        'DATABASE_URL=sqlite:///local.db\n', encoding='utf-8'
    )

    _run(habit, checkout, environment, 'add', 'Read 10 pages', '--every', 'daily')

    assert (checkout / 'local.db').is_file()
    assert 'Read 10 pages' in _run(habit, checkout, environment, 'list')
    assert 'No habits' in _run(habit, elsewhere, environment, 'today')


def test_override_in_missing_directory_is_not_created(
    habit: Path, tmp_path: Path
) -> None:
    missing = tmp_path / 'typo' / 'habits.db'
    result = subprocess.run(
        [str(habit), 'today'],
        cwd=tmp_path,
        env=_environment(tmp_path, missing),
        capture_output=True,
        input='',
        encoding='utf-8',
        check=False,
    )
    assert result.returncode != 0
    assert not missing.parent.exists()


@per_user_data
@pytest.mark.skipif(shutil.which('cp') is None, reason='cp is not installed')
def test_documented_copy_brings_checkout_history_once(
    habit: Path, tmp_path: Path
) -> None:
    checkout = tmp_path / 'checkout'
    checkout_db = checkout / 'local.db'
    checkout.mkdir()
    checkout_env = _environment(tmp_path / 'home', checkout_db)
    _run(habit, tmp_path, checkout_env, 'add', 'Read 10 pages', '--every', 'daily')
    _run(habit, tmp_path, checkout_env, 'done', 'Read 10 pages')
    original = checkout_db.read_bytes()

    # A custom XDG_DATA_HOME proves the documented command follows it like the CLI.
    installed_env = _environment(tmp_path / 'home') | {
        'XDG_DATA_HOME': str(tmp_path / 'xdg')
    }
    destination = _default_database(installed_env)
    copy = ['bash', '-c', _documented_copy()]

    # The CLI is closed between commands; copy as the user guide documents.
    subprocess.run(copy, cwd=checkout, env=installed_env, check=True)

    assert '1 completion' in _run(
        habit, tmp_path, installed_env, 'stats', 'Read 10 pages'
    )
    assert checkout_db.read_bytes() == original

    _run(habit, tmp_path, installed_env, 'add', 'Stretch', '--every', 'daily')
    copied = destination.read_bytes()
    # coreutils 9.2-9.4 exit 1 when `-n` skips; other versions exit 0.
    rerun = subprocess.run(
        copy, cwd=checkout, env=installed_env, capture_output=True, text=True
    )
    assert rerun.returncode in (0, 1), rerun.stderr
    assert destination.read_bytes() == copied
    assert 'Stretch' in _run(habit, tmp_path, installed_env, 'list')


@per_user_data
def test_newer_wheel_keeps_existing_history(tmp_path: Path) -> None:
    older = _build_wheel(tmp_path, '0.0.1')
    newer = _build_wheel(tmp_path, '0.0.2')
    environment = _environment(tmp_path / 'home')
    first, second = _directories(tmp_path)

    habit = _install(older, tmp_path)
    _track_daily_reading(habit, first, environment)
    _run(habit, first, environment, 'settings', '--after-action', 'exit')
    _run(habit, first, environment, 'add', 'Stretch', '--every', 'weekly')
    _run(habit, first, environment, 'done', 'Stretch')
    _run(habit, first, environment, 'archive', 'Stretch', '--force')

    assert _install(newer, tmp_path) == habit
    assert _run(habit, second, environment, '--version').strip() == 'v0.0.2'
    preferences = _run(habit, second, environment, 'settings')
    assert 'Ada' in preferences
    assert 'Exit immediately' in preferences
    active = _run(habit, second, environment, 'list')
    assert 'Read 10 pages' in active
    assert 'Stretch' not in active
    assert 'Stretch' in _run(habit, second, environment, 'list', '--archived')
    assert '1 completion' in _run(habit, second, environment, 'stats', 'Read 10 pages')
    assert '1 completion' in _run(
        habit, second, environment, 'stats', 'Stretch', '--archived'
    )
    assert re.search(r'Total\s+2\b', _run(habit, second, environment, 'xp'))
