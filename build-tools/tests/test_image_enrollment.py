"""Exercise the ISO's public trust bootstrap, including real disposable GPG signatures."""
import datetime as dt
from email.utils import format_datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).parents[1] / "enroll-image-ota.py"
spec = importlib.util.spec_from_file_location("image_enrollment", SOURCE)
enrollment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(enrollment)
NOW = dt.datetime(2026, 12, 15, 12, 0, tzinfo=dt.timezone.utc)


def index_bytes():
    paragraphs = []
    for name in sorted(enrollment.COMPONENTS):
        arch = "amd64" if name == "aether-control" else "all"
        paragraphs.append(f"Package: {name}\nVersion: 1.0.0~rc3\nArchitecture: {arch}\n"
                          f"Filename: pool/preview/{name}_1.0.0~rc3_{arch}.deb\nSize: 123\n"
                          f"SHA256: {'a' * 64}\n")
    return ("\n".join(paragraphs) + "\n").encode()


def release_text(created=None, expiry=None):
    index = index_bytes()
    created = NOW - dt.timedelta(hours=1) if created is None else created
    expiry = NOW + dt.timedelta(days=30) if expiry is None else expiry
    return ("Origin: Aether OS\nLabel: Aether OS\nSuite: preview\nCodename: preview\n"
            "Architectures: amd64\nComponents: main\n"
            f"Date: {format_datetime(created, usegmt=True)}\n"
            f"Valid-Until: {format_datetime(expiry, usegmt=True)}\n"
            f"SHA256:\n {hashlib.sha256(index).hexdigest()} {len(index)} main/binary-amd64/Packages\n")


class ReleaseTests(unittest.TestCase):
    def test_current_rc3_metadata_can_enroll_a_new_rc4_image(self):
        identity, created, expiry = enrollment.parse_release(release_text(), NOW)
        self.assertEqual(identity, (hashlib.sha256(index_bytes()).hexdigest(), len(index_bytes())))
        self.assertEqual(enrollment.verify_index(index_bytes()), ["1.0.0~rc3"])

    def test_expired_future_and_excessive_validity_are_rejected(self):
        for created, expiry in ((NOW - dt.timedelta(days=31), NOW),
                                (NOW + dt.timedelta(hours=1), NOW + dt.timedelta(days=1)),
                                (NOW, NOW + dt.timedelta(days=181)),
                                (NOW, NOW - dt.timedelta(hours=1))):
            with self.subTest(created=created, expiry=expiry), self.assertRaises(enrollment.EnrollmentError):
                enrollment.parse_release(release_text(created, expiry), NOW)

    def test_missing_lifetime_wrong_channel_and_duplicate_fields_are_rejected(self):
        original = release_text()
        variants = ["\n".join(line for line in original.splitlines() if not line.startswith("Valid-Until:")),
                    original.replace("Suite: preview", "Suite: stable"),
                    original.replace("Origin: Aether OS", "Origin: Other OS"),
                    original + "Date: Tue, 15 Dec 2026 10:00:00 GMT\n",
                    original.replace("amd64", "arm64")]
        for value in variants:
            with self.subTest(value=value), self.assertRaises(enrollment.EnrollmentError):
                enrollment.parse_release(value, NOW)

    def test_naive_date_and_duplicate_or_oversized_index_are_rejected(self):
        original = release_text()
        variants = [original.replace(" GMT", ""),
                    original + original.split("SHA256:\n", 1)[1],
                    original.replace(f" {len(index_bytes())} ", f" {enrollment.MAX_INDEX + 1} ")]
        for value in variants:
            with self.subTest(value=value), self.assertRaises(enrollment.EnrollmentError):
                enrollment.parse_release(value, NOW)

    def test_index_requires_six_unique_expected_components_and_safe_package_paths(self):
        original = index_bytes()
        variants = [original + original.split(b"\n\n", 1)[0] + b"\n\n",
                    original.split(b"\n\n", 1)[1],
                    original.replace(b"pool/preview/", b"pool/../"),
                    original.replace(b"Size: 123", b"Size: 0"),
                    original.replace(b"aether-control", b"foreign-control")]
        for value in variants:
            with self.subTest(value=value), self.assertRaises(enrollment.EnrollmentError):
                enrollment.verify_index(value)

    def test_network_paths_and_all_redirects_are_rejected_before_fetching(self):
        with self.assertRaises(enrollment.EnrollmentError):
            enrollment.download("../../secret", 1024)
        with self.assertRaises(enrollment.EnrollmentError):
            enrollment.NoRedirect().redirect_request(None, None, 302, "Found", {}, "http://example.test")


class ImageWriteTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.root = Path(self.scratch.name) / "rootfs"
        for relative, data in (("etc/debian_version", "13.2\n"),
                               ("usr/share/aether/build/native-build-complete", "1.0.0-rc.4\n"),
                               ("usr/bin/aether-control", "test-fixture\n")):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data)

    def tearDown(self):
        self.scratch.cleanup()

    def test_only_public_enrollment_and_scoped_receipt_are_written(self):
        enrollment.enroll(self.root, b"public-fixture", {"aether_private_key_used": False})
        source = (self.root / enrollment.PUBLIC_FILES[1]).read_text()
        self.assertIn("Signed-By: /usr/share/keyrings/aether-release.gpg\n", source)
        self.assertNotIn("trusted=yes", source)
        remote = json.loads((self.root / enrollment.PUBLIC_FILES[2]).read_text())
        self.assertEqual(remote, {"url": enrollment.BASE, "channel": "preview", "fingerprint": enrollment.PIN})
        self.assertFalse((self.root / "etc/aether-update/automation.json").exists())
        for name in enrollment.PUBLIC_FILES:
            self.assertEqual((self.root / name).stat().st_mode & 0o777, 0o644)

    def test_existing_enrollment_is_not_overwritten(self):
        enrollment.enroll(self.root, b"original", {})
        with self.assertRaises(enrollment.EnrollmentError):
            enrollment.enroll(self.root, b"replacement", {})
        self.assertEqual((self.root / enrollment.PUBLIC_FILES[0]).read_bytes(), b"original")

    def test_live_root_and_symbolic_image_paths_are_rejected(self):
        with self.assertRaises(enrollment.EnrollmentError):
            enrollment.validate_root(Path("/"))
        outside = Path(self.scratch.name) / "outside"
        outside.mkdir()
        (self.root / "usr/share/keyrings").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(enrollment.EnrollmentError):
            enrollment.enroll(self.root, b"fixture", {})
        self.assertEqual(list(outside.iterdir()), [])

    def test_failed_write_removes_only_new_files(self):
        real_open = enrollment.os.open
        def fail_third(path, flags, mode=0o777):
            if str(path).endswith("remote.json"):
                raise OSError("simulated full volume")
            return real_open(path, flags, mode)
        with patch.object(enrollment.os, "open", side_effect=fail_third):
            with self.assertRaises(OSError):
                enrollment.enroll(self.root, b"fixture", {})
        self.assertTrue(all(not (self.root / name).exists() for name in enrollment.PUBLIC_FILES))
        self.assertTrue((self.root / "usr/bin/aether-control").exists())


@unittest.skipUnless(shutil.which("gpg") and shutil.which("gpgv"), "GnuPG tools are required for real signatures")
class CryptoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory(prefix="aether-disposable-iso-signing-")
        cls.home = Path(cls.scratch.name)
        cls.gpg = ["gpg", "--batch", "--no-options", "--homedir", str(cls.home),
                   "--pinentry-mode", "loopback", "--passphrase", ""]
        subprocess.run(cls.gpg + ["--quick-generate-key", "Disposable Aether ISO test", "ed25519", "sign", "0"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        output = subprocess.check_output(cls.gpg + ["--with-colons", "--list-keys"], text=True,
                                         stderr=subprocess.DEVNULL)
        cls.pin = next(line.split(":")[9] for line in output.splitlines() if line.startswith("fpr:"))
        cls.key = subprocess.check_output(cls.gpg + ["--export", cls.pin])
        cls.secret = subprocess.check_output(cls.gpg + ["--export-secret-keys", cls.pin])

    @classmethod
    def tearDownClass(cls):
        subprocess.run(["gpgconf", "--homedir", str(cls.home), "--kill", "all"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        cls.scratch.cleanup()

    def signed(self, text):
        return subprocess.check_output(self.gpg + ["--clearsign"], input=text.encode())

    def authenticate(self, key=None, signed=None, index=None):
        contents = {"aether-release.gpg": self.key if key is None else key,
                    "dists/preview/InRelease": self.signed(release_text()) if signed is None else signed,
                    "dists/preview/main/binary-amd64/Packages": index_bytes() if index is None else index}
        with tempfile.TemporaryDirectory() as name, patch.object(enrollment, "PIN", self.pin):
            return enrollment.authenticate(Path(name), fetch=lambda relative, limit: contents[relative], at=NOW)

    def test_real_signature_and_exact_index_are_accepted(self):
        key, signed, proof = self.authenticate()
        self.assertEqual(key, self.key)
        self.assertEqual(proof["fingerprint"], self.pin)
        self.assertFalse(proof["aether_private_key_used"])
        self.assertFalse(proof["package_payloads_verified"])

    def test_private_export_is_rejected(self):
        with self.assertRaises(enrollment.EnrollmentError):
            self.authenticate(key=self.secret)

    def test_wrong_pinned_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            key = directory / "public.gpg"
            key.write_bytes(self.key)
            with self.assertRaises(enrollment.EnrollmentError):
                enrollment.verify_public_key(key, directory)

    def test_signature_tampering_is_rejected(self):
        signed = self.signed(release_text()).replace(b"Origin: Aether OS", b"Origin: Forged OS")
        with self.assertRaises((enrollment.EnrollmentError, subprocess.SubprocessError)):
            self.authenticate(signed=signed)

    def test_index_tampering_is_rejected(self):
        with self.assertRaises(enrollment.EnrollmentError):
            self.authenticate(index=index_bytes() + b"tampered")

    def test_cryptographically_signed_expired_release_is_still_rejected(self):
        expired = release_text(NOW - dt.timedelta(days=31), NOW - dt.timedelta(days=1))
        with self.assertRaises(enrollment.EnrollmentError):
            self.authenticate(signed=self.signed(expired))


if __name__ == "__main__":
    unittest.main()
