from pathlib import Path, PureWindowsPath
from unittest.mock import patch

import pytest

from src._games import GAMES
from src.spoof import _build_exe


def create_dist_output(command: list[str], check: bool) -> None:
    dist_dir = Path(command[command.index("--distpath") + 1])
    executable_name = command[command.index("--name") + 1]

    dist_dir.mkdir(parents=True, exist_ok=True)
    (dist_dir / executable_name).write_bytes(b"test executable")


@pytest.mark.parametrize("game, game_path", GAMES.items())
def test_builds_executable_at_configured_game_path(game: str, game_path: str, tmp_path: Path) -> None:
    with patch("src.spoof.subprocess.run", side_effect=create_dist_output):
        relative_parts = PureWindowsPath(game_path).parts[1:]
        expected_path = Path(tmp_path, "helper", *relative_parts)

        executable_path = _build_exe(tmp_path, game_path)

        assert executable_path == expected_path
        assert executable_path.is_file()
        assert executable_path.read_bytes() == b"test executable"
