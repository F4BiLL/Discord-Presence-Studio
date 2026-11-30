import os
import shutil
import subprocess
import sys
import time
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory

DURATION_SECONDS = 30
PROCESS_TERMINATION_TIMEOUT_SECONDS = 5


def _terminate(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return

    result = subprocess.run(
        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
        capture_output=True,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode != 0 and process.poll() is None:
        message = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(
            f"Could not terminate helper process tree (exit code "
            f"{result.returncode}): {message}"
        )

    process.wait(timeout=PROCESS_TERMINATION_TIMEOUT_SECONDS)


def _build_exe(temp_dir: Path, game_path: str) -> Path:
    windows_path = PureWindowsPath(game_path)
    if windows_path.drive or ".." in windows_path.parts:
        raise ValueError("Game executable path must be relative to its game root.")

    relative_parts = windows_path.parts[1:] if windows_path.root else windows_path.parts
    if not relative_parts:
        raise ValueError("Game executable path must include a file name.")

    helper_dir = temp_dir / "helper"
    helper_dir.mkdir(parents=True, exist_ok=True)
    executable_name = relative_parts[-1]
    executable_path = helper_dir.joinpath(*relative_parts)
    executable_path.parent.mkdir(parents=True, exist_ok=True)
    dist_dir = temp_dir / "dist"
    source_path = Path(__file__).with_name("_do_nothing.py")

    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onefile",
            "--windowed",
            "--clean",
            "--name",
            executable_name,
            "--distpath",
            str(dist_dir),
            "--workpath",
            str(temp_dir / "build"),
            "--specpath",
            str(temp_dir / "spec"),
            str(source_path),
        ],
        check=True,
    )

    shutil.move(str(dist_dir / executable_name), str(executable_path))
    return executable_path


def spoof(game_path: str) -> None:
    if os.name != "nt":
        raise OSError("This program is only supported on Windows.")
    if not game_path:
        raise ValueError("Game executable path must not be empty.")

    with TemporaryDirectory() as temp_dir:
        executable_path = _build_exe(Path(temp_dir), game_path)

        process = subprocess.Popen(
            [str(executable_path)],
            cwd=str(executable_path.parent),
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        print("Process started.")
        time.sleep(DURATION_SECONDS)
        _terminate(process)

    print("\nDone.")
