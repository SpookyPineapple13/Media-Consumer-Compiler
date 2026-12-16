from app import ProjectApp
from compilers import Person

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


def load_people() -> list[Person]:
    responses = pd.read_csv("data/responses.csv")
    clean_responses(responses)
    return create_people(responses)


if __name__ == "__main__":
    ProjectApp(load_people=load_people).run()