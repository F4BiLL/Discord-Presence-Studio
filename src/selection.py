import math
import subprocess
import threading
import time
from typing import Optional

from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    ProgressBar,
    Static,
)

from ._games import GAMES
from .spoof import DURATION_SECONDS, parse_duration, spoof


def _game_titles() -> list[str]:
    return sorted(GAMES, key=str.casefold)


def _filter_titles(titles: list[str], query: str) -> list[str]:
    normalized_query = query.strip().casefold()
    return [title for title in titles if normalized_query in title.casefold()]


def _format_duration(duration_seconds: int) -> str:
    if duration_seconds % 3600 == 0:
        return f"{duration_seconds // 3600}h"
    if duration_seconds % 60 == 0:
        return f"{duration_seconds // 60}m"
    return f"{duration_seconds}s"


def _format_clock(duration_seconds: int) -> str:
    hours, remainder = divmod(duration_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours:02}:{minutes:02}:{seconds:02}"
    return f"{minutes:02}:{seconds:02}"


class SpoofApp(App[None]):
    TITLE = "Presence Studio"
    SUB_TITLE = "Discord Activity Spoofer"
    CSS = """
    Screen {
        background: #0b1017;
        color: #e5edf5;
    }
    Header {
        background: #111a24;
        color: #dce8f4;
    }
    Footer {
        background: #111a24;
    }
    #workspace {
        height: 1fr;
        padding: 1 2;
    }
    #masthead {
        height: 5;
        padding: 0 1;
        margin-bottom: 1;
    }
    #brand {
        height: 2;
        color: #f2f7fc;
        text-style: bold;
    }
    .eyebrow {
        color: #56d6c9;
        text-style: bold;
    }
    #tagline, .muted {
        color: #9cabb9;
    }
    #dashboard {
        height: 1fr;
        min-height: 14;
    }
    .card {
        height: 1fr;
        padding: 1 2;
        border: round #263748;
        background: #111923;
    }
    #catalog-card {
        width: 3fr;
        margin-right: 1;
    }
    #control-card {
        width: 2fr;
        overflow-y: auto;
        padding: 0 2;
    }
    #selected-card {
        height: auto;
        padding: 0 1;
        margin-top: 1;
        border: round #28534f;
        background: #0d1b20;
    }
    #selected-label {
        color: #80a9a5;
        text-style: bold;
    }
    #game-search, #duration-input {
        margin: 1 0;
        border: tall #2d4154;
        background: #0c131b;
    }
    #game-results {
        height: 1fr;
        min-height: 6;
        border: round #263748;
        background: #0c131b;
    }
    #game-results > ListItem {
        padding: 0 1;
    }
    #game-results > ListItem.--highlight {
        background: #173a42;
        color: #f4fffe;
    }
    #feedback, #duration-error {
        height: 2;
        margin-top: 1;
        color: #56d6c9;
    }
    #duration-error.error {
        color: #ff8b82;
    }
    #selected-game {
        height: auto;
        min-height: 1;
        color: #f2f7fc;
        text-style: bold;
    }
    #duration-label {
        margin-top: 1;
    }
    #start-spoof, #stop-spoof {
        width: 100%;
        height: 3;
    }
    #session-card {
        height: auto;
        padding: 0 1;
        margin-top: 1;
        border: round #263748;
        background: #0c131b;
    }
    #session-heading {
        color: #80a9a5;
        text-style: bold;
    }
    #countdown {
        height: 2;
        color: #56d6c9;
        text-style: bold;
        text-align: center;
        content-align: center middle;
    }
    #countdown.invalid {
        color: #f4c66a;
    }
    #progress {
        width: 100%;
        min-width: 0;
        margin: 0;
    }
    #bar {
        width: 1fr;
    }
    #session-status {
        height: auto;
        min-height: 1;
        color: #dce8f4;
    }
    #session-status.status-ready,
    #session-status.status-running {
        color: #56d6c9;
    }
    #session-status.status-pending,
    #session-status.status-stopped {
        color: #f4c66a;
    }
    #session-status.status-error {
        color: #ff8b82;
    }
    #stop-spoof {
        background: #723b42;
    }
    #key-hint {
        height: 1;
        margin-top: 1;
        color: #7f91a2;
    }
    Button {
        margin-top: 1;
    }
    .compact-height #workspace {
        padding: 0 1;
    }
    .compact-height #masthead {
        height: 3;
        padding: 0 1;
        margin-bottom: 0;
    }
    .compact-height #brand {
        height: 1;
    }
    .compact-height #tagline,
    .compact-height #key-hint {
        display: none;
    }
    .compact-height .card {
        padding: 0 1;
    }
    .compact-height #selected-card {
        padding: 0;
        margin-top: 0;
        border: none;
        background: transparent;
    }
    .compact-height #selected-label,
    .compact-height #session-heading {
        display: none;
    }
    .compact-height #selected-game {
        min-height: 1;
        padding-top: 0;
    }
    .compact-height #duration-label,
    .compact-height #game-search,
    .compact-height #duration-input,
    .compact-height Button {
        margin-top: 0;
        margin-bottom: 0;
    }
    .compact-height #session-card {
        padding: 0;
        margin-top: 0;
        border: none;
        background: transparent;
    }
    .compact-height #session-status {
        min-height: 1;
    }
    .compact-height #countdown {
        height: 2;
    }
    .compact-height #progress {
        margin: 0;
    }
    """
    BINDINGS = [
        ("ctrl+c", "stop_or_quit", "Stop / quit"),
        ("escape", "focus_search", "Search"),
    ]

    def __init__(
        self,
        duration_seconds: Optional[int] = None,
        game: Optional[str] = None,
    ) -> None:
        super().__init__()
        self._fallback_duration_seconds = (
            duration_seconds if duration_seconds is not None else DURATION_SECONDS
        )
        self._duration_seconds = self._fallback_duration_seconds
        self._visible_titles = _game_titles()
        normalized_game = game.strip().casefold() if game is not None else None
        self._selected_title = next(
            (
                title
                for title in self._visible_titles
                if title.casefold() == normalized_game
            ),
            None,
        )
        self._game_error = (
            f"Game '{game}' not found. Choose a title above."
            if game is not None and self._selected_title is None
            else None
        )
        self._phase = "idle"
        self._stop_event = threading.Event()
        self._deadline: Optional[float] = None
        self._session_started = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with Vertical(id="workspace"):
            with Vertical(id="masthead"):
                yield Static("PRESENCE STUDIO by F4BiLL", id="brand")
                yield Static(
                    "DISCORD ACTIVITY SPOOFER",
                    classes="eyebrow",
                )
                yield Static(
                    "Pick a title, set a duration, and start spoofing.",
                    id="tagline",
                )
            with Horizontal(id="dashboard"):
                with Vertical(id="catalog-card", classes="card"):
                    yield Static("ACTIVITY LIBRARY", classes="eyebrow")
                    yield Static("Search or browse titles sorted A → Z.", classes="muted")
                    yield Input(
                        placeholder="Type to filter by game title…",
                        id="game-search",
                    )
                    yield ListView(
                        *[
                            ListItem(Label(title), id=f"game-{index}")
                            for index, title in enumerate(self._visible_titles)
                        ],
                        initial_index=(
                            self._visible_titles.index(self._selected_title)
                            if self._selected_title is not None
                            else None
                        ),
                        id="game-results",
                    )
                    yield Static(
                        self._game_error
                        or f"{len(self._visible_titles)} titles · Enter selects top match",
                        id="feedback",
                    )
                with VerticalScroll(id="control-card", classes="card"):
                    yield Static("SESSION CONTROL", classes="eyebrow")
                    with Vertical(id="selected-card"):
                        yield Static("SELECTED ACTIVITY", id="selected-label")
                        yield Static(
                            self._selected_title or "No game selected",
                            id="selected-game",
                        )
                    yield Static(
                        "SESSION LENGTH",
                        classes="eyebrow",
                        id="duration-label",
                    )
                    yield Input(
                        value="",
                        placeholder="Duration (e.g. 30s, 15m or 1h)",
                        id="duration-input",
                    )
                    yield Static("", id="duration-error")
                    yield Button(
                        "Start activity",
                        id="start-spoof",
                        variant="primary",
                        disabled=self._selected_title is None,
                    )
                    yield Button(
                        "Stop activity",
                        id="stop-spoof",
                    )
                    with Vertical(id="session-card"):
                        yield Static("SESSION STATUS", id="session-heading")
                        yield Static(
                            "Ready when you are.",
                            id="session-status",
                            classes="status-ready",
                        )
                        yield Static(
                            f"{_format_clock(self._fallback_duration_seconds)} planned",
                            id="countdown",
                        )
                        yield ProgressBar(
                            total=100,
                            show_percentage=False,
                            show_eta=False,
                            id="progress",
                        )
                    yield Static(
                        "Enter select · Q quit · Ctrl+C stop",
                        id="key-hint",
                    )
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(1, self._update_countdown)
        self._set_compact_layout(self.size.height)
        self.query_one("#stop-spoof", Button).display = False
        self.query_one("#duration-error", Static).display = False
        self.query_one("#game-search", Input).focus()

    def on_resize(self, event) -> None:
        self._set_compact_layout(event.size.height)

    def _set_compact_layout(self, height: int) -> None:
        self.set_class(height < 30, "compact-height")

    def on_key(self, event) -> None:
        if event.key.lower() != "q":
            return
        focused = self.focused
        if self._phase != "running" and isinstance(focused, Input):
            return
        event.stop()
        self.action_stop_or_quit()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "start-spoof":
            self._start_from_input()
        elif event.button.id == "stop-spoof":
            self._request_stop()

    async def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "duration-input":
            self.query_one("#duration-error", Static).display = False
            self._update_duration_preview(event.value)
            return
        if event.input.id != "game-search":
            return
        self._visible_titles = _filter_titles(_game_titles(), event.value)
        results = self.query_one("#game-results", ListView)
        await results.clear()
        await results.extend(
            ListItem(Label(title), id=f"game-{index}")
            for index, title in enumerate(self._visible_titles)
        )
        self._set_selected_title(
            self._visible_titles[0] if self._visible_titles else None
        )
        if self._visible_titles:
            self.query_one("#feedback", Static).update(
                f"{len(self._visible_titles)} title(s) · Enter selects top match"
            )
        else:
            self.query_one("#feedback", Static).update(
                "No matches. Try a different title."
            )

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "game-search":
            if self._visible_titles:
                self._set_selected_title(self._visible_titles[0])
                self.query_one("#duration-input", Input).focus()
        elif event.input.id == "duration-input":
            self._start_from_input()

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        self._select_list_item(event.list_view, event.item)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        self._select_list_item(event.list_view, event.item)

    def action_focus_search(self) -> None:
        search = self.query_one("#game-search", Input)
        if search.value:
            search.value = ""
        search.focus()

    def action_stop_or_quit(self) -> None:
        if self._phase == "running":
            self._request_stop()
        else:
            self.exit()

    def _select_list_item(
        self, list_view: ListView, item: Optional[ListItem]
    ) -> None:
        if list_view.id != "game-results" or item is None or item.id is None:
            return
        index = int(item.id.removeprefix("game-"))
        if index < len(self._visible_titles):
            self._set_selected_title(self._visible_titles[index])

    def _set_selected_title(self, title: Optional[str]) -> None:
        self._selected_title = title
        self.query_one("#selected-game", Static).update(
            title or "No matching games"
        )
        self.query_one("#start-spoof", Button).disabled = title is None

    def _update_duration_preview(self, value: str) -> None:
        if not value.strip():
            duration_seconds = self._fallback_duration_seconds
        else:
            try:
                duration_seconds = parse_duration(value)
            except ValueError:
                preview = self.query_one("#countdown", Static)
                preview.update("Invalid duration")
                preview.add_class("invalid")
                return

        preview = self.query_one("#countdown", Static)
        preview.remove_class("invalid")
        preview.update(f"{_format_clock(duration_seconds)} planned")

    def _start_from_input(self) -> None:
        if self._selected_title is None:
            self.query_one("#feedback", Static).update("Choose a game before starting.")
            return
        value = self.query_one("#duration-input", Input).value.strip()
        if value:
            try:
                duration_seconds = parse_duration(value)
            except ValueError as error:
                label = self.query_one("#duration-error", Static)
                label.update(str(error))
                label.add_class("error")
                label.display = True
                return
        else:
            duration_seconds = self._fallback_duration_seconds

        error_label = self.query_one("#duration-error", Static)
        error_label.remove_class("error")
        error_label.display = False
        self._duration_seconds = duration_seconds
        self._start_session()

    def _start_session(self) -> None:
        if self._selected_title is None or self._phase == "running":
            return
        self._stop_event.clear()
        self._deadline = None
        self._session_started = False
        self._phase = "running"
        self._set_session_status(
            "Building the temporary activity helper…",
            "pending",
        )
        self.query_one("#countdown", Static).update("Preparing…")
        self.query_one("#progress", ProgressBar).update(progress=0)
        self.query_one("#game-search", Input).disabled = True
        self.query_one("#game-results", ListView).disabled = True
        self.query_one("#duration-input", Input).disabled = True
        self.query_one("#start-spoof", Button).display = False
        self.query_one("#stop-spoof", Button).display = True
        self._run_spoof_worker(
            GAMES[self._selected_title],
            self._duration_seconds,
        )

    def _request_stop(self) -> None:
        if self._phase != "running" or self._stop_event.is_set():
            return
        self._update_countdown()
        self._stop_event.set()
        self._set_session_status("Stopping activity…", "stopped")
        self.query_one("#stop-spoof", Button).disabled = True

    @work(thread=True, exclusive=True)
    def _run_spoof_worker(self, game_path: str, duration_seconds: int) -> None:
        def on_started() -> None:
            self.call_from_thread(self._on_session_started)

        try:
            spoof(
                game_path,
                duration_seconds,
                stop_event=self._stop_event,
                on_started=on_started,
            )
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
            if isinstance(error, subprocess.CalledProcessError):
                message = (error.stderr or error.stdout or str(error)).strip()
            else:
                message = str(error)
            self.call_from_thread(self._on_session_finished, message)
        else:
            self.call_from_thread(self._on_session_finished, "")

    def _on_session_started(self) -> None:
        self._session_started = True
        if self._stop_event.is_set():
            return
        self._deadline = time.monotonic() + self._duration_seconds
        self._set_session_status("Activity is live", "running")
        self._update_countdown()

    def _on_session_finished(self, error: str) -> None:
        self._phase = "finished"
        self._deadline = None
        self.query_one("#game-search", Input).disabled = False
        self.query_one("#game-results", ListView).disabled = False
        self.query_one("#duration-input", Input).disabled = False
        self.query_one("#start-spoof", Button).display = True
        self.query_one("#stop-spoof", Button).display = False
        self.query_one("#stop-spoof", Button).disabled = False

        if error:
            self._set_session_status(
                f"Could not start activity: {error}",
                "error",
            )
            if not self._session_started:
                self.query_one("#countdown", Static).update("Not started")
        elif self._stop_event.is_set():
            message = (
                "Activity stopped."
                if self._session_started
                else "Stopped before the activity started."
            )
            self._set_session_status(message, "stopped")
            if not self._session_started:
                self.query_one("#countdown", Static).update("Not started")
        else:
            self._set_session_status("Session complete.", "ready")
            if self._session_started:
                self.query_one("#countdown", Static).update("00:00")
                self.query_one("#progress", ProgressBar).update(progress=100)
            else:
                self.query_one("#countdown", Static).update("Not started")

    def _update_countdown(self) -> None:
        if (
            self._phase != "running"
            or self._deadline is None
            or self._stop_event.is_set()
        ):
            return
        remaining = max(0, math.ceil(self._deadline - time.monotonic()))
        self.query_one("#countdown", Static).update(
            f"{_format_clock(remaining)} remaining"
        )
        elapsed = self._duration_seconds - remaining
        progress = min(100, max(0, elapsed * 100 / self._duration_seconds))
        self.query_one("#progress", ProgressBar).update(progress=progress)

    def _set_session_status(self, message: str, state: str) -> None:
        status = self.query_one("#session-status", Static)
        status.update(message)
        for class_name in (
            "status-ready",
            "status-running",
            "status-pending",
            "status-stopped",
            "status-error",
        ):
            status.remove_class(class_name)
        status.add_class(f"status-{state}")


def main(duration_seconds: Optional[int] = None, game: Optional[str] = None) -> None:
    SpoofApp(duration_seconds, game).run()
