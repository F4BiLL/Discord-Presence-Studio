import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from typing import Callable, Optional

DURATION_SECONDS = 15 * 60
STOP_KEY = "q"
PROCESS_POLL_INTERVAL_SECONDS = 0.1
PROCESS_TERMINATION_TIMEOUT_SECONDS = 5
_DURATION_PATTERN = re.compile(r"(\d+)([smh])", re.IGNORECASE)


def parse_duration(value: str) -> int:
    match = _DURATION_PATTERN.fullmatch(value.strip())
    if match is None:
        raise ValueError(
            "Duration must be a positive number followed by s, m, or h (e.g. 30s or 1m)."
        )

    amount = int(match.group(1))
    if amount <= 0:
        raise ValueError("Duration must be greater than zero.")

    unit_seconds = {"s": 1, "m": 60, "h": 3600}
    return amount * unit_seconds[match.group(2).lower()]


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


def _build_exe(temp_dir: Path, game_path: str, quiet: bool = False) -> Path:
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

    command = [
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
    ]
    if quiet:
        subprocess.run(command, check=True, capture_output=True, text=True)
    else:
        subprocess.run(command, check=True)

    shutil.move(str(dist_dir / executable_name), str(executable_path))
    return executable_path


def _stop_key_pressed() -> bool:
    if os.name != "nt":
        return False

    import msvcrt

    if not msvcrt.kbhit():
        return False
    return msvcrt.getwch().lower() == STOP_KEY


def _wait_for_lifecycle(
    process: subprocess.Popen[bytes],
    duration_seconds: int,
    stop_event: Optional[threading.Event] = None,
) -> None:
    deadline = time.monotonic() + duration_seconds
    while process.poll() is None:
        if stop_event is not None and stop_event.is_set():
            return
        if stop_event is None and _stop_key_pressed():
            print(f"\n{STOP_KEY.upper()} pressed; stopping.")
            return

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(PROCESS_POLL_INTERVAL_SECONDS, remaining))


def spoof(
    game_path: str,
    duration_seconds: int = DURATION_SECONDS,
    stop_event: Optional[threading.Event] = None,
    on_started: Optional[Callable[[], None]] = None,
) -> None:
    if os.name != "nt":
        raise OSError("This program is only supported on Windows.")
    if not game_path:
        raise ValueError("Game executable path must not be empty.")
    if duration_seconds <= 0:
        raise ValueError("Duration must be greater than zero.")

    quiet = stop_event is not None or on_started is not None
    with TemporaryDirectory() as temp_dir:
        executable_path = _build_exe(Path(temp_dir), game_path, quiet=quiet)
        if stop_event is not None and stop_event.is_set():
            return

        process = subprocess.Popen(
            [str(executable_path)],
            cwd=str(executable_path.parent),
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        try:
            if on_started is not None:
                on_started()
            if not quiet:
                print(f"Process started for {duration_seconds}s. Press Q to stop manually.")
            _wait_for_lifecycle(process, duration_seconds, stop_event)
        except KeyboardInterrupt:
            print("\nKeyboard interrupt; stopping.")
        finally:
            _terminate(process)

    if not quiet:
        print("\nDone.")
