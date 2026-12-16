from pandas import DataFrame, read_csv, Series
from converters import *
from collections import Counter

class PlatformProfile:
    def __init__(self, email : str, platform : str):
        self.valid = True
        self.frame : DataFrame = DataFrame()
        self.path : str = ""

        match platform:
            case "Youtube": 
                self.path = "data/" + "youtube_" + email + ".json"
                self.frame = youac.compile_youtube(self.path)
            case "Instagram": 
                self.path = "data/" + "instagram_" + email + ".json"
                self.frame = instac.compile_instagram(self.path)
            case _: pass# ignoring instagram, no data

        if self.frame.empty: 
            self.valid = False
            return None

        self.platform = platform
        self.videos = len(self.frame)
        self.watch_count : int = 0

    def av_watch_time(self):
        """Average the watch time of the dataframe for videos who's watch time can be confirmed"""
        if self.frame.empty: return None
        
        frame : DataFrame = self.frame[self.frame["watch_time"] != 0] 
        sum = frame["watch_time"].sum()
        return sum / self.videos

    def get_frequent_tags(self, top_n: int = 10) -> list[str]:
        """Extracts the top N most frequent comma-separated tags from self.frame['tags']."""
        counts = Counter(
            tag.strip()
            for row in self.frame["tags"].dropna().astype(str)
            for tag in row.split(",")
            if tag.strip()
        )

        return [tag for tag, _ in counts.most_common(top_n)]

    def append_watched(self, threshold : int):
        watched : list = [False] * self.videos
        watch_count : int = 0
        for index, vid in enumerate(self.frame.itertuples()):
            if vid.watch_time > threshold:
                watched[index] = True
                watch_count += 1

        self.frame["watched"] = watched
        self.watched = watch_count