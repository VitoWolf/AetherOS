"""Offline failure tests: real ZIPs and Git history, in-memory publication API.

No token, network request, release or source-worktree mutation is performed.
Tiny fixture payloads exercise validation; they are not bootable OS images.
"""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest import mock
from urllib.error import HTTPError
import warnings
import zipfile

SPEC = importlib.util.spec_from_file_location("qualified_publisher", Path(__file__).with_name("publish_image.py"))
publisher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(publisher)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class MemoryGitHub:
    """Record every attempted mutation and retain exact uploaded bytes."""
    prefix = "/repos/" + publisher.REPOSITORY

    def __init__(self):
        self.tag = None
        self.release = None
        self.assets = []
        self.payloads = {}
        self.mutations = []
        self.fail_upload = None

    def get(self, route, absent=False):
        if route == "/git/ref/tags/" + publisher.TAG:
            return {"object": {"type": "commit", "sha": self.tag}} if self.tag else None
        raise AssertionError("Unexpected API read: " + route)

    def all_pages(self, route):
        if route == "/releases":
            return [self.release] if self.release else []
        if route == "/releases/17/assets":
            return copy.deepcopy(self.assets)
        raise AssertionError("Unexpected API listing: " + route)

    def request(self, method, route, body):
        self.mutations.append((method, route, copy.deepcopy(body)))
        if method == "POST" and route.endswith("/git/refs"):
            assert self.tag is None
            self.tag = body["sha"]
            return {"object": {"type": "commit", "sha": self.tag}}
        if method == "POST" and route.endswith("/releases"):
            assert self.release is None
            self.release = dict(body, id=17, upload_url="https://uploads.github.com" + self.prefix + "/releases/17/assets{?name,label}")
            return copy.deepcopy(self.release)
        if method == "PATCH" and route.endswith("/releases/17"):
            self.release.update(body)
            return copy.deepcopy(self.release)
        raise AssertionError("Unexpected API mutation")

    def upload(self, release, name, size, stream):
        if name == self.fail_upload:
            raise publisher.Rejected("Injected interrupted upload")
        assert all(item["name"] != name for item in self.assets)
        data = stream.read()
        assert len(data) == size
        item = {"id": len(self.assets) + 1, "name": name, "size": size, "state": "uploaded", "digest": "sha256:" + sha(data)}
        self.payloads[item["id"]] = data
        self.assets.append(item)
        self.mutations.append(("UPLOAD", name))
        return copy.deepcopy(item)

    def remote_asset_digest(self, item):
        return sha(self.payloads[item["id"]])


