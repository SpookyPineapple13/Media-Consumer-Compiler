from app import ProjectApp
from converters.youtube import convert_youtube

if __name__ == "__main__":
    app = ProjectApp()
    #app.run()

    df = convert_youtube("test data/youtube_test.txt")
    print(df.head())
    