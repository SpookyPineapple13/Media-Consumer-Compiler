import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS

import pandas as pd


_COLUMNS = [
    "author",
    "channel_name",
    "channel_url",
    "timestamp",
    "url",
    "video_id",
    "title",
    "is_short",
]


def _clean_title(title):
    if not isinstance(title, str):
        return None
    return re.sub(r"^(Watched|Viewed)\s+", "", title, count=1).strip() or None


def _get_url(record):
    url = record.get("titleUrl")
    if not isinstance(url, str):
        return None

    parsed = urlparse(url)
    if parsed.netloc.endswith("google.com") and parsed.path.endswith("/url"):
        destination = parse_qs(parsed.query).get("q")
        if destination:
            return destination[0]
    return url


def _get_video_id(url):
    if not isinstance(url, str):
        return None

    parsed = urlparse(url)
    if parsed.netloc in ("youtu.be", "www.youtu.be"):
        return parsed.path.strip("/") or None
    if "youtube.com" in parsed.netloc:
        if parsed.path.startswith("/shorts/"):
            return parsed.path.split("/")[2] or None
        if parsed.path.startswith("/embed/"):
            return parsed.path.split("/")[2] or None
        if parsed.path in ("", "/", "/watch"):
            return parse_qs(parsed.query).get("v", [None])[0]
    return None


def convert(path: str):
    """Convert a YouTube Takeout watch-history JSON export to a DataFrame."""
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, dict):
        data = data.get("items", data)
    if not isinstance(data, list):
        raise ValueError("YouTube history must contain a JSON list of activity records")

    rows = []
    for record in data:
        if not isinstance(record, dict) or record.get("header") != "YouTube":
            continue

        title = record.get("title")
        if not isinstance(title, str):
            continue

        details = record.get("details", [])
        if isinstance(details, list) and any(
            isinstance(detail, dict)
            and str(detail.get("name", "")).lower() == "from google ads"
            for detail in details
        ):
            continue

        subtitles = record.get("subtitles", [])
        if isinstance(subtitles, dict):
            subtitles = [subtitles]
        if isinstance(subtitles, list) and subtitles:
            subtitle = subtitles[0] if isinstance(subtitles[0], dict) else {}
            author = subtitle.get("name")
            channel_url = subtitle.get("url")
        else:
            author = None
            channel_url = None

        url = _get_url(record)
        video_id = _get_video_id(url)
        clean_title = _clean_title(title)
        is_short = (
            bool(video_id and isinstance(url, str) and "/shorts/" in url)
            or bool(clean_title and re.search(r"(?:^|\W)#shorts(?:\W|$)", clean_title, re.I))
        )

        rows.append({
            "author": author,
            "channel_name": author,
            "channel_url": channel_url,
            "timestamp": record.get("time"),
            "url": url,
            "video_id": video_id,
            "title": clean_title,
            "is_short": is_short,
        })

    df = pd.DataFrame(rows, columns=_COLUMNS)
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    return df


def compile_youtube(path: str) -> pd.DataFrame:
    if not Path(path).exists(): return pd.DataFrame()

    frame = convert(path)
    frame = frame.loc[
        (frame["timestamp"] >= pd.Timestamp("2026-11-01", tz="UTC"))
        & (frame["timestamp"] < pd.Timestamp("2026-12-01", tz="UTC"))
    ].copy()

    _append_watch_times(frame)
    _append_content_tags(frame)

    return frame



def _append_watch_times(frame : pd.DataFrame):
    frame.sort_values(by="timestamp", ignore_index=True)
    timestamps = frame["timestamp"]
    size = len(timestamps)
    watch_times = [0] * size

    for index, stamp in enumerate(timestamps): 
        if index + 1 == size: continue
        next = timestamps.iloc[index + 1]

        if not stamp or not next: watch_times[index] = 0; continue

        past : pd.Timedelta = (stamp - next).total_seconds()
        if past > 10 * 60: continue

        watch_times[index] = past

    frame["watch_time"] = watch_times

def _append_content_tags(frame : pd.DataFrame):
    titles : list[str] = frame["title"]
    size : int = len(titles)
    tags : list[str] = [""] * size

    for index, title in enumerate(titles):
        tags[index] = get_content_tags(title)

    frame["tags"] = tags

YT_STOP_WORDS = list(ENGLISH_STOP_WORDS.union({
    "watched", "official", "video", "audio", "music", "lyric", "lyrics",
    "shorts", "short", "full", "episode", "ep", "ft", "feat", "vs", "hd", "4k"
}))

def clean_yt_title(title: str) -> str:
    if not title or not isinstance(title, str):
        return ""
    # Strip Takeout's "Watched " prefix and ignore raw URLs (deleted videos)
    title = re.sub(r"^Watched\s+", "", title.strip(), flags=re.IGNORECASE)
    if title.startswith("http"):
        return ""
    # Remove bracketed noise like [Official Video] or (Full Episode)
    title = re.sub(r"[\[\(].*?[\]\)]", " ", title)
    title = title.replace("#", "")
    return title.strip()

def get_content_tags(titles: list[str] | str, top_n: int = 3) -> str:
    if isinstance(titles, str):
        titles = [titles]

    cleaned = [clean_yt_title(t) for t in titles if t and isinstance(t, str)]
    cleaned = [t for t in cleaned if t]

    if not cleaned:
        return ""

    configs = [
        {"stop_words": YT_STOP_WORDS, "min_df": 2, "max_df": 0.85, "token_pattern": r"(?u)\b\w{3,}\b"},
        {"stop_words": YT_STOP_WORDS, "min_df": 1, "max_df": 1.0,  "token_pattern": r"(?u)\b\w{2,}\b"},
        {"stop_words": None,          "min_df": 1, "max_df": 1.0,  "token_pattern": r"(?u)\b\w+\b"},
    ]

    for cfg in configs:
        try:
            vectorizer = TfidfVectorizer(ngram_range=(1, 2), **cfg)
            tfidf_matrix = vectorizer.fit_transform(cleaned)

            feature_names = np.array(vectorizer.get_feature_names_out())
            total_scores = np.asarray(tfidf_matrix.sum(axis=0)).ravel()
            top_indices = total_scores.argsort()[::-1][:top_n]

            tags = [str(feature_names[i]) for i in top_indices]
            return ", ".join(tags)
        except ValueError:
            continue

    return ""