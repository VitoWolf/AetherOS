"""RC4 authentication, opt-in and compensating-recovery failure tests.

Real GPG signatures and Debian archive metadata are exercised. Host dpkg is
never changed; state mutations are injected only at the package-process seam.
"""
import contextlib
import base64
import copy
import datetime as dt
from email.utils import format_datetime
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import time
import struct
from types import SimpleNamespace
import unittest
from unittest import mock

SYSTEM = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("system_rc4_test", SYSTEM / "aether_system.py")
core = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(core)
auto = core.automation_module()
guard = auto.recovery


def result(stdout="", code=0, stderr=""):
    return subprocess.CompletedProcess([], code, stdout, stderr)


def fixture_read(path, limit):
    # Fixtures are owned by the unprivileged CI user; actual root path/owner
    # guards are covered separately and by the installed-VM qualification.
    value = Path(path).read_bytes()
    if len(value) > limit:
        raise guard.RecoveryError("Fixture too large")
    return value


def verifier_run(argv, timeout=30):
    # A Debian SDK may supply gpgv outside /usr/bin on an unprivileged builder.
    # Only the test process remaps the executable; production keeps fixed paths.
    if argv[0] == "/usr/bin/gpgv":
        argv = [shutil.which("gpgv"), *argv[1:]]
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                          env=core.SAFE_ENV, stdin=subprocess.DEVNULL, check=False)


def release(index, at=None, **changes):
    now = at or dt.datetime.now(dt.timezone.utc)
    data = {"Origin": "Aether OS", "Suite": "preview", "Codename": "preview", "Components": "main",
            "Date": format_datetime(now, usegmt=True),
            "Valid-Until": format_datetime(now + dt.timedelta(days=90), usegmt=True)}
    data.update(changes)
    text = "".join(f"{key}: {value}\n" for key, value in data.items())
    return text + f"SHA256:\n {hashlib.sha256(index).hexdigest()} {len(index)} main/binary-amd64/Packages\n"


