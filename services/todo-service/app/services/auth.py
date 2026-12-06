from functools import wraps
from pathlib import Path
from uuid import UUID

import jwt
from flask import current_app, g, request


class AuthenticationError(Exception):
    pass


def _error(status=401):
    from flask import jsonify

    return jsonify({"error": {"code": "UNAUTHORIZED", "message": "Authentication required or token invalid", "details": {}}}), status


def require_user(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return _error()
        try:
            key_path = current_app.config.get("JWT_PUBLIC_KEY_PATH")
            if not key_path:
                raise RuntimeError("TODO_JWT_PUBLIC_KEY_PATH is not configured")
            key = Path(key_path).read_text(encoding="utf-8")
            claims = jwt.decode(
                token.strip(), key, algorithms=["RS256"],
                issuer=current_app.config["JWT_ISSUER"],
                audience=current_app.config["JWT_AUDIENCE"],
                options={"require": ["sub", "iss", "aud", "iat", "exp", "jti"]},
            )
            g.user_id = UUID(claims["sub"])
        except (jwt.InvalidTokenError, ValueError, OSError, RuntimeError):
            return _error()
        return view(*args, **kwargs)

    return wrapped
