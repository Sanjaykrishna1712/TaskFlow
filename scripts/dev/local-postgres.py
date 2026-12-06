"""Manage an isolated local PostgreSQL 18 cluster on port 5433.

The cluster lives under the ignored .local-postgres/ directory. It does not stop,
modify, or use the separate Windows PostgreSQL service on port 5432.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import os


ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".local-postgres"
DATA = STATE / "data"
PASSWORD = STATE / "admin-password.txt"
LOG = STATE / "postgres.log"
PORT = 5433


def find_bin(name):
    executable = name + (".exe" if sys.platform == "win32" else "")
    found = shutil.which(executable)
    if found:
        return found
    candidates = sorted(Path("C:/Program Files/PostgreSQL").glob(f"*/bin/{executable}"), reverse=True)
    if candidates:
        return str(candidates[0])
    raise SystemExit(f"Could not find {executable}; install PostgreSQL 18 or add its bin directory to PATH")


def run(args, check=True):
    result = subprocess.run(args, cwd=ROOT, check=False)
    if check and result.returncode:
        raise SystemExit(result.returncode)
    return result.returncode


def start():
    STATE.mkdir(parents=True, exist_ok=True)
    initdb = find_bin("initdb")
    pg_ctl = find_bin("pg_ctl")
    if not (DATA / "PG_VERSION").exists():
        if DATA.exists() and any(DATA.iterdir()):
            raise SystemExit(f"Refusing to initialize non-empty directory: {DATA}")
        DATA.mkdir(parents=True, exist_ok=True)
        if not PASSWORD.exists():
            import secrets
            PASSWORD.write_text(secrets.token_urlsafe(36), encoding="utf-8")
            try:
                PASSWORD.chmod(0o600)
            except OSError:
                pass
        run([initdb, "-D", str(DATA), "-U", "taskflow_admin", f"--pwfile={PASSWORD}", "--auth=scram-sha-256", "--encoding=UTF8"])
    status = run([pg_ctl, "-D", str(DATA), "status"], check=False)
    if status != 0 and cluster_is_listening():
        print(f"TaskFlow PostgreSQL is already running on 127.0.0.1:{PORT}")
        return
    if status != 0:
        run([pg_ctl, "-D", str(DATA), "-l", str(LOG), "-o", f"-h 127.0.0.1 -p {PORT}", "start"])
    print(f"TaskFlow PostgreSQL is running on 127.0.0.1:{PORT}; cluster data: {DATA}")


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "start"
    if action == "start":
        start()
    elif action == "stop":
        run([find_bin("pg_ctl"), "-D", str(DATA), "stop", "-m", "fast"])
    elif action == "status":
        result = run([find_bin("pg_ctl"), "-D", str(DATA), "status"], check=False)
        if result != 0 and cluster_is_listening():
            print(f"TaskFlow PostgreSQL is running on 127.0.0.1:{PORT}")
            return 0
        return result
    else:
        raise SystemExit("Usage: python scripts/dev/local-postgres.py [start|stop|status]")
    return 0


def cluster_is_listening():
    pid_file = DATA / "postmaster.pid"
    if not pid_file.exists():
        return False
    try:
        lines = pid_file.read_text(encoding="utf-8").splitlines()
        pid = int(lines[0])
        stored_data = Path(lines[1]).resolve()
        stored_port = int(lines[3])
        if stored_data != DATA.resolve() or stored_port != PORT:
            return False
        if os.name == "nt":
            process = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, check=False)
            if process.returncode != 0 or str(pid) not in process.stdout or "postgres" not in process.stdout.lower():
                return False
        else:
            os.kill(pid, 0)
        check = subprocess.run([find_bin("pg_isready"), "-h", "127.0.0.1", "-p", str(PORT), "-q"], check=False)
        return check.returncode == 0
    except (OSError, ValueError, IndexError):
        return False


if __name__ == "__main__":
    raise SystemExit(main())
