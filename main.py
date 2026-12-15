from app import ProjectApp
from converters import *

if __name__ == "__main__":
    app = ProjectApp()
    #app.run()

    inst = convert_instagram("test data/instagram_likes.json")
    compile_instagram(inst)
    