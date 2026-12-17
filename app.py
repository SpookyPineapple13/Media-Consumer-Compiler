from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.worker import Worker, WorkerState
from textual.widgets import (
    Button,
    Collapsible,
    DataTable,
    Footer,
    Header,
    Markdown,
    RichLog,
    Select,
    Static,
    TabbedContent,
    TabPane,
)

# Edit these Markdown blocks to customize the in-app documentation.
STATISTICS_PRODUCTION_MARKDOWN = """## Production

Total videos: Vertical size of the dataframe  
Average Watch time: Average of the entire watch_time column  
Watch time:
* itterates through each row (video)
* if there is a next row (i+1), deltatime = current video timestamp - next video timestamp 
* if deltatime > 10 minutes -> ignore video as possibly left on repeat accidentallys
Watched: Deltawatch time (from Watch time) is > or = the user's provided watch_threshold
* Example: Watched for 4 seconds, Threshold is 3
* 3 is not > 4
* Video was not watched
Frequent tags: 
* sklearn package -> identifies key words "tags"
* collection.Counter package -> identifies frequencies (top 10 are selected by default)
* shared tags -> direct comparisions
"""

ALL_DATA_DOCUMENTATION_MARKDOWN = """## All Data Notes
Almost all data is averaged from the averages in the each Person's data objects

**consent** column is ommited? 
Only those who responded "Yes" to data consent are shown. Anyone who did not consent were 
removed from the data set, and were NOT used in the calculation of average watch time or tag
frequencies.
"""

if TYPE_CHECKING:
    from pandas import DataFrame
    from compilers import AllData, Person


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
        height: auto;
        margin-top: 1;
    }

    #person-data-table {
        height: 1fr;
        min-height: 8;
    }

    #all-data-content {
        height: 1fr;
        padding: 1 2;
    }

    #all-data-output {
        height: auto;
    }

    #all-data-table {
        height: 1fr;
        min-height: 8;
    }
    """

    def __init__(
        self,
        load_people: Callable[[], list[Person]],
        load_all: Callable[[list[Person]], AllData],
        load_responses: Callable
    ) -> None:
        super().__init__()
        self._load_people = load_people
        self._load_all = load_all
        self._load_responses = load_responses
        self._people: list[Person] = []
        self._all_data: AllData | None = None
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
                with VerticalScroll(id="statistics-content"):
                    yield Select(
                        [],
                        prompt="Load data to choose a person",
                        id="person-select",
                        disabled=True,
                    )
                    yield Static("Person statistics will appear here.", id="statistics-output")
                    yield Button(
                        "View selected person's DataFrame",
                        id="show-person-data",
                        disabled=True,
                    )
                    yield DataTable(id="person-data-table", zebra_stripes=True)
                    with Collapsible(
                        title="Person Data documentation",
                        collapsed=True,
                        id="person-data-documentation-group",
                    ):
                        yield Markdown(
                            STATISTICS_PRODUCTION_MARKDOWN,
                            id="statistics-production-documentation",
                        )
            with TabPane("All Data", id="all-data"):
                with Vertical(id="all-data-content"):
                    yield Static("Aggregate data will appear here.", id="all-data-output")
                    yield DataTable(id="all-data-table", zebra_stripes=True)
                    with Collapsible(
                        title="All Data documentation",
                        collapsed=True,
                        id="all-data-documentation-group",
                    ):
                        yield Markdown(
                            ALL_DATA_DOCUMENTATION_MARKDOWN,
                            id="all-data-documentation",
                        )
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
            self._load_data,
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
            self._people, self._all_data = event.worker.result
            select = self.query_one("#person-select", Select)
            select.set_options(
                [(person.email, index) for index, person in enumerate(self._people)]
            )
            select.disabled = not self._people
            self.query_one("#show-person-data", Button).disabled = True
            self.query_one("#person-data-table", DataTable).clear(columns=True)
            self._show_all_data(self._all_data)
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

    def _load_data(self) -> tuple[list[Person], AllData]:
        people = self._load_people()
        return people, self._load_all(people)

    def _show_all_data(self, data: AllData) -> None:
        average_watch_time = data.average_watch_time
        average_text = (
            f"{average_watch_time:.2f}"
            if average_watch_time is not None
            else "Unavailable"
        )
        top_tags = "\n".join(
            f"{tag}: {count}" for tag, count in (data.top_tags or [])
        ) or "None"
        people = "\n".join(person.email for person in data.peeps) or "None"

        self.query_one("#all-data-output", Static).update(
            f"People: {len(data.peeps)}\n"
            f"Average watch time: {average_text}\n"
            f"Top tags:\n{top_tags}\n"
            f"People list:\n{people}"
        )
        self._populate_data_table(
            self.query_one("#all-data-table", DataTable),
            self._load_responses()
        )

    def _populate_data_table(self, table: DataTable, frame: DataFrame) -> None:
        table.clear(columns=True)
        if not len(frame.columns):
            table.add_column("Data")
            table.add_row("No rows to display")
            return

        for index, column in enumerate(frame.columns):
            table.add_column(str(column), key=f"column-{index}")

        if frame.empty:
            table.add_row("No rows to display", *("" for _ in frame.columns[1:]))
            return

        for row in frame.itertuples(index=False, name=None):
            table.add_row(*(str(value) if value is not None else "" for value in row))

    @on(Select.Changed, "#person-select")
    def show_person_statistics(self, event: Select.Changed) -> None:
        if self._loading or not isinstance(event.value, int):
            return

        self.query_one("#show-person-data", Button).disabled = False
        self.query_one("#person-data-table", DataTable).clear(columns=True)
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

    @on(Button.Pressed, "#show-person-data")
    def show_selected_person_dataframe(self) -> None:
        if self._loading:
            return

        selected = self.query_one("#person-select", Select).value
        if not isinstance(selected, int) or not 0 <= selected < len(self._people):
            return

        self._populate_data_table(
            self.query_one("#person-data-table", DataTable),
            self._people[selected].to_dataframe(),
        )
