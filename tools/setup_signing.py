"""Provision the owner's long-lived MeowPod beta signing identity from a trusted laptop."""
import argparse
import base64
from datetime import datetime, timedelta, timezone
import getpass
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12

REPO = "ayushpratapno1/MeowPod"
SECRET = "MEOWPOD_BETA_SIGNING"
STORE = Path.home() / ".meowpod" / "beta.p12"


def create(path, password):
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    now = datetime.now(timezone.utc)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "MeowPod Android Beta")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=10950))
            .sign(key, hashes.SHA256()))
    data = pack(key, cert, password)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as out:
        out.write(data)


def pack(key, cert, password):
    return pkcs12.serialize_key_and_certificates(b"meowpod", key, cert, None,
                                                serialization.BestAvailableEncryption(password))


def credentials(path, password):
    key, cert, _ = pkcs12.load_key_and_certificates(path.read_bytes(), password)
    if not key or not cert:
        raise ValueError("Missing signing key or certificate")
    # Only the CI copy uses this machine-generated password.
    ci_password = secrets.token_urlsafe(32)
    return dict(store=base64.b64encode(pack(key, cert, ci_password.encode())).decode(),
                password=ci_password, fingerprint=cert.fingerprint(hashes.SHA256()).hex())


def gh(*args, **kwargs):
    return subprocess.run(["gh", *args, "--repo", "github.com/" + REPO], check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Dispatch the beta workflow after setup")
    args = parser.parse_args()
    if not sys.stdin.isatty():
        sys.exit("Run interactively on your own computer.")
    existing = json.loads(gh("secret", "list", "--json", "name", capture_output=True).stdout)
    if any(item["name"] == SECRET for item in existing):
        sys.exit("Signing already configured. Refusing to replace the identity. Run MeowPod CI on beta.")
    if STORE.exists():
        print("Reusing", STORE)
        password = getpass.getpass("Keystore password: ").encode()
    else:
        print("First setup only. If you previously signed updates, restore your backup before proceeding.")
        password = getpass.getpass("New backup password (at least 16 characters): ")
        if len(password) < 16 or password != getpass.getpass("Repeat password: "):
            sys.exit("Password too short or mismatch.")
        password = password.encode()
        create(STORE, password)
    bundle = credentials(STORE, password)
    print("Back up", STORE, "and keep the password separately.")
    print("Certificate SHA-256:", bundle["fingerprint"])
    if input(f"Configure {SECRET} as a private Actions secret for {REPO}? Type YES: ") != "YES":
        sys.exit("Local keystore retained. No upload.")
    gh("secret", "set", SECRET, input=json.dumps(bundle).encode())
    print("Signing configured.")
    if args.build:
        gh("workflow", "run", "ci.yml", "--ref", "beta")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError:
        sys.exit("Install GitHub CLI and run gh auth login, then try again.")
    except ValueError:
        sys.exit("Could not read keystore. Check your password and backup. No replacement created.")
