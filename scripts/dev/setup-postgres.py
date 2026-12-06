"""Create TaskFlow databases and least-privilege roles without deleting existing data."""
import json
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import quote

import psycopg
from psycopg import sql


ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".local-postgres"
ADMIN_USER = os.environ.get("PGUSER", "taskflow_admin")
HOST = os.environ.get("PGHOST", "127.0.0.1")
PORT = int(os.environ.get("PGPORT", "5433"))


def ensure_role(connection, role, credentials):
    exists = connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
    if exists:
        if role not in credentials:
            raise RuntimeError(f"Role {role} exists but its local password is not recorded; refusing to reset it")
        return False
    password = credentials.setdefault(role, secrets.token_urlsafe(36))
    connection.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(role), sql.Literal(password)))
    return True


def ensure_database(connection, name, owner):
    exists = connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
    if not exists:
        connection.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(sql.Identifier(name), sql.Identifier(owner)))
        print(f"Created database {name}")
    else:
        print(f"Database {name} already exists; preserving its data")


def configure_database(name, runtime, migrator, admin_password):
    with psycopg.connect(host=HOST, port=PORT, user=ADMIN_USER, password=admin_password, dbname=name, autocommit=True, connect_timeout=5) as connection:
        connection.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}, {} ").format(sql.Identifier(name), sql.Identifier(runtime), sql.Identifier(migrator)))
        connection.execute(sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(sql.Identifier(migrator)))
        connection.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(runtime)))
        connection.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(sql.Identifier(runtime)))
        connection.execute(sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}").format(sql.Identifier(migrator), sql.Identifier(runtime)))


def main():
    STATE.mkdir(parents=True, exist_ok=True)
    admin_path = STATE / "admin-password.txt"
    if not admin_path.exists():
        raise SystemExit("Start the isolated cluster first with: python scripts/dev/local-postgres.py start")
    admin_password = admin_path.read_text(encoding="utf-8").strip()
    credentials_path = STATE / "credentials.json"
    credentials = json.loads(credentials_path.read_text(encoding="utf-8")) if credentials_path.exists() else {}
    try:
        print(f"Connecting to the isolated PostgreSQL cluster at {HOST}:{PORT}...", flush=True)
        with psycopg.connect(host=HOST, port=PORT, user=ADMIN_USER, password=admin_password, dbname="postgres", autocommit=True, connect_timeout=5) as connection:
            for role in ("auth_app", "auth_migrator", "todo_app", "todo_migrator", "auth_test", "todo_test"):
                ensure_role(connection, role, credentials)
                credentials_path.write_text(json.dumps(credentials), encoding="utf-8")
            ensure_database(connection, "auth_db", "auth_migrator")
            ensure_database(connection, "todo_db", "todo_migrator")
            ensure_database(connection, "auth_test_db", "auth_test")
            ensure_database(connection, "todo_test_db", "todo_test")
        configure_database("auth_db", "auth_app", "auth_migrator", admin_password)
        configure_database("todo_db", "todo_app", "todo_migrator", admin_password)
        configure_database("auth_test_db", "auth_test", "auth_test", admin_password)
        configure_database("todo_test_db", "todo_test", "todo_test", admin_password)
        credentials["admin"] = admin_password
        credentials_path.write_text(json.dumps(credentials), encoding="utf-8")
        try:
            credentials_path.chmod(0o600)
        except OSError:
            pass
        write_env_files(credentials)
    except Exception as exc:
        print(f"Database setup failed: {exc}", file=sys.stderr)
        return 1
    print("TaskFlow databases and role grants are ready. Generated credentials are stored only in ignored local files.")
    return 0


def write_env_files(credentials):
    key_root = (ROOT / ".local-keys").as_posix()
    auth_url = lambda role, database: f"postgresql+psycopg://{role}:{quote(credentials[role], safe='')}@127.0.0.1:{PORT}/{database}"
    auth_values = {
        "AUTH_DATABASE_URL": auth_url("auth_app", "auth_db"),
        "AUTH_MIGRATION_DATABASE_URL": auth_url("auth_migrator", "auth_db"),
        "AUTH_TEST_DATABASE_URL": auth_url("auth_test", "auth_test_db"),
        "AUTH_JWT_PRIVATE_KEY_PATH": f"{key_root}/taskflow-dev-private.pem",
        "JWT_ISSUER": "taskflow-auth", "JWT_AUDIENCE": "taskflow-api", "AUTH_PORT": "5001",
    }
    todo_values = {
        "TODO_DATABASE_URL": auth_url("todo_app", "todo_db"),
        "TODO_MIGRATION_DATABASE_URL": auth_url("todo_migrator", "todo_db"),
        "TODO_TEST_DATABASE_URL": auth_url("todo_test", "todo_test_db"),
        "TODO_JWT_PUBLIC_KEY_PATH": f"{key_root}/taskflow-dev-public.pem",
        "JWT_ISSUER": "taskflow-auth", "JWT_AUDIENCE": "taskflow-api", "TODO_PORT": "5002",
    }
    for service, values in (("auth-service", auth_values), ("todo-service", todo_values)):
        path = ROOT / "services" / service / ".env"
        path.write_text("".join(f"{key}={value}\n" for key, value in values.items()), encoding="utf-8")
        try:
            path.chmod(0o600)
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
