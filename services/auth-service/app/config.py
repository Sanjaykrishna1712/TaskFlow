import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SQLALCHEMY_DATABASE_URI = os.environ.get("AUTH_DATABASE_URL", "")
    JWT_PRIVATE_KEY_PATH = os.environ.get("AUTH_JWT_PRIVATE_KEY_PATH", "")
    JWT_ISSUER = os.environ.get("JWT_ISSUER", "taskflow-auth")
    JWT_AUDIENCE = os.environ.get("JWT_AUDIENCE", "taskflow-api")
    JWT_ACCESS_TOKEN_SECONDS = 900
    JSON_SORT_KEYS = False
    PORT = int(os.environ.get("AUTH_PORT", "5001"))
