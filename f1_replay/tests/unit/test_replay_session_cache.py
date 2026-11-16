"""Cache location policy without depending on the machine running the tests."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from f1_replay.importers import replay_session_cache as cache_module


@pytest.mark.parametrize(
    ('platform', 'appdata', 'xdg', 'expected'),
    [
        ('win32', 'roaming', None, 'roaming/F1Replay/cache/fastf1'),
        ('win32', None, None, 'home/AppData/Roaming/F1Replay/cache/fastf1'),
        ('win32', '', None, 'home/AppData/Roaming/F1Replay/cache/fastf1'),
        ('darwin', 'ignored', 'ignored', 'home/Library/Caches/F1Replay/fastf1'),
        ('linux', None, 'xdg', 'xdg/F1Replay/fastf1'),
        ('linux', None, None, 'home/.cache/F1Replay/fastf1'),
        ('linux', None, '', 'home/.cache/F1Replay/fastf1'),
        ('linux', None, 'relative', 'home/.cache/F1Replay/fastf1'),
    ],
)
def test_default_cache_directory(
    monkeypatch, tmp_path, platform, appdata, xdg, expected
):
    monkeypatch.setattr(cache_module, 'sys', SimpleNamespace(platform=platform))
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: tmp_path / 'home'))
    for name, value in (('APPDATA', appdata), ('XDG_CACHE_HOME', xdg)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            environment_value = (
                str(tmp_path / value) if value and value != 'relative' else value
            )
            monkeypatch.setenv(name, environment_value)

    assert cache_module.default_cache_directory() == tmp_path / expected
