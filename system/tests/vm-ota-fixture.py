#!/usr/bin/python3 -I
"""Exercise the real protected updater only inside a disposable QEMU/KVM VM.

This TEST HARNESS changes installed Aether packages. It is not part of any DEB.
Only HTTPS transport is replaced by local signed repository files. Actual gpgv,
index/archive validation, apt/dpkg, receipts and recovery run without mocks.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import urlsplit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-disposable-vm", required=True, choices=["AETHER-VM-ONLY"])
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--public-key", required=True, type=Path)
    parser.add_argument("--fingerprint", required=True)
    parser.add_argument("--operation", choices=("prepare", "upgrade", "fault-after-unpack", "interrupt-after-unpack", "rollback", "reconcile", "status"), default="upgrade")
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error("This disposable-VM test requires root")
    detected = subprocess.run(["/usr/bin/systemd-detect-virt"], capture_output=True, text=True, check=False)
    if detected.stdout.strip() not in ("qemu", "kvm"):
        parser.error("This destructive test is restricted to QEMU/KVM guests")
    marker = Path("/run/aether-qa-fixture")
    if not marker.is_file() or marker.is_symlink() or marker.read_text().strip() != "DISPOSABLE AETHER VM":
        parser.error("The independent /run/aether-qa-fixture marker is required")

    # Copy only trusted test source modules into root-owned VM-local files. A
    # read-only 9p share may report host UID1000 and correctly fail production
    # root-ownership guards; no ownership check is disabled in this harness.
    source = Path(__file__).resolve().parents[1]
    qa = Path("/var/lib/aether-qa-ota")
    qa.mkdir(mode=0o755, exist_ok=True)
    for name in ("aether_system.py", "aether_automation.py", "aether_recovery.py"):
        target = qa / name
        if target.is_symlink():
            parser.error("Unsafe VM fixture source destination")
        shutil.copyfile(source / name, target)
        target.chmod(0o644)
    spec = importlib.util.spec_from_file_location("aether_qa_system", qa / "aether_system.py")
    core = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = core
    spec.loader.exec_module(core)
    auto = core.automation_module()
    guard = auto.recovery

    trust = qa / "trust"
    trust.mkdir(mode=0o755, exist_ok=True)
    core.REMOTE_STATE = trust / "remote.json"
    core.REMOTE_SOURCE = trust / "aether.sources"
    core.REMOTE_KEY = trust / "release.gpg"
    base = "https://qa.invalid/AetherOS"
    guard.atomic_bytes(core.REMOTE_KEY, args.public_key.read_bytes())
    core.atomic_write(core.REMOTE_STATE, json.dumps({"url": base, "channel": "preview", "fingerprint": args.fingerprint.upper()}))
    core.atomic_write(core.REMOTE_SOURCE,
        f"Types: deb\nURIs: {base}\nSuites: preview\nComponents: main\nArchitectures: amd64\nSigned-By: {core.REMOTE_KEY}\n")
    repository = args.repository.resolve()

    def local_transport(url):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc != "qa.invalid" or not parsed.path.startswith("/AetherOS/"):
            raise RuntimeError("Unexpected fixture transport URL")
        relative = Path(parsed.path.removeprefix("/AetherOS/"))
        if relative.is_absolute() or ".." in relative.parts:
            raise RuntimeError("Unsafe fixture transport path")
        target = (repository / relative).resolve()
        if not target.is_relative_to(repository):
            raise RuntimeError("Fixture transport escaped its repository")
        return target.open("rb")

    auto.download_response = local_transport  # The only injected production seam.
    fault = args.operation in ("fault-after-unpack", "interrupt-after-unpack")
    if fault:
        original = core.apt_operation

        def inject_after_real_unpack(arguments, timeout=7200):
            if "install" not in arguments:
                return original(arguments, timeout)
            archives = [str(x) for x in arguments if str(x).endswith(".deb")]
            if len(archives) != 6:
                raise RuntimeError("Fault fixture expected the six exact component archives")
            subprocess.run(["/usr/bin/dpkg", "--unpack", *archives], check=True, env=core.SAFE_ENV)
            print("AETHER_QA_REAL_UNPACK_COMPLETE", flush=True)
            if args.operation == "interrupt-after-unpack":
                os._exit(77)  # Simulated loss of the updater process, no finally/recovery.
            raise core.SystemError("Injected QA failure after real dpkg unpack")

        core.apt_operation = inject_after_real_unpack
    try:
        if args.operation == "prepare":
            with core.maintenance_lock():
                index = auto.fetch_index(core)
                plan = auto.release_plan(core, index)
                record = auto.prepare(core, index, plan)
                outcome = {"ok": True, "plan": plan, "prepared": record["id"] if record else None}
        elif args.operation == "rollback":
            outcome = auto.rollback(core)
        elif args.operation == "reconcile":
            outcome = guard.boot_reconcile()
        elif args.operation == "status":
            outcome = auto.status(core)
        else:
            outcome = auto.upgrade(core)
        if fault:
            raise RuntimeError("The injected fault was not reached")
        print(json.dumps({"fixture_transport": "local signed repository", **outcome}, indent=2), flush=True)
    except core.SystemError as error:
        if not fault:
            raise
        record = guard.load()
        if not record or record["state"] != "restored" or not guard.matches(guard.component_state(), record["before"]):
            raise
        guard.verify_dpkg_clean()
        print(json.dumps({"ok": True, "expected_install_failure": str(error),
                          "automatic_recovery_verified": True, "recovery": auto.recovery_status()}, indent=2), flush=True)


if __name__ == "__main__":
    main()
