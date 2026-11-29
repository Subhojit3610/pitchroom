import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


PLACEHOLDER_SECRET = "replace-with-a-long-random-string"  # the value in .env.example


class Config:
    APP_NAME = os.getenv("APP_NAME", "Pitchroom")
    SECRET_KEY = os.getenv("SECRET_KEY")  # required; create_app() stops if it is missing
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "instance", "pitchroom.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Gemini (optional): the app works without a key, AI buttons are then disabled
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")  # a stable model ID, not a moving alias
