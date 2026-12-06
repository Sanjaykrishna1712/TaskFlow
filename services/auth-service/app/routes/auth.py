import re
from pathlib import Path
from uuid import UUID

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import get_db
from app.models import User
from app.services.tokens import issue_access_token, validate_own_token

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")
password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, type=Type.ID)
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def error_response(status: int, code: str, message: str, details=None):
    return jsonify({"error": {"code": code, "message": message, "details": details or {}}}), status


def public_key() -> str:
    path = current_app.config.get("JWT_PUBLIC_KEY_PATH")
    if path:
        return Path(path).read_text(encoding="utf-8")
    private_path = current_app.config.get("JWT_PRIVATE_KEY_PATH")
    if not private_path:
        raise RuntimeError("JWT key path is not configured")
    from cryptography.hazmat.primitives import serialization

    private = serialization.load_pem_private_key(Path(private_path).read_bytes(), password=None)
    return private.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")


def bearer_token():
    value = request.headers.get("Authorization", "")
    scheme, _, token = value.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return token.strip()


def parse_user_body(require_password=True):
    if not request.is_json:
        return None, error_response(400, "MALFORMED_REQUEST", "Expected a JSON request body")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None, error_response(400, "MALFORMED_REQUEST", "Expected a JSON object")

    allowed = {"email", "password"} | ({"name"} if "name" in body else set())
    if require_password and "name" not in allowed:
        allowed.add("name")
    details = {}
    unknown = set(body) - allowed
    if unknown:
        details["unknown_fields"] = "Unexpected field(s)"

    name = body.get("name")
    email = body.get("email")
    password = body.get("password")
    if require_password:
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            details["name"] = "Must contain 1 to 100 characters"
    if not isinstance(email, str) or len(email.strip()) > 254 or not EMAIL_PATTERN.fullmatch(email.strip()):
        details["email"] = "Must be a valid email address of at most 254 characters"
    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        details["password"] = "Must contain 12 to 128 characters"
    if details:
        return None, error_response(422, "VALIDATION_ERROR", "Invalid request", details)
    parsed = {"email": email.strip().lower(), "password": password}
    if require_password:
        parsed["name"] = name.strip()
    return parsed, None


@auth_bp.post("/register")
def register():
    data, error = parse_user_body()
    if error:
        return error
    db = get_db()
    user = User(name=data["name"], email=data["email"], password_hash=password_hasher.hash(data["password"]))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return error_response(409, "EMAIL_ALREADY_EXISTS", "An account with this email already exists")
    return jsonify({"user": serialize_user(user)}), 201


@auth_bp.post("/login")
def login():
    data, error = parse_user_body(require_password=False)
    if error:
        return error
    db = get_db()
    user = db.scalar(select(User).where(User.email == data["email"]))
    valid = False
    if user:
        try:
            valid = password_hasher.verify(user.password_hash, data["password"])
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            valid = False
    if not valid:
        return error_response(401, "INVALID_CREDENTIALS", "Invalid email or password")
    return jsonify({
        "access_token": issue_access_token(user.id),
        "token_type": "Bearer",
        "expires_in": current_app.config["JWT_ACCESS_TOKEN_SECONDS"],
        "user": {"id": str(user.id), "name": user.name, "email": user.email},
    }), 200


def serialize_user(user):
    return {
        "id": str(user.id), "name": user.name, "email": user.email,
        "created_at": user.created_at.isoformat().replace("+00:00", "Z"),
        "updated_at": user.updated_at.isoformat().replace("+00:00", "Z"),
    }


@auth_bp.get("/me")
def me():
    token = bearer_token()
    if not token:
        return error_response(401, "UNAUTHORIZED", "Authentication required")
    try:
        claims = validate_own_token(token)
    except (jwt.InvalidTokenError, OSError, RuntimeError):
        return error_response(401, "UNAUTHORIZED", "Invalid or expired access token")
    try:
        subject = UUID(claims["sub"])
    except (ValueError, TypeError):
        return error_response(401, "UNAUTHORIZED", "Invalid or expired access token")
    user = get_db().get(User, subject)
    if user is None:
        return error_response(401, "UNAUTHORIZED", "Invalid or expired access token")
    return jsonify({"user": serialize_user(user)}), 200
