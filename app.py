from textual.app import App, ComposeResult
from textual.widgets import Footer, Header


class ProjectApp(App):

    def compose(self) -> ComposeResult:
        yield Header()
        yield Footer()
