import subprocess
from typing import Optional

from ._games import GAMES
from .spoof import DURATION_SECONDS, parse_duration, spoof


def main(duration_seconds: Optional[int] = None) -> None:
    activities = list(GAMES)

    print("Discord Activity Spoof")
    print("-" * 22)
    for number, activity in enumerate(activities, start=1):
        print(f"{number:>2}. {activity}")
    print(" 0. Exit")

    choice = input("\nSelection: ").strip()
    try:
        number = int(choice)
    except ValueError:
        print("Invalid selection.")
        return

    if number == 0:
        return
    if not 1 <= number <= len(activities):
        print("Invalid selection.")
        return

    selected_activity = activities[number - 1]
    if duration_seconds is None:
        duration_value = input(
            f"\nDuration [{DURATION_SECONDS}s] (e.g. 30s, 1m, 1h): "
        ).strip()
        if duration_value:
            try:
                duration_seconds = parse_duration(duration_value)
            except ValueError as error:
                print(f"\nInvalid duration: {error}")
                return
        else:
            duration_seconds = DURATION_SECONDS

    print(f"\nStarting: {selected_activity} ({duration_seconds}s)")
    try:
        spoof(GAMES[selected_activity], duration_seconds)
    except subprocess.CalledProcessError as error:
        print(f"\nError: PyInstaller failed (exit code {error.returncode}).")
    except ValueError as error:
        print(f"\nError: {error}")
    except RuntimeError as error:
        print(f"\nError: {error}")
    except KeyboardInterrupt:
        print("\nInterrupted.")
