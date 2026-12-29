"""Unit tests of update/podup.py, in a temporary directory: the "application" is a file named health."""
import io
import os
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

sys.path.insert(0, str(Path(__file__).parent.parent / "update"))
import podup


def write_keys(directory, name):
    """Test keys exist only while the test runs."""
    key = Ed25519PrivateKey.generate()
    private, public = directory / f"{name}.pem", directory / f"{name}.pub.pem"
    private.write_bytes(key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
    public.write_bytes(key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo))
    return private, public


class PodupTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.dir = Path(temporary.name)
        self.root = self.dir / "root"
        self.private, self.public = write_keys(self.dir, "good")
        podup.CHECK_PERIOD_S = 0.01
        podup.CHECK_TIMEOUT_S = 0.3

    def bundle(self, health, key=None):
        app = self.dir / "app"
        app.mkdir(exist_ok=True)
        (app / "health").write_text(health)
        podup.pack(app, key or self.private, self.dir / "bundle")
        return self.dir / "bundle"

    def install(self, bundle):
        podup.install(bundle, self.root, self.public, restart=f"echo x >> {self.dir}/restarts",
                      check=f"grep -q good {self.root}/current/health")

    def current(self):
        return os.readlink(self.root / "current"), (self.root / "current/health").read_text()

    def restarts(self):
        return len((self.dir / "restarts").read_text().splitlines())

    def test_versions_alternate_between_the_slots(self):
        for slot, health in [("a", "good 1"), ("b", "good 2"), ("a", "good 3")]:
            self.install(self.bundle(health))
            self.assertEqual(self.current(), (slot, health))

    def test_broken_version_is_rolled_back(self):
        self.install(self.bundle("good 1"))
        with self.assertRaisesRegex(podup.UpdateError, "back to slot a, which is healthy"):
            self.install(self.bundle("broken"))
        self.assertEqual(self.current(), ("a", "good 1"))
        self.assertEqual(self.restarts(), 3)  # version 1, the broken one, version 1 again

    def refused(self, bundle):
        self.install(self.bundle("good 1"))
        with self.assertRaisesRegex(podup.UpdateError, "bad signature"):
            self.install(bundle())
        self.assertEqual(self.current(), ("a", "good 1"))
        self.assertFalse((self.root / "b").exists())
        self.assertEqual(self.restarts(), 1)

    def test_tampered_bundle_is_refused(self):
        def tampered():
            path = self.bundle("good 2")
            data = bytearray(path.read_bytes())
            data[len(data) // 2] ^= 1
            path.write_bytes(data)
            return path
        self.refused(tampered)

    def test_other_key_is_refused(self):
        other, _ = write_keys(self.dir, "other")
        self.refused(lambda: self.bundle("good 2", key=other))

    def test_truncated_bundle_is_refused(self):
        def truncated():
            path = self.bundle("good 2")
            path.write_bytes(path.read_bytes()[:40])
            return path
        self.refused(truncated)

    def test_signed_archive_cannot_write_outside_its_slot(self):
        self.install(self.bundle("good 1"))
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
            tar.addfile(tarfile.TarInfo("../escaped"))
        key = podup.load_pem_private_key(self.private.read_bytes(), password=None)
        (self.dir / "bundle").write_bytes(key.sign(buffer.getvalue()) + buffer.getvalue())
        with self.assertRaises(tarfile.OutsideDestinationError):
            self.install(self.dir / "bundle")
        self.assertFalse((self.root / "escaped").exists())
        self.assertEqual(self.current(), ("a", "good 1"))


if __name__ == "__main__":
    unittest.main()
