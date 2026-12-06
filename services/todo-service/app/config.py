import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SQLALCHEMY_DATABASE_URI = os.environ.get("TODO_DATABASE_URL", "")
    JWT_PUBLIC_KEY_PATH = os.environ.get("TODO_JWT_PUBLIC_KEY_PATH", "")
    JWT_ISSUER = os.environ.get("JWT_ISSUER", "taskflow-auth")
    JWT_AUDIENCE = os.environ.get("JWT_AUDIENCE", "taskflow-api")
    JSON_SORT_KEYS = False
    MAX_CONTENT_LENGTH = 64 * 1024
    PORT = int(os.environ.get("TODO_PORT", "5002"))