class PublicationGuards(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.checkout = self.base / "source"
        self.checkout.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Disposable image QA")
        self.git("config", "user.email", "qa@localhost")
        (self.checkout / "VERSION").write_text(publisher.VERSION + "\n")
        (self.checkout / "system").mkdir()
        (self.checkout / "system/original.py").write_text("# immutable product fixture\n")
        self.commit("source")
        self.source = self.git("rev-parse", "HEAD").strip()
        self.iso = b"disposable ISO validation fixture\n" * 32
        self.manifest = {
            "schema_version": 1, "repository": publisher.REPOSITORY, "version": publisher.VERSION,
            "architecture": "amd64", "tag": publisher.TAG, "source_commit": self.source,
            "run_id": 42, "run_attempt": 1, "artifact_id": 73, "artifact_name": publisher.STEM,
            "iso": {"name": publisher.ISO, "size": len(self.iso), "sha256": sha(self.iso)}, "assets": {},
            "qualification": {"boot_verified": True, "installation_verified": True,
                              "report": publisher.QA_REPORT, "report_sha256": sha(b"Disposable test evidence only\n")}}
        self.provenance = {
            "schema_version": 1, "version": publisher.VERSION, "architecture": "amd64",
            "repository": publisher.REPOSITORY, "iso": publisher.ISO, "iso_size": len(self.iso), "iso_sha256": sha(self.iso),
            "source": {"version": publisher.VERSION, "git_commit": self.source, "git_worktree_dirty": False},
            "workflow_run": f"https://github.com/{publisher.REPOSITORY}/actions/runs/42", "run_attempt": "1",
            "private_aether_signing_key_used": False}
        self.payloads = {
            publisher.ISO: self.iso,
            publisher.ISO + ".sha256": (sha(self.iso) + "  " + publisher.ISO + "\n").encode(),
            publisher.STEM + "-packages.tsv": "".join(f"{name}\t1.0.0~rc5\t{name}\t1.0.0~rc5\n" for name in publisher.COMPONENTS).encode(),
            publisher.STEM + "-provenance.json": json.dumps(self.provenance).encode()}
        self.run = {"id": 42, "run_attempt": 1, "status": "completed", "conclusion": "success",
                    "head_sha": self.source, "path": publisher.WORKFLOW, "event": "push",
                    "head_branch": "development/rc5-experience", "repository": {"id": 19, "full_name": publisher.REPOSITORY},
                    "head_repository": {"id": 19, "full_name": publisher.REPOSITORY}}
        self.artifact = {"id": 73, "name": publisher.STEM, "expired": False,
                         "workflow_run": {"id": 42, "head_sha": self.source, "repository_id": 19, "head_repository_id": 19}}
        self.archive = self.base / "artifact.zip"
        self.write_archive()
        self.manifest_path = self.checkout / publisher.MANIFEST
        self.manifest_path.parent.mkdir(parents=True)
        self.manifest_path.write_text(json.dumps(self.manifest))
        (self.checkout / publisher.QA_REPORT).write_bytes(b"Disposable test evidence only\n")
        self.commit("qualified documentation fixture")
        self.release = self.git("rev-parse", "HEAD").strip()
        self.minimum = mock.patch.object(publisher, "MIN_ISO", 1)
        self.minimum.start()

    def tearDown(self):
        self.minimum.stop()
        self.temporary.cleanup()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.checkout), *args], text=True, stderr=subprocess.DEVNULL)

    def commit(self, title):
        self.git("add", ".")
        self.git("commit", "-qm", title)

    def write_archive(self, entries=None):
        with warnings.catch_warnings(), zipfile.ZipFile(self.archive, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            warnings.simplefilter("ignore", UserWarning)  # Deliberate duplicate-entry attack fixture.
            for name, value in (entries or self.payloads.items()):
                archive.writestr(name, value)
        data = self.archive.read_bytes()
        self.artifact.update(size_in_bytes=len(data), digest="sha256:" + sha(data))
        self.manifest["artifact_digest"] = self.artifact["digest"]
        self.manifest["assets"] = {name: {"size": len(data), "sha256": sha(data)} for name, data in self.payloads.items() if name != publisher.ISO}

    def test_ci_git_trust_is_limited_to_the_expected_repository_workspace(self):
        # Git's own ownership-test hook executes the real safe.directory guard
        # even in an unprivileged, single-UID namespace where chown is impossible.
        real_run = subprocess.run
        global_config = self.base / "isolated-global.gitconfig"
        global_config.write_text("")
        unrelated = self.base / "unrelated-checkout"
        unrelated.mkdir()
        real_run(["git", "-C", str(unrelated), "init", "-q"], check=True)
        observations = []

        def different_owner_run(command, **kwargs):
            environment = dict(kwargs["env"])
            environment.update(GIT_TEST_ASSUME_DIFFERENT_OWNER="1", GIT_CONFIG_NOSYSTEM="1",
                               GIT_CONFIG_GLOBAL=str(global_config))
            result = real_run(command, **{**kwargs, "env": environment})
            observations.append((command, result))
            return result

        context = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": publisher.REPOSITORY,
                   "GITHUB_WORKSPACE": str(self.checkout)}
        with mock.patch.dict(publisher.os.environ, context), \
             mock.patch.object(publisher.subprocess, "run", side_effect=different_owner_run):
            self.assertEqual(publisher.git(self.checkout, "rev-parse", "HEAD").stdout.decode().strip(), self.release)
            with self.assertRaises(publisher.Rejected):
                publisher.git(unrelated, "rev-parse", "--show-toplevel")
            for changed in ({"GITHUB_REPOSITORY": "someone-else/AetherOS"},
                            {"GITHUB_ACTIONS": "false"},
                            {"GITHUB_WORKSPACE": str(unrelated)}):
                with self.subTest(context=changed), mock.patch.dict(publisher.os.environ, changed):
                    with self.assertRaises(publisher.Rejected):
                        publisher.git(self.checkout, "rev-parse", "HEAD")
        self.assertIn("safe.directory=" + str(self.checkout.resolve()), observations[0][0])
        self.assertEqual(len(observations), 5)
        for command, result in observations[1:]:
            self.assertEqual(result.returncode, 128)
            self.assertIn(b"dubious ownership", result.stderr)
            self.assertFalse(any(argument.startswith("safe.directory=") for argument in command))
        self.assertEqual(global_config.read_text(), "")

    def test_complete_offline_verification_is_read_only_and_never_uses_a_token(self):
        run_path, artifact_path = self.base / "run.json", self.base / "artifact.json"
        run_path.write_text(json.dumps(self.run))
        artifact_path.write_text(json.dumps(self.artifact))
        before = {path: path.read_bytes() for path in self.checkout.rglob("*") if path.is_file()}
        with mock.patch.object(publisher, "GitHub", side_effect=AssertionError("Offline mode attempted network")), \
             mock.patch.object(publisher.sys, "stdout", new=io.StringIO()):
            self.assertEqual(publisher.main(["verify", "--checkout", str(self.checkout), "--release-sha", self.release,
                                            "--archive", str(self.archive), "--run-metadata", str(run_path),
                                            "--artifact-metadata", str(artifact_path)]), 0)
        after = {path: path.read_bytes() for path in self.checkout.rglob("*") if path.is_file()}
        self.assertEqual(before, after)

    def test_manifest_requires_actual_qualification_exact_version_and_under_two_gib(self):
        for key, value in (("architecture", "arm64"), ("version", "1.0.0"), ("run_id", True), ("source_commit", "main")):
            item = copy.deepcopy(self.manifest)
            item[key] = value
            self.manifest_path.write_text(json.dumps(item))
            with self.assertRaises(publisher.Rejected):
                publisher.load_manifest(self.manifest_path)
        item = copy.deepcopy(self.manifest)
        item["qualification"]["installation_verified"] = False
        self.manifest_path.write_text(json.dumps(item))
        with self.assertRaises(publisher.Rejected):
            publisher.load_manifest(self.manifest_path)
        item = copy.deepcopy(self.manifest)
        item["iso"]["size"] = 2 * 1024**3
        self.manifest_path.write_text(json.dumps(item))
        with self.assertRaises(publisher.Rejected):
            publisher.load_manifest(self.manifest_path)

    def test_missing_manifest_and_later_versions_skip_before_publication(self):
        self.manifest_path.unlink()
        with mock.patch.object(publisher.sys, "stdout", new=io.StringIO()) as output:
            self.assertEqual(publisher.main(["gate", "--checkout", str(self.checkout)]), 0)
            self.assertEqual(output.getvalue(), "present=false\n")
        self.manifest_path.write_text("malformed stale RC5 document")
        (self.checkout / "VERSION").write_text("1.0.0-rc.6\n")
        with mock.patch.object(publisher.sys, "stdout", new=io.StringIO()) as output:
            self.assertEqual(publisher.main(["gate", "--checkout", str(self.checkout)]), 0)
            self.assertEqual(output.getvalue(), "present=false\n")

    def test_wrong_failed_foreign_or_expired_workflow_artifacts_are_refused(self):
        for key, value in (("conclusion", "failure"), ("run_attempt", 2), ("head_sha", "f" * 40),
                           ("path", ".github/workflows/other.yml"), ("event", "pull_request")):
            run = copy.deepcopy(self.run)
            run[key] = value
            with self.assertRaises(publisher.Rejected):
                publisher.validate_run(self.manifest, run, self.artifact)
        for mutate in (lambda item: item.update(expired=True), lambda item: item.update(id=74),
                       lambda item: item["workflow_run"].update(head_repository_id=20),
                       lambda item: item["workflow_run"].update(id=43)):
            artifact = copy.deepcopy(self.artifact)
            mutate(artifact)
            with self.assertRaises(publisher.Rejected):
                publisher.validate_run(self.manifest, self.run, artifact)

    def test_changed_product_and_uncommitted_or_changed_report_stop_publication(self):
        publisher.validate_git(self.checkout, self.release, self.manifest, self.manifest_path)
        (self.checkout / "system/original.py").write_text("# changed product\n")
        with self.assertRaises(publisher.Rejected):
            publisher.validate_git(self.checkout, self.release, self.manifest, self.manifest_path)
        self.commit("changed product")
        with self.assertRaises(publisher.Rejected):
            publisher.validate_git(self.checkout, self.git("rev-parse", "HEAD").strip(), self.manifest, self.manifest_path)

    def test_source_must_be_an_ancestor_even_when_product_bytes_match(self):
        self.git("checkout", "--orphan", "unrelated-history")
        self.commit("same files without source ancestry")
        with self.assertRaises(publisher.Rejected):
            publisher.validate_git(self.checkout, self.git("rev-parse", "HEAD").strip(), self.manifest, self.manifest_path)

    def test_qualification_report_hash_must_match_the_committed_evidence(self):
        (self.checkout / publisher.QA_REPORT).write_bytes(b"Different evidence\n")
        self.commit("different report")
        with self.assertRaisesRegex(publisher.Rejected, "report hash"):
            publisher.validate_git(self.checkout, self.git("rev-parse", "HEAD").strip(), self.manifest, self.manifest_path)

    def test_zip_digest_tampering_is_rejected_before_member_processing(self):
        self.archive.write_bytes(self.archive.read_bytes() + b"tampered")
        self.artifact["size_in_bytes"] = self.archive.stat().st_size
        with self.assertRaisesRegex(publisher.Rejected, "ZIP failed SHA256"):
            publisher.inspect_bundle(self.archive, self.manifest, self.artifact)

    def test_zip_links_traversal_duplicates_and_extra_files_are_rejected(self):
        original = list(self.payloads.items())
        link = zipfile.ZipInfo(publisher.ISO)
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for entries in ([*original, ("../escape", b"bad")], [*original, original[0]],
                        [("nested/" + name, data) for name, data in original], [(link, self.iso), *original[1:]]):
            self.write_archive(entries)
            with self.assertRaises(publisher.Rejected):
                publisher.inspect_bundle(self.archive, self.manifest, self.artifact)
        self.assertFalse((self.base / "escape").exists())

    def test_rehashed_provenance_and_package_versions_still_have_semantic_checks(self):
        self.provenance["source"]["git_commit"] = "f" * 40
        self.payloads[publisher.STEM + "-provenance.json"] = json.dumps(self.provenance).encode()
        self.write_archive()
        with self.assertRaisesRegex(publisher.Rejected, "clean source"):
            publisher.inspect_bundle(self.archive, self.manifest, self.artifact)
        self.provenance["source"]["git_commit"] = self.source
        self.payloads[publisher.STEM + "-provenance.json"] = json.dumps(self.provenance).encode()
        self.payloads[publisher.STEM + "-packages.tsv"] = self.payloads[publisher.STEM + "-packages.tsv"].replace(b"1.0.0~rc5", b"1.0.0~rc3", 1)
        self.write_archive()
        with self.assertRaisesRegex(publisher.Rejected, "six exact"):
            publisher.inspect_bundle(self.archive, self.manifest, self.artifact)

    def test_draft_verified_before_publish_and_repeat_has_zero_mutations(self):
        api = MemoryGitHub()
        outcome = publisher.publish_qualified(api, self.archive, self.manifest, "a" * 64, self.release, self.checkout)
        self.assertTrue(outcome["changed"])
        self.assertFalse(api.release["draft"])
        self.assertTrue(api.release["prerelease"])
        self.assertEqual(len([item for item in api.mutations if item[0] == "UPLOAD"]), 4)
        self.assertEqual(api.mutations[-1][0], "PATCH")
        before = copy.deepcopy(api.mutations)
        result = publisher.already_published(api, self.manifest, "a" * 64, self.checkout)
        self.assertFalse(result["changed"])
        self.assertEqual(api.mutations, before)
        # No artifact/run APIs are available on this fake; durable verification
        # therefore cannot accidentally rely on the expired Actions download.

    def test_interrupted_upload_resumes_only_matching_draft_without_overwrite(self):
        api = MemoryGitHub()
        api.fail_upload = publisher.SIDE_NAMES[0]
        with self.assertRaisesRegex(publisher.Rejected, "interrupted"):
            publisher.publish_qualified(api, self.archive, self.manifest, "a" * 64, self.release, self.checkout)
        self.assertTrue(api.release["draft"])
        self.assertEqual(len(api.assets), 1)
        api.fail_upload = None
        publisher.publish_qualified(api, self.archive, self.manifest, "a" * 64, self.release, self.checkout)
        self.assertEqual(len([item for item in api.mutations if item[0] == "UPLOAD"]), 4)
        self.assertFalse(api.release["draft"])

    def test_published_tag_stays_on_first_release_after_documentation_only_changes(self):
        api = MemoryGitHub()
        publisher.publish_qualified(api, self.archive, self.manifest, "a" * 64, self.release, self.checkout)
        self.assertEqual(api.tag, self.release)
        before = copy.deepcopy(api.mutations)
        (self.checkout / "docs/later-note.md").write_text("Later documentation\n")
        self.commit("documentation only after release")
        current = self.git("rev-parse", "HEAD").strip()
        self.assertNotEqual(current, self.release)
        publisher.validate_git(self.checkout, current, self.manifest, self.manifest_path)
        self.assertFalse(publisher.already_published(api, self.manifest, "a" * 64, self.checkout)["changed"])
        self.assertEqual(api.tag, self.release)
        self.assertEqual(api.mutations, before)

    def test_existing_stable_release_is_never_changed_to_preview(self):
        api = MemoryGitHub()
        publisher.publish_qualified(api, self.archive, self.manifest, "a" * 64, self.release, self.checkout)
        api.release["prerelease"] = False
        before = copy.deepcopy(api.mutations)
        with self.assertRaises(publisher.Rejected):
            publisher.already_published(api, self.manifest, "a" * 64, self.checkout)
        self.assertEqual(api.mutations, before)

    def test_conflicting_existing_assets_or_tag_fail_before_mutation(self):
        api = MemoryGitHub()
        publisher.publish_qualified(api, self.archive, self.manifest, "a" * 64, self.release, self.checkout)
        before = copy.deepcopy(api.mutations)
        api.payloads[1] += b"changed"
        with self.assertRaisesRegex(publisher.Rejected, "SHA256 differs"):
            publisher.already_published(api, self.manifest, "a" * 64, self.checkout)
        self.assertEqual(api.mutations, before)
        api.tag = "f" * 40
        with self.assertRaises(publisher.Rejected):
            publisher.publish_qualified(api, self.archive, self.manifest, "a" * 64, self.release, self.checkout)
        self.assertEqual(api.mutations, before)

    def test_download_redirect_never_forwards_workflow_token_to_blob_storage(self):
        api = publisher.GitHub("disposable-test-token")
        redirect = HTTPError("https://api.github.com/fixture", 302, "Found",
                             {"Location": "https://disposable.blob.core.windows.net/fixture?temporary=test"}, None)
        opener = mock.Mock()
        opener.open.side_effect = [redirect, io.BytesIO(b"fixture")]
        api.opener = opener
        with api.binary("/actions/artifacts/73/zip") as stream:
            self.assertEqual(stream.read(), b"fixture")
        requests = [item.args[0] for item in opener.open.call_args_list]
        self.assertEqual(requests[0].get_header("Authorization"), "Bearer disposable-test-token")
        self.assertEqual(requests[0].get_header("Accept"), "application/vnd.github+json")
        self.assertIsNone(requests[1].get_header("Authorization"))
        for location in ("http://disposable.blob.core.windows.net/file", "https://unsafe.invalid/file"):
            opener.open.reset_mock()
            opener.open.side_effect = HTTPError("https://api.github.com/fixture", 302, "Found", {"Location": location}, None)
            with self.assertRaises(publisher.Rejected), api.binary("/actions/artifacts/73/zip"):
                pass
            self.assertEqual(opener.open.call_count, 1)

    def test_artifact_and_release_downloads_negotiate_their_actual_rest_media_types(self):
        api = publisher.GitHub("disposable-test-token")
        media = {"/actions/artifacts/73/zip": "application/vnd.github+json",
                 "/releases/assets/17": "application/octet-stream"}

        def endpoint(request, timeout):
            suffix = request.full_url.removeprefix("https://api.github.com" + api.prefix)
            if request.get_header("Accept") != media[suffix]:
                raise HTTPError(request.full_url, 415, "Unsupported Media Type", {}, None)
            return io.BytesIO(b"actual artifact or asset bytes")

        api.opener = mock.Mock()
        api.opener.open.side_effect = endpoint
        for route in media:
            with api.binary(route) as stream:
                self.assertEqual(stream.read(), b"actual artifact or asset bytes")
        api.opener.open.reset_mock()
        for route in ("/other", "/actions/artifacts/73/zip?redirect=unsafe", "/releases/assets/../17"):
            with self.assertRaises(publisher.Rejected), api.binary(route):
                pass
        api.opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
