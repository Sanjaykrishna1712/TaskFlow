from flask import jsonify
from werkzeug.exceptions import HTTPException


def register_error_handlers(app):
    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        code = error.name.upper().replace(" ", "_")
        return jsonify({"error": {"code": code, "message": error.description, "details": {}}}), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(_error):
        app.logger.exception("Unexpected request error")
        return jsonify({"error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred", "details": {}}}), 500
