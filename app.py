from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.worker import Worker, WorkerState
from textual.widgets import (
    Button,
    Footer,
    Header,
    RichLog,
    Select,
    Static,
    TabbedContent,
    TabPane,
)

if TYPE_CHECKING:
    from compilers import Person


class ProjectApp(App):
    CSS = """
    TabbedContent {
        height: 1fr;
    }

    #start-content {
        height: 1fr;
        padding: 1 2;
    }

    #terminal {
        height: 1fr;
        border: round $primary;
    }

    #statistics-content {
        height: 1fr;
        padding: 1 2;
    }

    #statistics-output {
        height: 1fr;
        margin-top: 1;
    }
    """

    def __init__(self, load_people: Callable[[], list[Person]]) -> None:
        super().__init__()
        self._load_people = load_people
        self._people: list[Person] = []
        self._loading = False

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(id="tabs"):
            with TabPane("Start", id="start"):
                with Vertical(id="start-content"):
                    yield Static("Load the available viewing data to create people.")
                    yield Button("Load data", id="load-data", variant="primary")
                    yield RichLog(id="terminal", wrap=True, markup=False)
            with TabPane("Statistics", id="statistics"):
                with Vertical(id="statistics-content"):
                    yield Select(
                        [],
                        prompt="Load data to choose a person",
                        id="person-select",
                        disabled=True,
                    )
                    yield Static("Person statistics will appear here.", id="statistics-output")
            with TabPane("Other", id="empty"):
                pass
        yield Footer()

    @on(Button.Pressed, "#load-data")
    def start_loading(self) -> None:
        if self._loading:
            return

        self._loading = True
        self.query_one("#tabs", TabbedContent).disabled = True
        self.query_one("#load-data", Button).label = "Loading..."
        self.query_one("#load-data", Button).disabled = True
        self.query_one("#person-select", Select).disabled = True
        self.query_one("#terminal", RichLog).write("Loading source data and creating people...")
        self.run_worker(
            self._load_people,
            name="person_creation",
            thread=True,
            exclusive=True,
            exit_on_error=False,
        )

    @on(Worker.StateChanged)
    def handle_person_creation(self, event: Worker.StateChanged) -> None:
        if event.worker.name != "person_creation":
            return
        if event.state not in {
            WorkerState.SUCCESS,
            WorkerState.ERROR,
            WorkerState.CANCELLED,
        }:
            return

        terminal = self.query_one("#terminal", RichLog)
        if event.state is WorkerState.SUCCESS:
            self._people = event.worker.result
            select = self.query_one("#person-select", Select)
            select.set_options(
                [(person.email, index) for index, person in enumerate(self._people)]
            )
            select.disabled = not self._people
            terminal.write(f"Finished creating {len(self._people)} people.")
            self.notify(
                f"Finished creating {len(self._people)} people.",
                title="Data loading complete",
                severity="information",
            )
        elif event.state is WorkerState.ERROR:
            error = event.worker.error
            terminal.write(f"ERROR: Data loading failed: {error!r}")
            self.notify(
                f"Data loading failed: {error!r}",
                title="Data loading failed",
                severity="error",
                timeout=10,
            )
        else:
            terminal.write("Person creation was cancelled.")
            self.notify(
                "Person creation was cancelled.",
                title="Data loading cancelled",
                severity="warning",
            )

        self._loading = False
        self.query_one("#tabs", TabbedContent).disabled = False
        button = self.query_one("#load-data", Button)
        button.label = "Load data"
        button.disabled = bool(self._people)

    @on(Select.Changed, "#person-select")
    def show_person_statistics(self, event: Select.Changed) -> None:
        if self._loading or not isinstance(event.value, int):
            return

        person = self._people[event.value]
        average_watch_time = person.average_watch_time
        average_text = (
            f"{average_watch_time:.2f}"
            if average_watch_time is not None
            else "Unavailable"
        )

        frequent_tags = person.frequent_tags or []
        frequent_tags_text = (
            ", ".join(f"{tag} ({count})" for tag, count in frequent_tags)
            or "None"
        )

        shared_tags: list[str] = []
        if frequent_tags:
            for other in self._people:
                if other is person or not other.frequent_tags:
                    continue
                for email, tags in person.get_shared_tags(other).items():
                    if tags:
                        shared_tags.append(f"{email}: {', '.join(tags)}")

        shared_tags_text = "\n".join(shared_tags) or "None"
        self.query_one("#statistics-output", Static).update(
            f"Person: {person.email}\n"
            f"Average watch time: {average_text}\n"
            f"Total videos: {person.get_total_video_count()}\n"
            f"Frequent tags: {frequent_tags_text}\n"
            f"Tags shared with others:\n{shared_tags_text}"
        )
