from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import jwt
from flask import current_app


def _private_key() -> str:
    path = current_app.config.get("JWT_PRIVATE_KEY_PATH")
    if not path:
        raise RuntimeError("AUTH_JWT_PRIVATE_KEY_PATH must be configured")
    return Path(path).read_text(encoding="utf-8")


def issue_access_token(user_id) -> str:
    now = datetime.now(timezone.utc)
    lifetime = current_app.config["JWT_ACCESS_TOKEN_SECONDS"]
    claims = {
        "sub": str(user_id),
        "iss": current_app.config["JWT_ISSUER"],
        "aud": current_app.config["JWT_AUDIENCE"],
        "iat": now,
        "exp": now + timedelta(seconds=lifetime),
        "jti": str(uuid4()),
    }
    return jwt.encode(claims, _private_key(), algorithm="RS256")


def validate_own_token(token: str) -> dict:
    from app.routes.auth import public_key

    return jwt.decode(
        token,
        public_key(),
        algorithms=["RS256"],
        issuer=current_app.config["JWT_ISSUER"],
        audience=current_app.config["JWT_AUDIENCE"],
        options={"require": ["sub", "iss", "aud", "iat", "exp", "jti"]},
    )
