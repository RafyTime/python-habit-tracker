import sys

import pytest

from src.core.config import default_database_url


@pytest.mark.skipif(sys.platform != 'linux', reason='XDG_DATA_HOME is Linux-only')
def test_relative_xdg_data_home_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    # A relative default would follow the working directory (ADR 0001).
    monkeypatch.setenv('XDG_DATA_HOME', 'relative')
    with pytest.raises(ValueError, match='XDG_DATA_HOME'):
        default_database_url()
