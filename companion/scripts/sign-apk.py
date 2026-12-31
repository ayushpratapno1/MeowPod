"""Sign a clean Gradle APK using only the configured beta identity."""
import base64
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile

src = Path("android/app/build/outputs/apk/release/app-release-unsigned.apk")
tool = Path(os.environ["ANDROID_HOME"]) / "build-tools/37.0.0/apksigner"
config = json.loads(Path("app.json").read_text())["expo"]
secret = os.environ.pop("MEOWPOD_BETA_SIGNING", "")
if not secret:
    raise SystemExit("Missing MEOWPOD_BETA_SIGNING. Run tools/setup_signing.py on the owner's laptop.")
bundle = json.loads(secret)
out = Path("dist-apk")
out.mkdir(exist_ok=True)
name = f"MeowPod-{config['version']}-{config['android']['versionCode']}.apk"
with tempfile.TemporaryDirectory() as tmp:
    # The Linux runner streams PKCS#12 to apksigner without a keystore file.
    apk = Path(tmp) / name
    subprocess.run([tool, "sign", "--ks", "/dev/stdin", "--ks-type", "PKCS12", "--ks-key-alias", "meowpod",
                    "--ks-pass", "env:MEOW_PASS", "--out", apk, src],
                   input=base64.b64decode(bundle["store"], validate=True),
                   env={**os.environ, "MEOW_PASS": bundle["password"]}, check=True)
    # SDK-specific signer labels vary. Hash every verified certificate directly.
    report = subprocess.check_output([tool, "verify", "--print-certs", "--print-certs-pem", apk], text=True)
    certificates = re.findall(r"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", report, re.S)
    fingerprints = {
        hashlib.sha256(base64.b64decode("".join(body.split()), validate=True)).hexdigest()
        for body in certificates
    }
    if not fingerprints:
        raise SystemExit("No verified signing certificate returned by apksigner")
    if fingerprints != {bundle["fingerprint"]}:
        raise SystemExit("Signing certificate mismatch")
    print("Certificate SHA-256:", next(iter(fingerprints)))
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    (out / name).write_bytes(apk.read_bytes())
    (out / (name + ".sha256")).write_text(f"{digest}  {name}\n")
    print(digest, name)
