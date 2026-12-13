from app import ProjectApp
from converters import *

if __name__ == "__main__":
    app = ProjectApp()
    #app.run()

    df = convert_youtube("test data/youtube_test.txt")
    print(df.head())
    