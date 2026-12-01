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
    subprocess.run(
        ['uv', 'build', '--wheel', '--out-dir', str(dist), str(source)],
        capture_output=True,
        check=True,
    )
    return next(dist.glob('*.whl'))


def _install(wheel: Path, tools: Path) -> Path:
    """Install `wheel` as the user guide documents, into a tool dir under `tools`."""
    environment = os.environ.copy()
    environment['UV_TOOL_DIR'] = str(tools / 'tools')
    environment['UV_TOOL_BIN_DIR'] = str(tools / 'bin')
    # Resolve from the wheel's metadata only, ignoring the checkout's lockfile.
    result = subprocess.run(
        ['uv', 'tool', 'install', str(wheel)],
        cwd=tools,
        env=environment,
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
    environment = os.environ.copy()
    environment['HOME'] = str(home)
    environment['XDG_DATA_HOME'] = str(home / '.local' / 'share')
    environment['PYTHONUTF8'] = '1'
    environment.pop('VIRTUAL_ENV', None)
    environment.pop('DATABASE_URL', None)
    if database is not None:
        environment['DATABASE_URL'] = f'sqlite:///{database}'
    return environment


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


def _default_database(home: Path) -> Path:
    if sys.platform == 'darwin':
        return home / 'Library' / 'Application Support' / 'habit' / 'habits.db'
    return home / '.local' / 'share' / 'habit' / 'habits.db'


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
    first, second = tmp_path / 'first', tmp_path / 'second'
    first.mkdir()
    second.mkdir()

    _run(habit, first, environment, 'settings', '--name', 'Ada')
    _run(habit, first, environment, 'add', 'Read 10 pages', '--every', 'daily')
    assert '+1 XP' in _run(habit, first, environment, 'done', 'Read 10 pages')

    assert 'Ada' in _run(habit, second, environment, 'settings')
    assert '1 completion' in _run(habit, second, environment, 'stats', 'Read 10 pages')
    assert re.search(r'Total\s+1\b', _run(habit, second, environment, 'xp'))
    assert _default_database(tmp_path / 'home').is_file()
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


@per_user_data
@pytest.mark.skipif(shutil.which('cp') is None, reason='cp is not installed')
def test_documented_copy_brings_checkout_history_once(
    habit: Path, tmp_path: Path
) -> None:
    home = tmp_path / 'home'
    checkout_db = tmp_path / 'checkout' / 'local.db'
    checkout_db.parent.mkdir()
    checkout = _environment(home, checkout_db)
    _run(habit, tmp_path, checkout, 'add', 'Read 10 pages', '--every', 'daily')
    _run(habit, tmp_path, checkout, 'done', 'Read 10 pages')
    original = checkout_db.read_bytes()

    # The CLI is closed between commands; copy as the user guide documents.
    destination = _default_database(home)
    destination.parent.mkdir(parents=True)
    subprocess.run(['cp', '-n', str(checkout_db), str(destination)], check=True)

    installed = _environment(home)
    assert '1 completion' in _run(habit, tmp_path, installed, 'stats', 'Read 10 pages')
    assert checkout_db.read_bytes() == original

    _run(habit, tmp_path, installed, 'add', 'Stretch', '--every', 'daily')
    copied = destination.read_bytes()
    # Older coreutils exit non-zero when `-n` skips; either way nothing is overwritten.
    subprocess.run(['cp', '-n', str(checkout_db), str(destination)], check=False)
    assert destination.read_bytes() == copied
    assert 'Stretch' in _run(habit, tmp_path, installed, 'list')


@per_user_data
def test_newer_wheel_keeps_existing_history(tmp_path: Path) -> None:
    older = _build_wheel(tmp_path, '0.0.1')
    newer = _build_wheel(tmp_path, '0.0.2')
    environment = _environment(tmp_path / 'home')
    first, second = tmp_path / 'first', tmp_path / 'second'
    first.mkdir()
    second.mkdir()

    habit = _install(older, tmp_path)
    _run(habit, first, environment, 'settings', '--name', 'Ada')
    _run(habit, first, environment, 'add', 'Read 10 pages', '--every', 'daily')
    _run(habit, first, environment, 'add', 'Stretch', '--every', 'weekly')
    _run(habit, first, environment, 'done', 'Read 10 pages')
    _run(habit, first, environment, 'done', 'Stretch')
    _run(habit, first, environment, 'archive', 'Stretch', '--force')

    assert _install(newer, tmp_path) == habit
    assert _run(habit, second, environment, '--version').strip() == 'v0.0.2'
    assert 'Ada' in _run(habit, second, environment, 'settings')
    active = _run(habit, second, environment, 'list')
    assert 'Read 10 pages' in active
    assert 'Stretch' not in active
    assert 'Stretch' in _run(habit, second, environment, 'list', '--archived')
    assert '1 completion' in _run(habit, second, environment, 'stats', 'Read 10 pages')
    assert '1 completion' in _run(
        habit, second, environment, 'stats', 'Stretch', '--archived'
    )
    assert re.search(r'Total\s+2\b', _run(habit, second, environment, 'xp'))