def ephemeral_sign_without_agent(text):
    """Test-only RFC4880 RSA fixture for builders that prohibit Unix sockets.

    Key generation/signing use cryptography's OpenSSL backend. gpgv independently
    verifies the public key, certification and cleartext signature; no production
    key or signature is present. This is never installed with Aether packages.
    """
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    numbers = key.public_key().public_numbers()
    timestamp = struct.pack(">I", int(time.time()))

    def mpi(number):
        return struct.pack(">H", number.bit_length()) + number.to_bytes((number.bit_length() + 7) // 8, "big")

    def packet(kind, body):
        return bytes([0xC0 | kind, 255]) + struct.pack(">I", len(body)) + body

    public = b"\x04" + timestamp + b"\x01" + mpi(numbers.n) + mpi(numbers.e)
    key_hash_data = b"\x99" + struct.pack(">H", len(public)) + public
    fingerprint = hashlib.sha1(key_hash_data).digest()

    def signature(kind, payload):
        hashed = b"\x05\x02" + timestamp + b"\x16\x21\x04" + fingerprint
        header = bytes([4, kind, 1, 8]) + struct.pack(">H", len(hashed)) + hashed
        data = payload + header + b"\x04\xff" + struct.pack(">I", len(header))
        digest = hashlib.sha256(data).digest()
        signed = key.sign(data, padding.PKCS1v15(), hashes.SHA256())
        issuer = b"\x09\x10" + fingerprint[-8:]
        return packet(2, header + struct.pack(">H", len(issuer)) + issuer + digest[:2] + mpi(int.from_bytes(signed, "big")))

    uid = b"Disposable Aether test"
    public_key = packet(6, public) + packet(13, uid) + signature(0x13, key_hash_data + b"\xb4" + struct.pack(">I", len(uid)) + uid)
    cleartext = "\n".join(line.rstrip(" \t\r") for line in text.rstrip("\n").splitlines())
    signed = signature(1, cleartext.replace("\n", "\r\n").encode())
    crc = 0xB704CE
    for byte in signed:
        crc ^= byte << 16
        for _ in range(8):
            crc <<= 1
            if crc & 0x1000000:
                crc ^= 0x1864CFB
    armor = base64.b64encode(signed).decode()
    armor = "\n".join(armor[i:i + 64] for i in range(0, len(armor), 64))
    cleartext = "\n".join("- " + line if line.startswith("-") else line for line in cleartext.splitlines())
    inrelease = ("-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\n" + cleartext +
                 "\n-----BEGIN PGP SIGNATURE-----\n\n" + armor + "\n=" +
                 base64.b64encode((crc & 0xFFFFFF).to_bytes(3, "big")).decode() + "\n-----END PGP SIGNATURE-----\n").encode()
    return public_key, fingerprint.hex().upper(), inrelease


class SignedFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        missing = [command for command in ("gpg", "gpgv", "dpkg-deb", "dpkg-scanpackages") if not shutil.which(command)]
        if missing:
            raise RuntimeError("Signed OTA tests require: " + ", ".join(missing))
        cls.temporary = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.temporary.name)
        cls.pool = cls.directory / "site/pool/preview"
        cls.pool.mkdir(parents=True)
        cls.old, cls.new = "1.0.0~rc3", "1.0.0~rc4"
        for version in (cls.old, cls.new):
            for name in guard.COMPONENTS:
                archive = cls.directory / (name + "-" + version)
                (archive / "DEBIAN").mkdir(parents=True)
                arch = "amd64" if name == "aether-control" else "all"
                dependency = f"Depends: aether-runtime (= {version})\n" if name != "aether-runtime" else ""
                (archive / "DEBIAN/control").write_text(
                    f"Package: {name}\nVersion: {version}\nArchitecture: {arch}\n{dependency}"
                    "Maintainer: QA <qa@localhost>\nDescription: disposable OTA fixture\n")
                payload = archive / "usr/share/aether-fixture"
                payload.mkdir(parents=True)
                (payload / name).write_text(version + "\n")
                subprocess.run(["dpkg-deb", "--build", "--root-owner-group", str(archive),
                                str(cls.pool / f"{name}_{version}_{arch}.deb")], check=True, capture_output=True)
        cls.index = subprocess.check_output(["dpkg-scanpackages", "--multiversion", "pool/preview", "/dev/null"],
                                            cwd=cls.directory / "site", stderr=subprocess.DEVNULL)
        cls.parsed = auto.parse_index(cls.index, "preview")
        cls.keyhome = cls.directory / "key"
        cls.keyhome.mkdir(mode=0o700)
        cls.gpg = ["gpg", "--homedir", str(cls.keyhome), "--batch", "--pinentry-mode", "loopback", "--passphrase", ""]
        generated = subprocess.run(cls.gpg + ["--quick-generate-key", "Disposable Aether test", "ed25519", "sign", "0"], capture_output=True)
        cls.keyfile = cls.directory / "key.gpg"
        cls.release = cls.directory / "Release"
        cls.release.write_text(release(cls.index))
        cls.signed = cls.directory / "InRelease"
        if generated.returncode == 0:
            listing = subprocess.check_output(cls.gpg + ["--with-colons", "--list-keys"], text=True, stderr=subprocess.DEVNULL)
            cls.fingerprint = next(line.split(":")[9] for line in listing.splitlines() if line.startswith("fpr:"))
            cls.keyfile.write_bytes(subprocess.check_output(cls.gpg + ["--export", cls.fingerprint]))
            subprocess.run(cls.gpg + ["--yes", "--digest-algo", "SHA256", "--output", str(cls.signed), "--clearsign", str(cls.release)],
                           check=True, capture_output=True)
        elif b"gpg-agent" in generated.stderr:
            public, cls.fingerprint, signed = ephemeral_sign_without_agent(cls.release.read_text())
            cls.keyfile.write_bytes(public)
            cls.signed.write_bytes(signed)
        else:
            raise RuntimeError("Disposable signing key generation failed: " + generated.stderr.decode(errors="replace"))
        cls.source = cls.directory / "source.sources"
        cls.source.write_text("Types: deb\n")
        cls.remote = cls.directory / "remote.json"
        cls.remote.write_text("{}")

    @classmethod
    def tearDownClass(cls):
        subprocess.run(["gpgconf", "--homedir", str(cls.keyhome), "--kill", "gpg-agent"], capture_output=True)
        cls.temporary.cleanup()

    def make_record(self):
        record = {"schema_version": 1, "id": "ota-20261215T120000Z-12345678", "state": "installing",
                  "attempts": 0, "from_version": self.old, "to_version": self.new, "before": [], "after": [],
                  "desktop_recovery_sha256": hashlib.sha256(b"# disposable user-session fixture\n").hexdigest()}
        for group, version in (("before", self.old), ("after", self.new)):
            for name in guard.COMPONENTS:
                item = self.parsed[(name, version)]
                record[group].append({k: item[k] for k in ("name", "version", "architecture", "size", "sha256")}
                                     | {"file": f"{record['id']}/{group}/{name}.deb"})
        return record

    def populate(self, root, record):
        (root / "desktop-session.py").write_bytes(b"# disposable user-session fixture\n")
        for group in ("before", "after"):
            for item in record[group]:
                path = root / item["file"]
                path.parent.mkdir(parents=True, exist_ok=True)
                source = self.parsed[(item["name"], item["version"])]["filename"]
                path.write_bytes((self.directory / "site" / source).read_bytes())

    def test_real_signature_index_and_enrolled_fingerprint_are_verified(self):
        with tempfile.TemporaryDirectory() as temporary, contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(guard, "ROOT", Path(temporary)))
            stack.enter_context(mock.patch.object(guard, "checked_directory"))
            stack.enter_context(mock.patch.object(guard, "read_safe", side_effect=fixture_read))
            stack.enter_context(mock.patch.object(core, "run", side_effect=verifier_run))
            for name, value in (("REMOTE_SOURCE", self.source), ("REMOTE_STATE", self.remote), ("REMOTE_KEY", self.keyfile)):
                stack.enter_context(mock.patch.object(core, name, value))
            enrolled = {"url": "https://qa.invalid/AetherOS", "channel": "preview", "fingerprint": self.fingerprint}
            stack.enter_context(mock.patch.object(core, "remote_repository", return_value=enrolled))
            stack.enter_context(mock.patch.object(auto, "fetch_bytes", side_effect=lambda url, limit:
                                                 self.signed.read_bytes() if url.endswith("InRelease") else self.index))
            verified = auto.fetch_index(core)
            self.assertEqual(len(verified["packages"]), 12)
            self.assertEqual(verified["repository"]["fingerprint"], self.fingerprint)
            enrolled["fingerprint"] = "0" * 40
            with self.assertRaisesRegex(guard.RecoveryError, "signature"):
                auto.fetch_index(core)

    def test_signed_index_tamper_and_invalid_signature_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary, contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(guard, "ROOT", Path(temporary)))
            stack.enter_context(mock.patch.object(guard, "checked_directory"))
            stack.enter_context(mock.patch.object(guard, "read_safe", side_effect=fixture_read))
            stack.enter_context(mock.patch.object(core, "run", side_effect=verifier_run))
            for name, value in (("REMOTE_SOURCE", self.source), ("REMOTE_STATE", self.remote), ("REMOTE_KEY", self.keyfile)):
                stack.enter_context(mock.patch.object(core, name, value))
            stack.enter_context(mock.patch.object(core, "remote_repository", return_value={"url": "https://qa.invalid/AetherOS", "channel": "preview", "fingerprint": self.fingerprint}))
            with mock.patch.object(auto, "fetch_bytes", side_effect=lambda url, limit:
                                   self.signed.read_bytes() if url.endswith("InRelease") else self.index + b"X"):
                with self.assertRaisesRegex(guard.RecoveryError, "checksum"):
                    auto.fetch_index(core)
            damaged = self.signed.read_bytes().replace(b"Origin: Aether OS", b"Origin: Modified!")
            with mock.patch.object(auto, "fetch_bytes", return_value=damaged):
                with self.assertRaisesRegex(guard.RecoveryError, "signature"):
                    auto.fetch_index(core)

    def test_six_real_debs_have_exact_identity_and_acyclic_version_dependencies(self):
        record = self.make_record()
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(guard, "read_safe", side_effect=fixture_read):
            root = Path(temporary)
            self.populate(root, record)
            with mock.patch.object(guard, "ROOT", root):
                self.assertEqual(len(guard.verify_archives(record, "before")), 6)
                self.assertEqual(len(guard.verify_archives(record, "after")), 6)
                target = root / record["before"][0]["file"]
                target.write_bytes(target.read_bytes() + b"tampered")
                with self.assertRaisesRegex(guard.RecoveryError, "checksum"):
                    guard.verify_archives(record, "before")

    def test_archive_identity_cannot_be_substituted_even_with_matching_hash(self):
        record = self.make_record()
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(guard, "read_safe", side_effect=fixture_read):
            root = Path(temporary)
            self.populate(root, record)
            item = record["before"][0]
            wrong = root / record["before"][1]["file"]
            data = wrong.read_bytes()
            (root / item["file"]).write_bytes(data)
            item.update(size=len(data), sha256=hashlib.sha256(data).hexdigest())
            with mock.patch.object(guard, "ROOT", root), self.assertRaisesRegex(guard.RecoveryError, "identity"):
                guard.verify_archives(record, "before")

    def test_cache_directory_sync_failure_aborts_before_package_mutation(self):
        # A written file is not a durable recovery archive until its renamed
        # directory entry is committed. A failed fsync must leave no receipt
        # claiming the previous package set is ready and must never reach APT.
        installed = {name: {"version": self.old, "status": "installed"} for name in guard.COMPONENTS}
        index = {"packages": self.parsed, "release_sha256": "0" * 64,
                 "repository": {"url": "https://qa.invalid/AetherOS", "channel": "preview", "fingerprint": self.fingerprint}}
        with tempfile.TemporaryDirectory() as temporary, contextlib.ExitStack() as stack:
            root = Path(temporary)
            stack.enter_context(mock.patch.object(guard, "ROOT", root))
            stack.enter_context(mock.patch.object(guard, "checked_directory", side_effect=lambda path, create=False:
                                path.mkdir(parents=True, exist_ok=True) if create else None))
            stack.enter_context(mock.patch.object(guard, "sync_directory", side_effect=OSError("Injected directory fsync failure")))
            stack.enter_context(mock.patch.object(guard, "load", return_value=None))
            stack.enter_context(mock.patch.object(guard, "component_state", return_value=installed))
            saved = stack.enter_context(mock.patch.object(guard, "save"))
            stack.enter_context(mock.patch.object(core, "require_root"))
            stack.enter_context(mock.patch.object(core, "maintenance_lock", side_effect=contextlib.nullcontext))
            stack.enter_context(mock.patch.object(core, "update_inhibitor", side_effect=contextlib.nullcontext))
            stack.enter_context(mock.patch.object(core, "progress"))
            stack.enter_context(mock.patch.object(core, "preflight", return_value={"allowed": True, "blockers": []}))
            applied = stack.enter_context(mock.patch.object(core, "apt_operation"))
            stack.enter_context(mock.patch.object(auto, "fetch_index", return_value=index))
            stack.enter_context(mock.patch.object(auto, "download_response", side_effect=lambda url:
                                (self.directory / "site" / url.removeprefix("https://qa.invalid/AetherOS/")).open("rb")))
            with self.assertRaisesRegex(OSError, "fsync failure"):
                auto.upgrade(core)
            saved.assert_not_called()
            applied.assert_not_called()
            self.assertFalse((root / "active.json").exists())

    def test_release_plan_uses_debian_order_and_requires_previous_six_archives(self):
        installed = {name: {"version": self.old, "status": "installed"} for name in guard.COMPONENTS}
        with mock.patch.object(guard, "component_state", return_value=installed):
            plan = auto.release_plan(core, {"packages": self.parsed})
            self.assertEqual(plan["candidate_version"], self.new)
            self.assertTrue(plan["rollback_ready_to_download"])
            incomplete = dict(self.parsed)
            incomplete.pop(("aether-runtime", self.old))
            plan = auto.release_plan(core, {"packages": incomplete})
            self.assertFalse(plan["rollback_ready_to_download"])
            installed["aether-runtime"]["version"] = "0.9"
            with self.assertRaisesRegex(guard.RecoveryError, "mixed versions"):
                auto.release_plan(core, {"packages": self.parsed})

    def test_failed_or_interrupted_install_restores_and_verifies_exact_previous_set(self):
        record = self.make_record()
        partial = {item["name"]: {"version": item["version"], "status": "unpacked"} for item in record["after"]}
        previous = {item["name"]: {"version": item["version"], "status": "installed"} for item in record["before"]}
        simulation = "\n".join(f"Inst {name} [{self.new}] ({self.old} local [all])" for name in guard.COMPONENTS)
        with tempfile.TemporaryDirectory() as temporary, contextlib.ExitStack() as stack:
            root = Path(temporary)
            self.populate(root, record)
            stack.enter_context(mock.patch.object(guard, "ROOT", root))
            stack.enter_context(mock.patch.object(guard, "read_safe", side_effect=fixture_read))
            stack.enter_context(mock.patch.object(guard, "checked_directory", side_effect=lambda path, create=False:
                                path.mkdir(parents=True, exist_ok=True) if create else None))
            stack.enter_context(mock.patch.object(guard.os, "geteuid", return_value=0))
            stack.enter_context(mock.patch.object(guard, "component_state", side_effect=[partial, previous]))
            real_run = guard.run
            stack.enter_context(mock.patch.object(guard, "run", side_effect=lambda args, timeout=30:
                                                 result(simulation) if "--simulate" in args else result() if "--audit" in args else real_run(args, timeout)))
            applied = stack.enter_context(mock.patch.object(guard, "package_operation"))
            outcome = guard.restore(record)
            self.assertTrue(outcome["changed"])
            self.assertEqual(outcome["state"], "restored")
            self.assertEqual(record["attempts"], 1)
            self.assertEqual(json.loads((root / "active.json").read_text())["state"], "restored")
            args = applied.call_args.args[0]
            self.assertIn("--allow-downgrades", args)
            self.assertIn("--no-download", args)
            self.assertEqual(len([s for s in args if s.endswith(".deb")]), 6)

    def test_completed_new_versions_after_lost_receipt_are_confirmed_without_rollback(self):
        record = self.make_record()
        complete = {item["name"]: {"version": item["version"], "status": "installed"} for item in record["after"]}
        with mock.patch.object(guard.os, "geteuid", return_value=0), mock.patch.object(guard, "component_state", return_value=complete), \
             mock.patch.object(guard, "verify_dpkg_clean"), mock.patch.object(guard, "save"), \
             mock.patch.object(guard, "package_operation") as apply:
            outcome = guard.restore(record)
            self.assertFalse(outcome["changed"])
            self.assertEqual(outcome["state"], "succeeded")
            apply.assert_not_called()

    def test_tampered_receipt_unknown_version_and_attempt_limit_block_before_install(self):
        for kind in ("traversal", "duplicate", "version", "attempts"):
            record = self.make_record()
            installed = {item["name"]: {"version": item["version"], "status": "unpacked"} for item in record["after"]}
            if kind == "traversal":
                record["before"][0]["file"] = "../../etc/shadow"
            elif kind == "duplicate":
                record["before"][1] = copy.deepcopy(record["before"][0])
            elif kind == "version":
                installed["aether-control"]["version"] = "99.0.0"
            else:
                record["attempts"] = 2
            with mock.patch.object(guard.os, "geteuid", return_value=0), mock.patch.object(guard, "component_state", return_value=installed), \
                 mock.patch.object(guard, "package_operation") as apply, self.assertRaises(guard.RecoveryError):
                guard.restore(record)
            apply.assert_not_called()


