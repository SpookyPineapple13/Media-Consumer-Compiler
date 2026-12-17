from pandas import DataFrame, concat
from pathlib import Path
from .platform_profile import PlatformProfile
from .person import Person
from collections import Counter

class AllData:
    def __init__(self, peeps : list[Person]):
        self.peeps = peeps
        self.average_watch_time = self._get_average_watch_time()
        self.average_watch_threshold = self._get_average_watch_threshold()
        self.top_tags = self._get_top_tags()

    def _get_average_watch_time(self) -> float:
        sum : int = 0
        count = len(self.peeps)

        for person in self.peeps:
            sum += person.average_watch_time
        
        return sum / count

    def _get_average_watch_threshold(self) -> float | None:
        if not self.peeps:
            return None

        total = sum(person.watch_thresholdd for person in self.peeps)
        return total / len(self.peeps)

    def _get_top_tags(self) -> list:
        count : int = len(self.peeps)
        all_tags : list = []
        top_tags : list = []

        for peep in self.peeps:
            tags = peep.frequent_tags
            for tag in tags:
                all_tags.append(tag[0])

        counter : Counter = Counter(all_tags)
        top_tags = counter.most_common(5)
        
        return top_tags

    def to_dataframe(self) -> DataFrame:
        frames: list[DataFrame] = [
            person.to_dataframe() for person in self.peeps
        ]
        if not frames:
            return DataFrame()

        return concat(frames, ignore_index=True, sort=False)