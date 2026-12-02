import argparse

from src.selection import main as start_program
from src.spoof import parse_duration


def main() -> None:
    parser = argparse.ArgumentParser(description="Start a temporary helper process.")
    parser.add_argument(
        "--duration",
        type=parse_duration,
        metavar="TIME",
        help="maximum runtime, such as 30s, 1m, or 1h",
    )
    args = parser.parse_args()
    start_program(args.duration)


if __name__ == "__main__":
    main()
