import os


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")

    FIREBASE_WEB_API_KEY = os.environ.get(
        "FIREBASE_WEB_API_KEY", "AIzaSyCAgLA_hZY6Hd9p-RsJZ3cuf2m7G86d-kY"
    )
    FIREBASE_PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID", "najal-7ead0")
    FIREBASE_SERVICE_ACCOUNT_PATH = os.environ.get(
        "FIREBASE_SERVICE_ACCOUNT_PATH", "serviceAccountKey.json"
    )

    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
    OPENAI_VISION_MODEL = os.environ.get("OPENAI_VISION_MODEL", "gpt-4o-mini")
