from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt


def token(key_pair, user_id=None, **overrides):
    from cryptography.hazmat.primitives import serialization
    from pathlib import Path
    private = serialization.load_pem_private_key(Path(key_pair[0]).read_bytes(), password=None)
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id or uuid4()), "iss": "taskflow-auth", "aud": "taskflow-api", "iat": now, "exp": now + timedelta(minutes=15), "jti": str(uuid4())}
    claims.update(overrides)
    return jwt.encode(claims, private, algorithm="RS256")


def auth(key_pair, user_id=None):
    return {"Authorization": f"Bearer {token(key_pair, user_id)}"}


def create(client, headers, **body):
    return client.post("/api/v1/tasks", json={"title": "Write tests", **body}, headers=headers)


def test_all_routes_require_jwt(client):
    assert client.get("/api/v1/tasks").status_code == 401
    assert create(client, {}).status_code == 401


def test_health_endpoints(client):
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200


def test_task_crud_and_owner(client, key_pair):
    owner = uuid4()
    headers = auth(key_pair, owner)
    created = create(client, headers, priority="HIGH", due_date="2026-12-10")
    assert created.status_code == 201
    task = created.json
    assert task["user_id"] == str(owner)
    assert task["status"] == "TODO"
    assert task["priority"] == "HIGH"
    assert client.get(f"/api/v1/tasks/{task['id']}", headers=headers).status_code == 200
    updated = client.patch(f"/api/v1/tasks/{task['id']}", json={"status": "COMPLETED", "description": "Done"}, headers=headers)
    assert updated.status_code == 200 and updated.json["status"] == "COMPLETED"
    assert client.delete(f"/api/v1/tasks/{task['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/tasks/{task['id']}", headers=headers).status_code == 404


def test_owner_isolation_in_list_read_patch_and_delete(client, key_pair):
    owner = uuid4()
    task = create(client, auth(key_pair, owner)).json
    other = auth(key_pair, uuid4())
    assert client.get("/api/v1/tasks", headers=other).json["items"] == []
    assert client.get(f"/api/v1/tasks/{task['id']}", headers=other).status_code == 404
    assert client.patch(f"/api/v1/tasks/{task['id']}", json={"title": "stolen"}, headers=other).status_code == 404
    assert client.delete(f"/api/v1/tasks/{task['id']}", headers=other).status_code == 404


def test_user_id_cannot_be_supplied(client, key_pair):
    response = create(client, auth(key_pair), user_id=str(uuid4()))
    assert response.status_code == 422


def test_filters_search_and_pagination(client, key_pair):
    headers = auth(key_pair)
    create(client, headers, title="Alpha planning", priority="HIGH", status="TODO", due_date="2026-12-10")
    create(client, headers, title="Beta review", priority="LOW", status="COMPLETED", due_date="2026-12-12")
    response = client.get("/api/v1/tasks?q=alpha&priority=HIGH&page=1&limit=1", headers=headers)
    assert response.status_code == 200
    assert len(response.json["items"]) == 1
    assert response.json["items"][0]["title"] == "Alpha planning"
    assert response.json["pagination"]["total_items"] == 1
    response = client.get("/api/v1/tasks?status=COMPLETED&due_after=2026-12-11", headers=headers)
    assert [task["title"] for task in response.json["items"]] == ["Beta review"]


def test_invalid_inputs_and_query_validation(client, key_pair):
    headers = auth(key_pair)
    assert create(client, headers, title="  ").status_code == 422
    assert client.get("/api/v1/tasks?limit=101", headers=headers).status_code == 422
    assert client.post("/api/v1/tasks", json={"title": "x", "user_id": "abc"}, headers=headers).status_code == 422


def test_token_claim_and_signature_rejections(client, key_pair, tmp_path):
    wrong_issuer = token(key_pair, iss="other")
    assert client.get("/api/v1/tasks", headers={"Authorization": f"Bearer {wrong_issuer}"}).status_code == 401
    wrong_audience = token(key_pair, aud="other")
    assert client.get("/api/v1/tasks", headers={"Authorization": f"Bearer {wrong_audience}"}).status_code == 401
    expired = token(key_pair, exp=datetime.now(timezone.utc) - timedelta(seconds=1))
    assert client.get("/api/v1/tasks", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    other_key = tmp_path / "other.pem"
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_key.write_bytes(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    invalid_signature = jwt.encode({"sub": str(uuid4()), "iss": "taskflow-auth", "aud": "taskflow-api", "exp": datetime.now(timezone.utc) + timedelta(minutes=1), "iat": datetime.now(timezone.utc), "jti": str(uuid4())}, private, algorithm="RS256")
    assert client.get("/api/v1/tasks", headers={"Authorization": f"Bearer {invalid_signature}"}).status_code == 401
