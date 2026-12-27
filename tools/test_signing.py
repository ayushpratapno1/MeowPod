"""Test with an isolated key that is never published or used for an APK."""
import base64
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import unittest
from importlib.util import find_spec

if not find_spec("cryptography"):
    raise unittest.SkipTest("Signing test requires phone requirements")

from setup_signing import create, credentials


class SigningTests(unittest.TestCase):
    def test_reusable_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "backup.p12"
            password = secrets.token_urlsafe(24).encode()
            create(path, password)
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                create(path, password)
            self.assertEqual(path.read_bytes(), original)
            with self.assertRaises(ValueError):
                credentials(path, b"incorrect")
            first, second = credentials(path, password), credentials(path, password)
            self.assertEqual(first["fingerprint"], second["fingerprint"])
            self.assertNotEqual(first["password"], second["password"])
            if shutil.which("keytool"):
                for bundle in (first, second):
                    ci = path.with_name("test.p12")
                    ci.write_bytes(base64.b64decode(bundle["store"]))
                    cert = subprocess.check_output(["keytool", "-exportcert", "-keystore", str(ci),
                        "-alias", "meowpod", "-storetype", "PKCS12", "-storepass:env", "TEST_PASS"],
                        env={**os.environ, "TEST_PASS":bundle["password"]})
                    import hashlib
                    self.assertEqual(hashlib.sha256(cert).hexdigest(), first["fingerprint"])
