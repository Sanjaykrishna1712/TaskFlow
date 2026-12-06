"""Exercise registration, login, proxy, task CRUD, and cross-user isolation locally."""
import json
import os
import secrets
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import psycopg
from dotenv import dotenv_values


ROOT = Path(__file__).resolve().parents[2]
FRONTEND = "http://127.0.0.1:5173"


def api(path, method="GET", body=None, token=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(FRONTEND + path, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read()) if response.status != 204 else None
    except HTTPError as response:
        payload = response.read()
        return response.code, json.loads(payload) if payload else None


def main():
    auth_env = dotenv_values(ROOT / "services/auth-service/.env")
    todo_env = dotenv_values(ROOT / "services/todo-service/.env")
    email_suffix = uuid.uuid4().hex
    password = secrets.token_urlsafe(20)
    created_users = []
    task_id = None
    try:
        for name, email in (("Smoke Test One", f"smoke-one-{email_suffix}@example.test"), ("Smoke Test Two", f"smoke-two-{email_suffix}@example.test")):
            status, response = api("/api/v1/auth/register", "POST", {"name": name, "email": email, "password": password})
            assert status == 201, f"registration failed with status {status}"
            created_users.append(response["user"]["id"])
        print("Registration: 201 for two isolated test users")

        status, response = api("/api/v1/auth/login", "POST", {"email": f"smoke-one-{email_suffix}@example.test", "password": password})
        assert status == 200, f"login failed with status {status}"
        token_one = response["access_token"]
        status, response = api("/api/v1/auth/login", "POST", {"email": f"smoke-two-{email_suffix}@example.test", "password": password})
        assert status == 200, f"second login failed with status {status}"
        token_two = response["access_token"]
        print("Login: 200 for both users")

        status, task = api("/api/v1/tasks", "POST", {"title": "Local smoke test task", "priority": "HIGH", "status": "TODO"}, token_one)
        assert status == 201, f"task creation failed with status {status}"
        task_id = task["id"]
        assert task["user_id"] == created_users[0]
        print("Create task: 201; owner came from the JWT")

        status, _ = api(f"/api/v1/tasks/{task_id}", token=token_one)
        assert status == 200, f"task read failed with status {status}"
        status, updated = api(f"/api/v1/tasks/{task_id}", "PATCH", {"title": "Updated smoke test", "status": "IN_PROGRESS"}, token_one)
        assert status == 200 and updated["title"] == "Updated smoke test", f"task update failed with status {status}"
        status, listing = api("/api/v1/tasks?q=Updated%20smoke%20test", token=token_one)
        assert status == 200 and any(item["id"] == task_id for item in listing["items"]), "task search/list did not return the task"
        print("Read, update, and search: passed")

        status, _ = api(f"/api/v1/tasks/{task_id}", token=token_two)
        assert status == 404, f"second user received {status} instead of 404"
        print("Cross-user access: 404 as required")

        status, _ = api(f"/api/v1/tasks/{task_id}", "DELETE", token=token_one)
        assert status == 204, f"task delete failed with status {status}"
        print("Delete task: 204")
    finally:
        if created_users:
            database_url = auth_env.get("AUTH_DATABASE_URL")
            if database_url:
                with psycopg.connect(database_url.replace("+psycopg", "")) as connection:
                    connection.execute("DELETE FROM users WHERE id = ANY(%s::uuid[])", (created_users,))
            todo_url = todo_env.get("TODO_DATABASE_URL")
            if todo_url:
                with psycopg.connect(todo_url.replace("+psycopg", "")) as connection:
                    connection.execute("DELETE FROM tasks WHERE user_id = ANY(%s::uuid[])", (created_users,))
        print("Smoke-test accounts were removed from the local Auth database.")


if __name__ == "__main__":
    main()
