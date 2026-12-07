import re
import pandas as pd

DATE_RE = re.compile(
    r"^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+"
    r"\d{1,2},\s+\d{4},\s+\d{1,2}:\d{2}:\d{2}\s+"
    r"[AP]M(?:\s+\S+)?$",
    re.IGNORECASE,
)

# replace all special characters with spaces and remove all spaces 
def _normalize_line(line: str) -> str:
    return (
        line.replace("\u00c2\u00a0", " ")
        .replace("â€¯", " ")
        .replace("Â", "")
        .replace("\u00a0", " ")
        .replace("\u202f", " ")
        .replace("\u2009", " ")
        .strip()
    )


def convert_youtube(file_path: str):
    with open(file_path, "r", encoding="utf-8") as youtube_file:
        lines = [_normalize_line(line) for line in youtube_file.readlines()]

    records = []

    for index, line in enumerate(lines):
        match = re.match(r"^Watched\s+(?!at\b)(.+)$", line, re.IGNORECASE)
        if not match:
            continue

        video_name = match.group(1).strip()
        if not video_name:
            continue

        author = None
        timestamp = None

        for next_line in lines[index + 1:index + 5]:
            if DATE_RE.match(next_line):
                timestamp = next_line
                break

            if (
                author is None
                and next_line
                and not re.match(r"^Watched\s+at\b", next_line, re.IGNORECASE)
                and next_line != "Products:"
            ):
                author = next_line

        records.append(
            {
                "timestamp": timestamp,
                "video name": video_name,
                "author/channel name": author,
            }
        )

    return pd.DataFrame(
        records,
        columns=["timestamp", "video name", "author/channel name"],
    )

