from flask import Flask

from app.config import Config
from app.db import configure_database
from app.errors import register_error_handlers
from app.routes.health import health_bp
from app.routes.tasks import tasks_bp


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    configure_database(app)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(health_bp)
    register_error_handlers(app)
    return app
