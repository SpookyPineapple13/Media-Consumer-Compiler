import json
import re
from typing import Any, Iterable
from datetime import datetime
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer

import pandas as pd
import numpy as np


POST_ID_RE = re.compile(r"/(?:p|reel|tv|reels)/([^/?#]+)")


def _clean_text(value: Any) -> str:
    """Return a clean string and repair common mojibake in export text."""
    if value is None:
        return ""
    text = str(value)
    try:
        text = text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    return text


def _flatten_label_values(values: Iterable[dict[str, Any]], title: str | None = None) -> list[str]:
    """Flatten nested label/value objects and remove duplicate values."""
    result: list[str] = []

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            label = _clean_text(node.get("label")).strip()
            value = _clean_text(node.get("value")).strip()
            node_title = _clean_text(node.get("title")).strip()
            if value and (title is None or label.lower() in {
                title.lower(),
                "name",
                "username",
                "url",
            } or node_title):
                result.append(value)
            for key, child in node.items():
                if key not in {"label", "value", "title", "href"}:
                    visit(child)
        elif isinstance(node, list):
            for child in node:
                visit(child)

    visit(list(values))
    return list(dict.fromkeys(item for item in result if item))


def _find_nested_values(container: Any, labels: set[str]) -> list[str]:
    """Find values by label anywhere inside a nested export structure."""
    found: list[str] = []

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            label = _clean_text(node.get("label")).strip().lower()
            if label in labels:
                value = _clean_text(node.get("value")).strip()
                if value:
                    found.append(value)
            for child in node.values():
                visit(child)
        elif isinstance(node, list):
            for child in node:
                visit(child)

    visit(container)
    return list(dict.fromkeys(found))


def _unwrap_records(data: Any) -> list[dict[str, Any]]:
    """Support both raw record lists and wrappers used by older exports."""
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        if "timestamp" in data or "label_values" in data:
            return [data]
        for key in ("likes", "posts", "media_likes", "instagram_likes", "data"):
            value = data.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    return []


def convert_instagram(file_path: str) -> pd.DataFrame:
    """Convert an Instagram likes JSON export to a pandas DataFrame."""
    with open(file_path, "r", encoding="utf-8") as instagram_file:
        data = json.load(instagram_file)

    records = []
    for record in _unwrap_records(data):
        label_values = record.get("label_values", [])
        if not isinstance(label_values, list):
            label_values = []

        url_values = _find_nested_values(
            [
                item
                for item in label_values
                if isinstance(item, dict) and item.get("label") == "URL"
            ],
            {"url"},
        )
        url = url_values[0] if url_values else ""
        match = POST_ID_RE.search(url)
        video_id = match.group(1) if match else ""

        captions = _find_nested_values(label_values, {"caption"})
        titles = _find_nested_values(label_values, {"title"})

        hashtags = []
        owner: Any = None
        brand_partners = []
        labels = []
        # Instagram groups owner, hashtag, partner, and caption metadata by title.
        for item in label_values:
            if not isinstance(item, dict):
                continue
            title = _clean_text(item.get("title")).strip()
            if title == "Hashtags":
                nested = item.get("dict", [])
                hashtags.extend(_find_nested_values(nested, {"name", "value", "username"}))
                hashtags.extend(_flatten_label_values(nested if isinstance(nested, list) else [nested]))
            elif title == "Owner":
                owner = item.get("dict")
            elif title == "Brand partner":
                nested = item.get("dict", [])
                brand_partners.extend(_find_nested_values(nested, {"name", "value", "username"}))
            elif item.get("label"):
                labels.append(_clean_text(item.get("value")).strip())

        hashtags = list(dict.fromkeys(tag.lstrip("#") for tag in hashtags if tag))
        labels = list(dict.fromkeys(item for item in labels if item))
        author_names = _find_nested_values(owner, {"name"})
        usernames = _find_nested_values(owner, {"username"})
        author_urls = _find_nested_values(owner, {"url"})
        author = author_names[0] if author_names else (usernames[0] if usernames else "")

        timestamp = record.get("timestamp")
        timestamp_value = pd.NaT
        # Export timestamps may be seconds or milliseconds depending on the archive.
        if isinstance(timestamp, (int, float)) and not pd.isna(timestamp):
            unit = "ms" if abs(timestamp) >= 100000000000 else "s"
            timestamp_value = pd.to_datetime(timestamp, unit=unit, utc=True, errors="coerce")
        elif isinstance(timestamp, str):
            timestamp_value = pd.to_datetime(timestamp, utc=True, errors="coerce")

        media = record.get("media", [])
        if not isinstance(media, list):
            media = []

        records.append({
            "timestamp": timestamp_value,
            "video id": video_id,
            "hashtags": hashtags,
            "labels": labels,
            "title": _clean_text(titles[0]).strip() if titles else "",
            "author": _clean_text(author).strip(),
            "author username": _clean_text(usernames[0]).strip() if usernames else "",
            "author url": _clean_text(author_urls[0]).strip() if author_urls else "",
            "caption": _clean_text(captions[0]).strip() if captions else "",
            "url": _clean_text(url).strip(),
            "brand partners": brand_partners,
            "media": media,
        })

    return pd.DataFrame(
        records,
        columns=[
            "timestamp",
            "video id",
            "hashtags",
            "labels",
            "title",
            "author",
            "author username",
            "author url",
            "caption",
            "url",
            "brand partners",
            "media",
        ],
    )

def compile_instagram(path : str) -> pd.DataFrame:
    if not Path(path).exists(): return pd.DataFrame()

    frame = convert_instagram(path)
    frame = frame.loc[
        (frame["timestamp"] >= pd.Timestamp("2026-11-01", tz="UTC"))
        & (frame["timestamp"] < pd.Timestamp("2026-12-01", tz="UTC"))
    ].copy()

    _append_watch_times(frame)
    _append_content_tags(frame)

    return frame 



def _append_watch_times(frame : pd.DataFrame):
    frame.sort_values(by="timestamp")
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
    captions = frame["caption"]
    size = len(captions)
    tags : list[str] = [""] * size

    for index, caption in enumerate(captions):
        tags[index] = get_content_tags(caption)

    frame["tags"] = tags


def clean_caption(text: str) -> str:
    if not text or not isinstance(text, str):
        return ""
    try:
        text = text.encode("latin1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass

    text = re.sub(r"http\S+|www\S+", "", text)
    text = re.sub(r"@[\w.]+", "", text)
    text = text.replace("#", "")
    return text.strip()

def get_content_tags(captions: list[str] | str, top_n: int = 5) -> str:
    if isinstance(captions, str):
        captions = [captions]

    cleaned = [clean_caption(c) for c in captions if c and isinstance(c, str)]
    cleaned = [c for c in cleaned if c]

    if not cleaned:
        return ""

    configs = [
        {"stop_words": "english", "min_df": 2, "max_df": 0.85, "token_pattern": r"(?u)\b\w{3,}\b"},
        {"stop_words": "english", "min_df": 1, "max_df": 1.0,  "token_pattern": r"(?u)\b\w{2,}\b"},
        {"stop_words": None,      "min_df": 1, "max_df": 1.0,  "token_pattern": r"(?u)\b\w+\b"},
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
