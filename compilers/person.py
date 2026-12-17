from pandas import DataFrame, concat
from pathlib import Path
from .platform_profile import PlatformProfile
from collections import Counter
import csv

class Person:
    def __init__(self, response):
        self.valid = True

        if response.consent != "Yes": self.valid = False; return None
        if not self._data_exists(response.email): self.valid = False; return None

        self.email = response.email
        self.watch_thresholdd = response.watch_threshold
        self.join_ts = response.timestamp
        self.platforms = response.platforms.split(", ")

        self.profiles : list[PlatformProfile] = self._get_profiles()
        self.average_watch_time = self._get_average_watch_time()
        self.frequent_tags = self._get_top_tags()
        
    def get_shared_tags(self, other):
        shared_tags = {}

        for tag in other.frequent_tags:
            if tag in self.frequent_tags:
                if not other.email in shared_tags.keys(): 
                    shared_tags[other.email] = []
                shared_tags[other.email].append(tag[0])

        return shared_tags

    def get_conditional_probability(self, other):
        shared_tags = self.get_shared_tags(other)

    def get_total_video_count(self) -> int:
        sum : int = 0

        for profile in self.profiles:
            sum += profile.videos

        return sum

    def get_watch_rate(self):
        total_watched : int = 0
        total_vids : int = self.get_total_video_count()

        for profile in self.profiles:
            total_watched += profile.watch_count

        return total_watched / total_vids

    def _set_watched(self):
        for profile in self.profiles:
            profile.append_watched(self.watch_thresholdd)

    def _get_profiles(self):
        profiles : list[PlatformProfile] = []

        for platform in self.platforms:
            profile = PlatformProfile(self.email, platform)
            if profile.valid: profiles.append(profile)

        return profiles

    def _get_average_watch_time(self):
        if not self.profiles: return None

        size : int = len(self.profiles)
        sum : int = 0

        for profile in self.profiles:
            sum += profile.av_watch_time()

        return sum / size

    def _get_top_tags(self):
        if not self.profiles: return None

        all_tags : list[str] = []
        for profile in self.profiles:
            for tag in profile.get_frequent_tags(): # add tag counts accordingly
                all_tags.append(tag)

        # recount most frequent tags
        counter = Counter(all_tags)
        freq_tags = counter.most_common(10)

        return freq_tags


    def _data_exists(self, email) -> bool:
        path1 = Path(f"data/youtube_{email}.json")
        path2 = Path(f"data/instagram_{email}.json")
        
        if not (path1.exists() or path2.exists()): return False
        else: return True

    def to_dataframe(self) -> DataFrame:
        columns = [
            "email",
            "platform",
            "join_timestamp",
            "watch_threshold",
            "average_watch_time",
            "total_video_count",
            "frequent_tags",
        ]
        total_video_count = self.get_total_video_count()
        frames = []

        for profile in self.profiles:
            if profile.frame.empty:
                continue

            frame = profile.frame.copy()
            frame["email"] = self.email
            frame["platform"] = profile.platform
            frame["join_timestamp"] = self.join_ts
            frame["watch_threshold"] = self.watch_thresholdd
            frame["average_watch_time"] = self.average_watch_time
            frame["total_video_count"] = total_video_count
            frame["frequent_tags"] = [self.frequent_tags] * len(frame)
            frames.append(frame)

        if not frames:
            return DataFrame(columns=columns)

        return concat(frames, ignore_index=True, sort=False)

def make_csv(peeps):
    dict_list = [vars(u) for u in peeps]

    if dict_list:
        fieldnames = dict_list[0].keys()
        with open("data/users.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(dict_list)