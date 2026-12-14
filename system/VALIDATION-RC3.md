# Aether RC3 maintenance and energy validation

Validated on 2026-12-14 against the shared `development/rc3-premium` working tree.
Component version: `1.0.0-rc.3`; Debian package version: `1.0.0~rc3`.

## Executed checks

| Check | Observed result |
| --- | --- |
| `python3 -m unittest discover -s system/tests` | **113 tests passed**, exit 0 |
| Python compilation of power, maintenance, diagnostics, both Debian maintainer scripts and local bundle installer | Passed |
| `git diff --check -- system updates/install-upgrade.py` | Passed |
| `/usr/bin/python3 -I system/aether_power.py status --json` | Exit 0, valid RC3 JSON, no stderr |
| `/usr/bin/python3 -I system/aether_system.py status --json` | Exit 0, valid RC3 JSON, no stderr |
| Read-only maintenance `history` and `preflight` CLI | Exit 0, valid JSON, no stderr |

The host was used for read-only telemetry, isolated filesystem fixtures, package
metadata inspection, and short-lived test processes. The tests did not upgrade
the host, reboot it, modify physical power policies, or install fixture packages.

## Failure paths covered

The suite includes the 53 previous checks and 60 RC3 checks. It exercises a real
child process writing APT-protocol events on a dedicated inherited descriptor;
ordinary package stdout cannot masquerade as progress. Nonzero child exits,
timeouts, malformed/nonfinite percentages, symlinked logs and bounded records
are checked. These are protocol and process-integration fixtures, not a claim
that the host ran a real package upgrade.

Maintenance tests cover nonblocking serialization, atomic transaction failure
and interruption records, retention limits, conservative restart scope, low
battery and unfinished dpkg configuration, exact installed-version verification,
snapshot failure before installation, manifest/path guards and retention after
failed deletion, cache accounting, and package-size metadata without inventing
network transfer figures. A real reboot marker overrides unknown requirements;
no verified Aether upgrade this boot yields `unknown` with `required:null`.

Energy tests cover existing battery/charge/RAPL calculations plus passive
temperature selection, missing or invalid readings, kernel pressure data,
reported battery cycles/thresholds, unavailable power-manager checks, one batched
service query, and CPU benchmark means weighted by measured intervals. Disk and
discrete-GPU temperature devices are excluded from sensor reads.

Profile migration fixtures execute the actual self-contained preinst/postinst
logic for all four profiles, including dpkg removal of the obsolete RC1 state
file, fresh defaults, reconfiguration, interrupted retries, symlinks, writable
state files and unsupported chrootless `DPKG_ROOT` invocations.

The installed-system VM exposed a maintainer-script invocation bug: dpkg calls
the installed script `aether-power.postinst`, rather than the temporary
`postinst` name. The corrected scripts recognize both exact dpkg forms. Added
regression tests use the actual invocation names without injecting the stage.
Release migration tests also verify removal of the exact RC1 `99mmdebstrap`
residue while retaining customized files, symlinks and unsafe writable files.
The installed-system upgrade is repeated from the restored pre-upgrade baseline;
its end-to-end results belong to the distribution validation report.

The local-bundle tests build **six real minimal Debian packages**, inspect their
metadata using `dpkg-deb`, verify hashes, reject changed/symlinked archives and
manifest traversal, and verify that root-staging copies remain independent of
later source changes. Real `dpkg --compare-versions` checks accept RC1/RC2 and
reject an RC4 downgrade. The RC1 status schema, snapshot-before-lock ordering,
minimal subprocess environment and post-install verification are exercised.
Fixture DEBs are never installed on the host.

## Deliberate practical limits

This report does not certify physical battery life, idle or workload watts,
thermal behavior, suspend/resume, Wi-Fi/Bluetooth, installer layouts or a
bootable snapshot restore. No zero-drain or universal performance improvement
is claimed. Logind inhibition, Btrfs creation/removal and Debian package upgrade
behavior still require the release's VM and physical-machine validation in
addition to these tests.

Snapshots cover the root Btrfs subvolume only; separate `/boot`, EFI and nested
subvolumes need their own recovery handling. Automatic boot rollback is not
implemented. Charge thresholds are read-only telemetry. No new persistent power
poller is introduced; TLP remains the kernel-policy owner.

The local installer preserves existing Aether repository/key configuration,
verifies all six installed versions and instructs the user to restart manually.
It does not fabricate an OTA transaction record for an upgrade started on RC1.