class MetadataTests(unittest.TestCase):
    def test_private_apt_cache_cleans_only_owned_atomic_temporaries_and_rejects_unsafe_entries(self):
        original_lstat = Path.lstat

        def fixture_owner(path):
            fields = list(original_lstat(path))
            fields[4] = 0  # Fixture UID only; real modes, links and sizes remain.
            return os.stat_result(fields)

        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(guard, "checked_directory"):
            cache = Path(temporary)
            archive = cache / "aether-runtime_1.0.0~rc3_all.deb"
            archive.write_bytes(b"bounded cached fixture")
            unfinished = cache / ".aether-abcdefgh"
            unfinished.write_bytes(b"interrupted atomic copy")
            with mock.patch.object(Path, "lstat", autospec=True, side_effect=fixture_owner):
                guard.validate_apt_cache_directory(cache, {archive.name}, remove_stale=True)
                self.assertFalse(unfinished.exists())
                self.assertTrue(archive.exists())
                unexpected = cache / "personal-note.txt"
                unexpected.write_bytes(b"leave untouched")
                with self.assertRaises(guard.RecoveryError):
                    guard.validate_apt_cache_directory(cache)
                self.assertEqual(unexpected.read_bytes(), b"leave untouched")
                unexpected.unlink()
                linked = cache / "aether-release_1.0.0~rc3_all.deb"
                linked.symlink_to(archive)
                with self.assertRaises(guard.RecoveryError):
                    guard.validate_apt_cache_directory(cache)
                linked.unlink()
                os.link(archive, linked)
                with self.assertRaises(guard.RecoveryError):
                    guard.validate_apt_cache_directory(cache)
                linked.unlink()
                archive.chmod(0o666)
                with self.assertRaises(guard.RecoveryError):
                    guard.validate_apt_cache_directory(cache)

    def test_old_transaction_pruning_accepts_private_apt_cache_without_touching_unknown_files(self):
        original_lstat = Path.lstat

        def fixture_owner(path):
            fields = list(original_lstat(path))
            fields[4] = 0
            return os.stat_result(fields)

        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(guard, "checked_directory"), \
             mock.patch.object(Path, "lstat", autospec=True, side_effect=fixture_owner):
            root = Path(temporary)
            stage = root / "ota-20261215T120000Z-12345678"
            for name in ("before", "after", "apt-cache/partial"):
                (stage / name).mkdir(parents=True, exist_ok=True)
            (stage / "before/aether-runtime.deb").write_bytes(b"old")
            (stage / "after/aether-runtime.deb").write_bytes(b"new")
            (stage / "apt-cache/aether-runtime_1.0.0~rc3_all.deb").write_bytes(b"old copy")
            (stage / "apt-cache/lock").touch()
            unknown = stage / "apt-cache/do-not-delete"
            unknown.write_bytes(b"unexpected")
            with mock.patch.object(guard, "ROOT", root):
                with self.assertRaises(guard.RecoveryError):
                    auto.remove_owned_cache(stage)
                self.assertTrue(unknown.exists())
                unknown.unlink()
                auto.remove_owned_cache(stage)
                self.assertFalse(stage.exists())

    def test_expired_future_missing_and_wrong_channel_metadata_are_rejected(self):
        index = b"package test"
        now = dt.datetime.now(dt.timezone.utc)
        for changes in ({"Valid-Until": format_datetime(now - dt.timedelta(days=1), usegmt=True)},
                        {"Date": format_datetime(now + dt.timedelta(days=1), usegmt=True)},
                        {"Valid-Until": ""}, {"Suite": "stable"}, {"Origin": "Other"}):
            with self.assertRaises(guard.RecoveryError):
                auto.parse_release(release(index, **changes), "preview", at=now)

    def test_duplicate_fields_and_host_paths_are_rejected(self):
        with self.assertRaises(guard.RecoveryError):
            auto.fields("Package: aether-control\nPackage: aether-runtime\n")
        entry = ("Package: aether-runtime\nVersion: 1.0.0~rc4\nArchitecture: all\nSize: 1\nSHA256: " + "0" * 64 + "\nFilename: ../../outside.deb\n").encode()
        with self.assertRaisesRegex(guard.RecoveryError, "path"):
            auto.parse_index(entry, "preview")
        with self.assertRaisesRegex(guard.RecoveryError, "HTTPS"):
            auto.download_response("http://insecure.invalid/archive")

    def test_apt_simulation_rejects_removal_extra_dependency_and_wrong_version(self):
        expected = dict.fromkeys(guard.COMPONENTS, "1.0.0~rc3")
        for output in ("Remv aether-control [1.0.0~rc4]", "Inst libc6 [2.41] (2.42 repo)",
                       "Conf unrelated-service (1.0 Debian)", "Inst aether-control [1.0.0~rc4] (0.9.0 local)"):
            with self.assertRaises(guard.RecoveryError):
                guard.ensure_component_only_simulation(output, expected)

    def test_secure_reader_rejects_symlink_and_nonroot_writable_or_hardlinked_file(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(guard, "checked_directory"):
            root = Path(temporary)
            target = root / "target"
            target.write_bytes(b"data")
            link = root / "link"
            link.symlink_to(target)
            with self.assertRaises(OSError):
                guard.read_safe(link, 100)
            info = target.stat()
            metadata = dict(st_mode=stat.S_IFREG | 0o644, st_uid=0, st_nlink=1, st_size=4)
            for changed in ({"st_uid": 1000}, {"st_mode": stat.S_IFREG | 0o666}, {"st_nlink": 2}, {"st_size": 101}):
                with mock.patch.object(guard.os, "fstat", return_value=SimpleNamespace(**(metadata | changed))), \
                     self.assertRaises(guard.RecoveryError):
                    guard.read_safe(target, 100)


class AutomationGateTests(unittest.TestCase):
    def test_missing_or_corrupt_settings_are_off_and_automatic_reboot_is_never_enabled(self):
        with mock.patch.object(auto, "persisted", return_value={}):
            config = auto.configuration()
            self.assertEqual(config["mode"], "off")
            self.assertFalse(config["automatic_restart"])
        with mock.patch.object(auto, "persisted", return_value={"mode": "surprise", "automatic_restart": True}):
            self.assertEqual(auto.configuration()["mode"], "off")
            self.assertFalse(auto.configuration()["automatic_restart"])

    def test_disabled_timer_does_not_query_network_or_change_packages(self):
        with mock.patch.object(core, "require_root"), mock.patch.object(auto, "configuration", return_value={"mode": "off"}), \
             mock.patch.object(core, "run") as execute, mock.patch.object(auto, "fetch_index") as fetch:
            self.assertEqual(auto.automatic_run(core)["status"], "disabled")
            execute.assert_not_called()
            fetch.assert_not_called()

    def test_power_network_metering_and_idle_are_all_fail_closed(self):
        battery = {"present": True, "power_source": "ac", "percent": 40}
        # A fresh CI runner may have less than 30 minutes of uptime. Keep the
        # logind timestamp and monotonic clock in the same explicit test epoch
        # instead of inventing a negative uint64 IdleSinceHintMonotonic value.
        uptime, idle_since = 7200, 5400
        values = {"State": "u 70", "Connectivity": "u 4", "Metered": "u 2", "IdleHint": "b true",
                  "IdleSinceHintMonotonic": f"t {idle_since * 1000000}"}
        with mock.patch.object(core, "battery_preflight", return_value=battery), \
             mock.patch.object(auto.time, "monotonic", return_value=uptime), \
             mock.patch.object(core, "run", side_effect=lambda args, timeout=30: result(values.get(args[-1], ""))), \
             mock.patch.object(core, "preflight", return_value={"blockers": [], "allowed": True}):
            self.assertTrue(auto.automatic_conditions(core)["allowed"])
            for key, value in (("Metered", "u 1"), ("Metered", "u 0"), ("State", "u 60"),
                               ("Connectivity", "u 2"), ("IdleHint", "b false"), ("IdleSinceHintMonotonic", ""),
                               ("IdleSinceHintMonotonic", "t -1"),
                               ("IdleSinceHintMonotonic", f"t {(uptime - 60) * 1000000}"),
                               ("IdleSinceHintMonotonic", f"t {(uptime + 1) * 1000000}")):
                old = values[key]
                values[key] = value
                self.assertFalse(auto.automatic_conditions(core)["allowed"], key)
                values[key] = old
            battery["power_source"] = "unknown"
            self.assertFalse(auto.automatic_conditions(core)["allowed"])

    def test_all_new_mutations_require_root_before_work(self):
        with mock.patch.object(core.os, "geteuid", return_value=1000), mock.patch.object(core, "run") as execute:
            for operation in (lambda: auto.set_mode(core, "install"), lambda: auto.upgrade(core),
                              lambda: auto.rollback(core), lambda: auto.automatic_run(core)):
                with self.assertRaises(core.SystemError):
                    operation()
            execute.assert_not_called()

    def test_timer_is_optin_coalesced_and_never_wakes_suspended_machine(self):
        timer = (SYSTEM / "config/aether-auto-update.timer").read_text()
        self.assertIn("WakeSystem=false", timer)
        self.assertIn("RandomizedDelaySec=45m", timer)
        self.assertIn("AccuracySec=15m", timer)
        installer = (SYSTEM / "install-system.sh").read_text()
        self.assertNotIn("timers.target.wants/aether-auto-update.timer", installer)


if __name__ == "__main__":
    unittest.main()
