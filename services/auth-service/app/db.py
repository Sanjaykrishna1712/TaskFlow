from flask import current_app, g
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def configure_database(app):
    url = app.config.get("SQLALCHEMY_DATABASE_URI")
    if not url:
        raise RuntimeError("AUTH_DATABASE_URL must be configured")
    engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
    app.extensions["db_engine"] = engine
    app.extensions["db_session_factory"] = sessionmaker(bind=engine, expire_on_commit=False)

    @app.before_request
    def open_session():
        g.db = app.extensions["db_session_factory"]()

    @app.teardown_request
    def close_session(error=None):
        session = g.pop("db", None)
        if session is not None:
            if error is not None:
                session.rollback()
            session.close()

    @app.teardown_appcontext
    def dispose_engine(_error=None):
        # Flask's app context is short lived in the development server and tests.
        # Keep the engine alive across requests; it is disposed by explicit CLI/test cleanup.
        return None


def get_db():
    return g.db


def database_ready() -> bool:
    try:
        with current_app.extensions["db_engine"].connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
