from flask import Blueprint, jsonify

from app.db import database_ready

health_bp = Blueprint("health", __name__)


@health_bp.get("/health/live")
def live():
    return jsonify({"status": "ok"}), 200


@health_bp.get("/health/ready")
def ready():
    if not database_ready():
        return jsonify({"status": "not_ready"}), 503
    return jsonify({"status": "ready"}), 200
