"""Offline promotion guards with disposable Git history, ZIPs and real DEBs.

No credentials, network calls, signing or installed-package changes occur.
"""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest import mock
import warnings
import zipfile

SPEC = importlib.util.spec_from_file_location("package_promotion", Path(__file__).with_name("promote_packages.py"))
promoter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(promoter)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class PackagePromotion(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.checkout = self.base / "source"
        self.checkout.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Disposable package QA")
        self.git("config", "user.email", "qa@localhost")
        (self.checkout / "VERSION").write_text(promoter.VERSION + "\n")
        (self.checkout / "system").mkdir()
        (self.checkout / "system/product.py").write_text("# unchanged product fixture\n")
        (self.checkout / "build-tools").mkdir()
        validator = Path(__file__).resolve().parents[2] / "build-tools/validate-upgrade.py"
        (self.checkout / "build-tools/validate-upgrade.py").write_bytes(validator.read_bytes())
        self.commit("source fixture")
        self.source = self.git("rev-parse", "HEAD").strip()
        self.bundle = self.base / "packages"
        self.bundle.mkdir()
        payloads = {"aether-release": "usr/share/aether/release.json", "aether-runtime": "usr/share/aether/runtime",
                    "aether-desktop": "usr/bin/aether-desktop-migrate", "aether-control": "usr/bin/aether-control",
                    "aether-power": "usr/bin/aether-power", "aether-update": "usr/lib/aether/update_model.py"}
        for filename, name in promoter.PACKAGES.items():
            stage = self.base / name
            (stage / "DEBIAN").mkdir(parents=True)
            self.write_control(stage, name)
            path = stage / payloads[name]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("disposable package QA fixture: " + name + "\n")
            for script in (("preinst", "postinst") if name == "aether-power" else ("postinst",) if name == "aether-release" else ()):
                path = stage / "DEBIAN" / script
                path.write_text("#!/bin/sh\nexit 0\n")
                path.chmod(0o755)
            self.build_deb(stage, self.bundle / filename)
        subprocess.run(["python3", str(self.checkout / "build-tools/validate-upgrade.py"), str(self.bundle), promoter.DEB_VERSION],
                       check=True, stdout=subprocess.DEVNULL)
        (self.bundle / "SHA256SUMS").write_text("".join(sha((self.bundle / name).read_bytes()) + "  ./" + name + "\n"
                                                     for name in sorted(promoter.PACKAGES)))
        self.payloads = {name: (self.bundle / name).read_bytes() for name in promoter.FILES}
        identities = {name: {"size": len(data), "sha256": sha(data)} for name, data in self.payloads.items()}
        self.manifest = {"schema_version": 1, "repository": promoter.REPOSITORY, "version": promoter.VERSION,
                         "architecture": "amd64", "source_commit": self.source, "run_id": 42, "run_attempt": 1,
                         "artifact_id": 73, "artifact_name": promoter.ARTIFACT,
                         "packages": {name: identities[name] for name in promoter.PACKAGES},
                         "sidecars": {name: identities[name] for name in promoter.SIDECARS},
                         "qualification": {"vm_verified": True, "report": promoter.guards.QA_REPORT,
                                           "report_sha256": sha(b"Disposable VM qualification fixture\n")}}
        self.archive = self.base / "artifact.zip"
        self.write_archive()
        self.run = {"id": 42, "run_attempt": 1, "status": "completed", "conclusion": "success", "head_sha": self.source,
                    "path": promoter.WORKFLOW, "event": "push", "head_branch": "development/rc5-experience",
                    "repository": {"id": 19, "full_name": promoter.REPOSITORY}, "head_repository": {"id": 19, "full_name": promoter.REPOSITORY}}
        self.artifact = {"id": 73, "name": promoter.ARTIFACT, "expired": False, "size_in_bytes": self.manifest["artifact_size"],
                         "digest": self.manifest["artifact_digest"],
                         "workflow_run": {"id": 42, "head_sha": self.source, "repository_id": 19, "head_repository_id": 19}}
        self.manifest_path = self.checkout / promoter.MANIFEST
        self.manifest_path.parent.mkdir(parents=True)
        (self.checkout / promoter.guards.QA_REPORT).write_bytes(b"Disposable VM qualification fixture\n")
        self.commit_manifest()
        self.output = self.checkout / "dist/upgrade"
        self.output.mkdir(parents=True)
        for name in promoter.FILES:
            (self.output / name).write_bytes(b"unpromoted CI build fixture\n")
        (self.output.parent / "unrelated.txt").write_text("preserve sibling\n")

    def tearDown(self):
        self.temporary.cleanup()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.checkout), *args], text=True, stderr=subprocess.DEVNULL)

    def commit(self, message):
        self.git("add", ".")
        self.git("commit", "-qm", message)

    def commit_manifest(self):
        self.manifest_path.write_text(json.dumps(self.manifest))
        self.git("add", "docs")
        self.git("commit", "-qm", "qualified package fixture", "--allow-empty")
        self.release = self.git("rev-parse", "HEAD").strip()

    def write_control(self, stage, name, version=promoter.DEB_VERSION):
        arch = "amd64" if name == "aether-control" else "all"
        (stage / "DEBIAN/control").write_text(f"Package: {name}\nVersion: {version}\nArchitecture: {arch}\n"
                                              "Maintainer: QA <qa@localhost>\nDepends: python3\nDescription: Disposable fixture\n")

    def build_deb(self, stage, output):
        subprocess.run(["dpkg-deb", "--build", "--root-owner-group", str(stage), str(output)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def write_archive(self, entries=None):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(self.archive, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, content in (entries if entries is not None else sorted(self.payloads.items())):
                    archive.writestr(name, content)
        data = self.archive.read_bytes()
        self.manifest["artifact_digest"] = "sha256:" + sha(data)
        self.manifest["artifact_size"] = len(data)

    def extract(self):
        stage = self.base / "extracted"
        stage.mkdir()
        promoter.extract_bundle(self.archive, self.manifest, stage)
        return stage

    def api(self, token):
        case = self
        class OfflineGitHub:
            def get(self, route):
                if route == "/actions/runs/42/attempts/1":
                    return copy.deepcopy(case.run)
                if route == "/actions/artifacts/73":
                    return copy.deepcopy(case.artifact)
                raise AssertionError("Unexpected API route")
            def download_artifact(self, identifier, destination, limit):
                assert identifier == 73 and limit == case.manifest["artifact_size"]
                destination.write_bytes(case.archive.read_bytes())
        return OfflineGitHub()

    def published_ref(self, overrides=None, missing=None):
        def obj(*args, data):
            return subprocess.check_output(["git", "-C", str(self.checkout), *args], input=data).decode().strip()
        entries = []
        for name in sorted(promoter.PACKAGES):
            if name == missing:
                continue
            data = (overrides or {}).get(name, self.payloads[name])
            blob = obj("hash-object", "-w", "--stdin", data=data)
            entries.append(f"100644 blob {blob}\t{name}\n")
        preview = obj("mktree", data="".join(entries).encode())
        pool = obj("mktree", data=f"040000 tree {preview}\tpreview\n".encode())
        root = obj("mktree", data=f"040000 tree {pool}\tpool\n".encode())
        commit = obj("commit-tree", root, data=b"Disposable published-byte fixture\n")
        self.git("update-ref", "refs/remotes/origin/gh-pages", commit)
        return commit

    def test_exact_manifest_run_bundle_and_actual_deb_validator(self):
        self.assertEqual(promoter.load_manifest(self.manifest_path), self.manifest)
        promoter.validate_run(self.manifest, self.run, self.artifact)
        promoter.validate_git(self.checkout, self.release, self.manifest, self.manifest_path)
        promoter.validate_packages(self.checkout, self.extract(), self.manifest)

    def test_manifest_rejects_identity_missing_qualification_and_oversize(self):
        for key, value in (("version", "1.0.0"), ("repository", "fork/AetherOS"), ("run_attempt", True),
                           ("artifact_digest", ""), ("artifact_size", promoter.MAX_ZIP + 1), ("source_commit", "short"),
                           ("qualification", {**self.manifest["qualification"], "vm_verified": False}), ("packages", {})):
            with self.subTest(key=key):
                bad = {**self.manifest, key: value}
                self.manifest_path.write_text(json.dumps(bad))
                with self.assertRaises(promoter.Rejected):
                    promoter.load_manifest(self.manifest_path)

    def test_duplicate_json_and_manifest_symlink_are_rejected(self):
        self.manifest_path.write_text('{"schema_version":1,"schema_version":1}')
        with self.assertRaises(promoter.Rejected):
            promoter.load_manifest(self.manifest_path)
        self.manifest_path.unlink()
        self.manifest_path.symlink_to(self.checkout / "VERSION")
        with self.assertRaises(promoter.Rejected):
            promoter.load_manifest(self.manifest_path)

    def test_run_rejects_failed_foreign_workflow_fork_attempt_and_commit(self):
        for key, value in (("conclusion", "failure"), ("status", "in_progress"), ("run_attempt", 2),
                           ("path", ".github/workflows/ota-release.yml"), ("event", "pull_request"),
                           ("head_sha", "b" * 40), ("head_branch", "release/preview"),
                           ("head_repository", {"id": 20, "full_name": "fork/AetherOS"})):
            with self.subTest(key=key), self.assertRaises(promoter.Rejected):
                promoter.validate_run(self.manifest, {**self.run, key: value}, self.artifact)

    def test_artifact_rejects_other_run_name_expiry_size_and_digest(self):
        for key, value in (("id", 74), ("name", "other"), ("expired", True), ("size_in_bytes", 1),
                           ("digest", "sha256:" + "0" * 64), ("workflow_run", {**self.artifact["workflow_run"], "id": 43})):
            with self.subTest(key=key), self.assertRaises(promoter.Rejected):
                promoter.validate_run(self.manifest, self.run, {**self.artifact, key: value})

    def test_zip_digest_failure_before_extraction(self):
        data = bytearray(self.archive.read_bytes())
        data[50] ^= 1
        self.archive.write_bytes(data)
        with self.assertRaisesRegex(promoter.Rejected, "ZIP failed SHA256"):
            self.extract()

    def test_zip_rejects_duplicate_nested_symlink_and_directory_entries(self):
        rows = sorted(self.payloads.items())
        link = zipfile.ZipInfo(rows[0][0])
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        variants = [[rows[1], *rows[1:]], [("../outside", rows[0][1]), *rows[1:]],
                    [(link, b"/outside"), *rows[1:]], [(rows[0][0] + "/", b""), *rows[1:]]]
        for index, entries in enumerate(variants):
            with self.subTest(index=index):
                self.write_archive(entries)
                stage = self.base / f"bad-{index}"
                stage.mkdir()
                with self.assertRaises(promoter.Rejected):
                    promoter.extract_bundle(self.archive, self.manifest, stage)
        self.assertFalse((self.base / "outside").exists())

    def test_member_hash_and_exact_checksum_sidecar_are_required(self):
        name = next(iter(promoter.PACKAGES))
        self.payloads[name] = self.payloads[name][:-1] + bytes([self.payloads[name][-1] ^ 1])
        self.write_archive()
        with self.assertRaisesRegex(promoter.Rejected, "file failed SHA256"):
            self.extract()
        self.payloads[name] = (self.bundle / name).read_bytes()
        self.payloads["SHA256SUMS"] = b"wrong checksum statement\n"
        self.manifest["sidecars"]["SHA256SUMS"] = {"size": len(self.payloads["SHA256SUMS"]), "sha256": sha(self.payloads["SHA256SUMS"])}
        self.write_archive()
        stage = self.base / "wrong-sums"
        stage.mkdir()
        with self.assertRaisesRegex(promoter.Rejected, "checksum sidecar"):
            promoter.extract_bundle(self.archive, self.manifest, stage)

    def test_real_deb_metadata_mismatch_is_rejected(self):
        stage = self.extract()
        filename = next(name for name, package in promoter.PACKAGES.items() if package == "aether-control")
        self.write_control(self.base / "aether-control", "aether-control", "1.0.0~rc3")
        self.build_deb(self.base / "aether-control", stage / filename)
        with self.assertRaisesRegex(promoter.Rejected, "identity, ownership or dependency"):
            promoter.validate_packages(self.checkout, stage, self.manifest)

    def test_validation_report_must_regenerate_identically(self):
        stage = self.extract()
        (stage / "PACKAGE-VALIDATION.json").write_text("{}\n")
        with self.assertRaisesRegex(promoter.Rejected, "report differs"):
            promoter.validate_packages(self.checkout, stage, self.manifest)

    def test_git_rejects_product_changes_and_modified_qualification_report(self):
        (self.checkout / "system/product.py").write_text("# changed product\n")
        self.git("add", "system")
        self.git("commit", "-qm", "unsafe product change")
        release = self.git("rev-parse", "HEAD").strip()
        with self.assertRaisesRegex(promoter.Rejected, "Only docs/"):
            promoter.validate_git(self.checkout, release, self.manifest, self.manifest_path)
        self.git("reset", "--hard", self.release)
        (self.checkout / promoter.guards.QA_REPORT).write_text("changed evidence\n")
        self.git("add", "docs")
        self.git("commit", "-qm", "changed report")
        with self.assertRaisesRegex(promoter.Rejected, "report hash"):
            promoter.validate_git(self.checkout, self.git("rev-parse", "HEAD").strip(), self.manifest, self.manifest_path)

    def test_git_rejects_dirty_tree_wrong_head_and_nonancestor(self):
        with self.assertRaises(promoter.Rejected):
            promoter.validate_git(self.checkout, self.source, self.manifest, self.manifest_path)
        (self.checkout / "VERSION").write_text("dirty\n")
        with self.assertRaisesRegex(promoter.Rejected, "modified"):
            promoter.validate_git(self.checkout, self.release, self.manifest, self.manifest_path)
        self.git("restore", "VERSION")
        with self.assertRaises(promoter.Rejected):
            promoter.validate_git(self.checkout, self.release, {**self.manifest, "source_commit": "f" * 40}, self.manifest_path)

    def test_absent_manifest_and_future_version_are_noops_without_api(self):
        factory = mock.Mock(side_effect=AssertionError("No API permitted"))
        self.manifest_path.unlink()
        self.assertFalse(promoter.promote(self.checkout, self.release, factory)["promoted"])
        self.manifest_path.write_text("invalid but inapplicable\n")
        (self.checkout / "VERSION").write_text("1.0.1\n")
        self.assertFalse(promoter.promote(self.checkout, self.release, factory)["promoted"])
        factory.assert_not_called()

    def test_successful_promotion_keeps_exact_bytes_and_unrelated_files(self):
        factory = mock.Mock(wraps=self.api)
        with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": promoter.REPOSITORY, "GH_TOKEN": "offline-placeholder"}):
            result = promoter.promote(self.checkout, self.release, factory)
        self.assertTrue(result["promoted"])
        self.assertEqual(result["source"], "qualified-ci-artifact")
        factory.assert_called_once()
        self.assertEqual({name: (self.output / name).read_bytes() for name in promoter.FILES}, self.payloads)
        self.assertEqual((self.output.parent / "unrelated.txt").read_text(), "preserve sibling\n")
        self.assertEqual(sorted(p.name for p in self.output.parent.iterdir()), ["unrelated.txt", "upgrade"])

    def test_published_qualified_bytes_renew_without_api_or_expiring_artifact(self):
        commit = self.published_ref()
        self.artifact["expired"] = True
        factory = mock.Mock(side_effect=AssertionError("Expired artifact API must not be consulted"))
        with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": promoter.REPOSITORY, "GH_TOKEN": ""}):
            result = promoter.promote(self.checkout, self.release, factory)
        factory.assert_not_called()
        self.assertEqual(result["source"], "published-qualified-git")
        self.assertEqual(result["pages_commit"], commit)
        self.assertEqual({name: (self.output / name).read_bytes() for name in promoter.FILES}, self.payloads)

    def test_partial_or_mismatched_published_rc5_fails_without_ci_fallback(self):
        name = next(iter(promoter.PACKAGES))
        data = self.payloads[name]
        for mismatch in (False, True):
            with self.subTest(mismatch=mismatch):
                if mismatch:
                    self.published_ref(overrides={name: data[:-1] + bytes([data[-1] ^ 1])})
                else:
                    self.published_ref(missing=name)
                before = {name: (self.output / name).read_bytes() for name in promoter.FILES}
                factory = mock.Mock(side_effect=AssertionError("No fallback for inconsistent published RC5"))
                with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": promoter.REPOSITORY}), self.assertRaises(promoter.Rejected):
                    promoter.promote(self.checkout, self.release, factory)
                factory.assert_not_called()
                self.assertEqual({name: (self.output / name).read_bytes() for name in promoter.FILES}, before)

    def test_failed_validation_does_not_replace_existing_output(self):
        self.artifact["digest"] = "sha256:" + "0" * 64
        before = {name: (self.output / name).read_bytes() for name in promoter.FILES}
        with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": promoter.REPOSITORY}), self.assertRaises(promoter.Rejected):
            promoter.promote(self.checkout, self.release, self.api)
        self.assertEqual({name: (self.output / name).read_bytes() for name in promoter.FILES}, before)

    def test_output_links_or_unexpected_files_are_not_deleted(self):
        (self.output / "unexpected.txt").write_text("preserve\n")
        with self.assertRaises(promoter.Rejected):
            promoter.checked_output(self.output)
        self.assertTrue((self.output / "unexpected.txt").exists())
        (self.output / "unexpected.txt").unlink()
        name = next(iter(promoter.FILES))
        (self.output / name).unlink()
        (self.output / name).symlink_to(self.checkout / "VERSION")
        with self.assertRaises(promoter.Rejected):
            promoter.checked_output(self.output)
        self.assertEqual((self.checkout / "VERSION").read_text(), promoter.VERSION + "\n")


if __name__ == "__main__":
    unittest.main()
