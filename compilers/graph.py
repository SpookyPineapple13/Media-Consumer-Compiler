import io
from typing import Iterable

from PIL import Image as PILImage
import plotly.express as px
from compilers import *

class GraphRepresentative:

    def all_graph_tags(self, all_data : AllData) -> PILImage:
        """Render the top-tag distribution as a PNG-backed PIL image."""
        return self._tag_distribution(
            all_data.top_tags,
            "Distribution of the Most Frequent Tags",
        )

    def person_graph_tags(self, person: Person) -> PILImage:
        """Render an individual's frequent-tag distribution."""
        return self._tag_distribution(
            person.frequent_tags,
            f"Tag Distribution for {person.email}",
        )

    def _tag_distribution(
        self,
        tag_counts: Iterable[tuple[str, int]] | None,
        title: str,
    ) -> PILImage:
        top_tags = [
            (str(tag), count)
            for tag, count in (tag_counts or [])
            if count > 0
        ]
        if not top_tags:
            raise ValueError("Cannot create a tag chart without positive tag counts.")

        labels, counts = zip(*top_tags)
        figure = px.pie(
            names=labels,
            values=counts,
            title=title,
        )
        figure.update_traces(
            textinfo="percent+label",
            hovertemplate="%{label}: %{value} occurrences (%{percent})<extra></extra>",
        )
        figure.update_layout(
            legend_title_text="Tag",
            showlegend=True,
            template="plotly_white",
            title_x=0.5,
        )

        with io.BytesIO(figure.to_image(format="png")) as image_buffer:
            with PILImage.open(image_buffer) as image:
                image.load()
                return image.copy()