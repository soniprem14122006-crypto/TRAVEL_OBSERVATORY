
import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
LOCALES_DIR = BASE_DIR / "locales"

SUPPORTED_LANGUAGES = ["en", "hi", "gu"]


def get_messages(language="en"):
    if language not in SUPPORTED_LANGUAGES:
        language = "en"

    file_path = LOCALES_DIR / f"{language}.json"

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def translate(key, language="en"):
    messages = get_messages(language)
    return messages.get(key, key)
