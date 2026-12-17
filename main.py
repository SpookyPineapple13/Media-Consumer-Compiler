from app import ProjectApp
from compilers import Person, AllData, GraphRepresentative

import pandas as pd

def load_responses():
    responses = pd.read_csv("data/responses.csv")
    responses = clean_responses(responses)
    return responses

def clean_responses(raw : pd.DataFrame):
    raw.columns = ["timestamp", 
                   "email", 
                   "platforms", 
                   "watch_threshold", 
                   "consent"
                   ]
    new = raw[raw["consent"] == "Yes"]
    return new

def create_people(responses : pd.DataFrame) -> list[Person]:
    people = []

    for response in responses.itertuples():
            new = Person(response)
            if new.valid: people.append(new)

    return people

def load_people() -> list[Person]:
    responses = load_responses()
    return create_people(responses)

def load_all(peeps : list[Person]) -> AllData:
    data = AllData(peeps)
    return data


if __name__ == "__main__":
    grapher = GraphRepresentative()
    ProjectApp(
         load_people=load_people, 
         load_all=load_all,
         load_responses=load_responses,
         grapher = grapher
    ).run()