import os
from pathlib import Path
from urllib.parse import urlparse

import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import create_engine, text

from app import create_app


def safe_test_url():
    url = os.environ.get("TODO_TEST_DATABASE_URL")
    if not url:
        pytest.fail("TODO_TEST_DATABASE_URL must point to a dedicated PostgreSQL test database")
    parsed = urlparse(url)
    if parsed.scheme not in {"postgresql", "postgresql+psycopg"} or not parsed.path.strip("/").endswith("_test_db"):
        pytest.fail("Refusing to run destructive test setup against a non-test PostgreSQL database")
    return url


@pytest.fixture(scope="session")
def database_url():
    return safe_test_url()


@pytest.fixture(scope="session")
def key_pair(tmp_path_factory):
    directory = tmp_path_factory.mktemp("todo-jwt")
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_path = directory / "private.pem"
    public_path = directory / "public.pem"
    private_path.write_bytes(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    public_path.write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    return private_path, public_path


@pytest.fixture(scope="session")
def app(database_url, key_pair):
    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    config.attributes["database_url"] = database_url
    command.upgrade(config, "head")
    application = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": database_url,
        "JWT_PUBLIC_KEY_PATH": str(key_pair[1]),
        "JWT_ISSUER": "taskflow-auth",
        "JWT_AUDIENCE": "taskflow-api",
    })
    yield application
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM tasks"))
    engine.dispose()


@pytest.fixture
def client(app):
    engine = app.extensions["db_engine"]
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM tasks"))
    return app.test_client()
