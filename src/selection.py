from ._games import GAMES
from .spoof import spoof


def main() -> None:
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
    print(f"\nStarting: {selected_activity}")
    try:
        spoof(GAMES[selected_activity])
    except KeyboardInterrupt:
        print("\nInterrupted.")
