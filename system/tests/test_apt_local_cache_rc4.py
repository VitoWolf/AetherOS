"""Exercise APT's real local archive acquisition with six real Debian archives.

APT's state, cache, sources and configuration are temporary. Its dpkg executor
is /usr/bin/true and Debug::pkgDPkgPM prints package operations instead of
executing them. No host package, network source or root permission is needed.
The installed-VM qualification separately executes actual dpkg transactions.
"""
import contextlib
import hashlib
import importlib.util
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location("cache_guard", Path(__file__).resolve().parents[1] / "aether_recovery.py")
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


class RealAptCache(unittest.TestCase):
    def test_six_local_upgrades_and_downgrades_keep_no_download_and_canonical_paths(self):
        if not Path("/usr/bin/apt-get").is_file() or not shutil.which("dpkg-deb"):
            self.fail("The offline acquisition regression requires real apt-get and dpkg-deb")
        with tempfile.TemporaryDirectory(prefix="aether-apt-cache-test-") as temporary, contextlib.ExitStack() as stack:
            root = Path(temporary)
            record = {"schema_version": 1, "id": "ota-20261215T120000Z-12345678", "state": "installing", "attempts": 0,
                      "from_version": "1.0.0~rc3", "to_version": "1.0.0~rc4", "before": [], "after": [],
                      "desktop_recovery_sha256": "0" * 64}
            for group, version in (("before", record["from_version"]), ("after", record["to_version"])):
                for name in guard.COMPONENTS:
                    arch = "amd64" if name == "aether-control" else "all"
                    package = root / "build" / group / name
                    (package / "DEBIAN").mkdir(parents=True)
                    dependencies = f"Depends: aether-runtime (= {version})\n" if name != "aether-runtime" else ""
                    (package / "DEBIAN/control").write_text(f"Package: {name}\nVersion: {version}\nArchitecture: {arch}\n{dependencies}Maintainer: QA <qa@localhost>\nDescription: disposable offline APT fixture\n")
                    relative = f"{record['id']}/{group}/{name}.deb"
                    archive = root / relative
                    archive.parent.mkdir(parents=True, exist_ok=True)
                    subprocess.run(["dpkg-deb", "--build", "--root-owner-group", str(package), str(archive)], check=True, capture_output=True)
                    data = archive.read_bytes()
                    record[group].append({"name": name, "version": version, "architecture": arch, "file": relative,
                                          "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            apt = root / "isolated-apt"
            for directory in ("etc/parts", "etc/sources", "etc/preferences.d", "state/lists/partial", "cache/archives/partial", "log"):
                (apt / directory).mkdir(parents=True)
            (apt / "etc/sources.list").write_text("")
            config = apt / "apt.conf"
            config.write_text(
                f'Dir::Etc "{apt}/etc";\nDir::Etc::parts "{apt}/etc/parts";\nDir::Etc::main "-";\n'
                f'Dir::Etc::sourcelist "{apt}/etc/sources.list";\nDir::Etc::sourceparts "{apt}/etc/sources";\n'
                f'Dir::State "{apt}/state";\nDir::State::status "{apt}/state/status";\n'
                f'Dir::Cache "{apt}/cache";\nDir::Log "{apt}/log";\nAPT::Architecture "amd64";\n'
                f'APT::Sandbox::User "{pwd.getpwuid(os.getuid()).pw_name}";\nDebug::NoLocking "true";\n'
                'Debug::pkgDPkgPM "true";\nDir::Bin::dpkg "/usr/bin/true";\n')
            environment = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "APT_CONFIG": str(config)}

            def installed(group):
                text = ""
                for item in record[group]:
                    dependency = f"Depends: aether-runtime (= {item['version']})\n" if item["name"] != "aether-runtime" else ""
                    text += (f"Package: {item['name']}\nStatus: install ok installed\nPriority: optional\nSection: misc\n"
                             f"Architecture: {item['architecture']}\nVersion: {item['version']}\n{dependency}Description: fixture\n\n")
                (apt / "state/status").write_text(text)
                return text

            before_status = installed("before")
            arguments = ["/usr/bin/apt-get", "--assume-yes", "--no-download", "--no-remove", "--no-install-recommends", "install",
                         *map(str, (root / item["file"] for item in record["after"]))]
            broken = subprocess.run(arguments, capture_output=True, text=True, env=environment, timeout=30)
            self.assertEqual(broken.returncode, 100, broken.stdout + broken.stderr)
            self.assertIn("Pathname to install is not absolute", broken.stderr)
            # Only filesystem ownership guards are adapted for unprivileged
            # fixture files; archive hashes/identities and real APT are unchanged.
            stack.enter_context(mock.patch.object(guard, "ROOT", root))
            stack.enter_context(mock.patch.object(guard, "checked_directory", side_effect=lambda path, create=False:
                                path.mkdir(parents=True, exist_ok=True) if create else None))
            stack.enter_context(mock.patch.object(guard, "read_safe", side_effect=lambda path, limit: path.read_bytes()))
            stack.enter_context(mock.patch.object(guard, "validate_apt_cache_directory"))
            old, cache_options = guard.prepare_apt_cache(record, "before")
            new, _ = guard.prepare_apt_cache(record, "after")
            fixed = subprocess.run(arguments[:1] + cache_options + arguments[1:], capture_output=True, text=True, env=environment, timeout=30)
            self.assertEqual(fixed.returncode, 0, fixed.stdout + fixed.stderr)
            cache = root / record["id"] / "apt-cache"
            for item in record["after"]:
                self.assertIn(str(cache / guard.canonical_archive_name(item)), fixed.stderr)
                self.assertEqual((root / item["file"]).stat().st_nlink, 1)
            self.assertEqual((apt / "state/status").read_text(), before_status)
            after_status = installed("after")
            reverse = subprocess.run(["/usr/bin/apt-get", *cache_options, "--assume-yes", "--no-download", "--no-remove",
                                      "--allow-downgrades", "--reinstall", "install", *map(str, old)],
                                     capture_output=True, text=True, env=environment, timeout=30)
            self.assertEqual(reverse.returncode, 0, reverse.stdout + reverse.stderr)
            for item in record["before"]:
                self.assertIn(str(cache / guard.canonical_archive_name(item)), reverse.stderr)
            self.assertEqual((apt / "state/status").read_text(), after_status)
            target = cache / guard.canonical_archive_name(record["before"][0])
            target.write_bytes(target.read_bytes() + b"tampered")
            with self.assertRaisesRegex(guard.RecoveryError, "signed checksum"):
                guard.prepare_apt_cache(record, "before")


if __name__ == "__main__":
    unittest.main()
