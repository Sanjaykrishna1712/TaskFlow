import jwt
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.db import get_db
from app.models import User


USER = {"name": "Krishna", "email": "Krishna@example.com", "password": "example-password"}


def register(client, body=None):
    return client.post("/api/v1/auth/register", json=body or USER)


def test_registration_normalizes_email_hashes_password_and_hides_hash(client):
    response = register(client)
    assert response.status_code == 201
    assert response.json["user"]["email"] == "krishna@example.com"
    assert "password_hash" not in response.json["user"]
    with client.application.extensions["db_session_factory"]() as db:
        stored = db.scalar(select(User))
        assert stored.password_hash.startswith("$argon2id$")
        assert stored.password_hash != USER["password"]


def test_duplicate_normalized_email_conflicts(client):
    assert register(client).status_code == 201
    response = register(client, {**USER, "email": " KRISHNA@example.com "})
    assert response.status_code == 409
    assert response.json["error"]["code"] == "EMAIL_ALREADY_EXISTS"


def test_registration_validation(client):
    response = register(client, {**USER, "password": "short"})
    assert response.status_code == 422
    assert "password" in response.json["error"]["details"]


def test_login_and_token_claims(client):
    register(client)
    response = client.post("/api/v1/auth/login", json={"email": "KRISHNA@example.com", "password": USER["password"]})
    assert response.status_code == 200
    assert response.json["token_type"] == "Bearer"
    assert response.json["expires_in"] == 900
    claims = jwt.decode(response.json["access_token"], options={"verify_signature": False})
    assert claims["sub"] == response.json["user"]["id"]
    assert claims["iss"] == "taskflow-auth"
    assert claims["aud"] == "taskflow-api"
    assert {"iat", "exp", "jti"} <= claims.keys()
    assert claims["exp"] - claims["iat"] == 900


def test_login_failure_is_generic(client):
    register(client)
    wrong_password = client.post("/api/v1/auth/login", json={"email": USER["email"], "password": "not-the-right-password"})
    wrong_email = client.post("/api/v1/auth/login", json={"email": "missing@example.com", "password": USER["password"]})
    assert wrong_password.status_code == wrong_email.status_code == 401
    assert wrong_password.json == wrong_email.json


def test_me_requires_valid_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    register(client)
    login = client.post("/api/v1/auth/login", json={"email": USER["email"], "password": USER["password"]})
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {login.json['access_token']}"})
    assert response.status_code == 200
    assert response.json["user"]["email"] == "krishna@example.com"


def test_me_rejects_expired_and_wrong_signature_tokens(client, test_keys):
    register(client)
    login_response = client.post("/api/v1/auth/login", json={"email": USER["email"], "password": USER["password"]})
    assert login_response.status_code == 200
    private = serialization.load_pem_private_key(test_keys[0].read_bytes(), password=None)
    claims = jwt.decode(login_response.json["access_token"], options={"verify_signature": False})
    claims["exp"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    expired = jwt.encode(claims, private, algorithm="RS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401

    other_private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    invalid = jwt.encode({**claims, "exp": datetime.now(timezone.utc) + timedelta(minutes=1)}, other_private, algorithm="RS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {invalid}"}).status_code == 401


def test_health_endpoints(client):
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200
