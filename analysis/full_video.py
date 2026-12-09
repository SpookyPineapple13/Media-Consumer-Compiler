from pandas import DataFrame

def compile(frames : list[DataFrame]):
    df = DataFrame
    df.columns = [
        "timestamp",
        "title",
        "author",
        "liked"
        "watch-time"
    ]

    df["liked"] = None
    df["watch-time"] = 0

    for frame in frames:
        print("")