from app import ProjectApp
from converters import *
from compilers import *

import pandas as pd

def clean_responses(raw : pd.DataFrame):
    raw.columns = ["timestamp", 
                   "email", 
                   "platforms", 
                   "watch_threshold", 
                   "consent"]

def create_people(responses : pd.DataFrame) -> list[Person]:
    people = []

    for response in responses.itertuples():
            new = Person(response)
            if new.valid: people.append(new)

    return people

if __name__ == "__main__":
    app = ProjectApp()
    #app.run()

    responses = pd.read_csv("data/responses.csv")
    clean_responses(responses)
    people = create_people(responses)

    for peep in people:
        print(peep.email)
        print(peep.average_watch_time)
        print(peep.frequent_tags)