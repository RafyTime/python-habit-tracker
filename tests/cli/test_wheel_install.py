"""Install the built wheel with uv and run the `habit` command outside the checkout."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Distinct from the checkout's version so the assertion proves it comes from metadata.
WHEEL_VERSION = '0.0.0.post1'

pytestmark = pytest.mark.skipif(
    shutil.which('uv') is None, reason='uv is not installed'
)


def _build_wheel(tmp_path: Path) -> Path:
    source = tmp_path / 'source'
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
            f'version = "{WHEEL_VERSION}"',
            pyproject,
            count=1,
            flags=re.M,
        ),
        encoding='utf-8',
    )
    dist = tmp_path / 'dist'
    subprocess.run(
        ['uv', 'build', '--wheel', '--out-dir', str(dist), str(source)],
        capture_output=True,
        check=True,
    )
    return next(dist.glob('*.whl'))


@pytest.fixture(scope='module')
def habit(tmp_path_factory: pytest.TempPathFactory) -> Path:
    tmp_path = tmp_path_factory.mktemp('wheel')
    wheel = _build_wheel(tmp_path)
    environment = os.environ.copy()
    environment['UV_TOOL_DIR'] = str(tmp_path / 'tools')
    environment['UV_TOOL_BIN_DIR'] = str(tmp_path / 'bin')
    # Resolve from the wheel's metadata only, ignoring the checkout's lockfile.
    result = subprocess.run(
        ['uv', 'tool', 'install', str(wheel)],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return tmp_path / 'bin' / 'habit'


def _run(habit: Path, cwd: Path, database: Path, *args: str) -> str:
    environment = os.environ.copy()
    environment['DATABASE_URL'] = f'sqlite:///{database}'
    environment['PYTHONUTF8'] = '1'
    environment.pop('VIRTUAL_ENV', None)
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


def test_installed_habit_runs_outside_the_checkout(habit: Path, tmp_path: Path) -> None:
    database = tmp_path / 'habits.db'
    assert 'Usage' in _run(habit, tmp_path, database, '--help')
    assert _run(habit, tmp_path, database, '--version').strip() == f'v{WHEEL_VERSION}'
    assert 'No habits' in _run(habit, tmp_path, database, 'today')
