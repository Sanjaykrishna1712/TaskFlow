"""Create local-only RS256 development keys in .local-keys/ (never commit them)."""
from pathlib import Path
import argparse

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


ROOT = Path(__file__).resolve().parents[2]
KEY_DIR = ROOT / ".local-keys"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="replace existing local development keys")
    args = parser.parse_args()
    private_path = KEY_DIR / "taskflow-dev-private.pem"
    public_path = KEY_DIR / "taskflow-dev-public.pem"
    if not args.force and (private_path.exists() or public_path.exists()):
        raise SystemExit(f"Key files already exist under {KEY_DIR}; pass --force to replace them")
    KEY_DIR.mkdir(parents=True, exist_ok=True)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    private_path.write_bytes(private_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    public_path.write_bytes(private_key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    try:
        private_path.chmod(0o600)
    except OSError:
        pass
    print(f"Created local development keys in {KEY_DIR}")
    print("Private key is for Auth Service only; public key is for Todo Service.")


if __name__ == "__main__":
    main()
