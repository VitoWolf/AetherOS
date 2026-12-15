# Recovery scope for Aether OS 1.0.0-rc.5

RC4 provides protected **Aether component package** updates and retains the
previous signed six-package set. It also creates read-only Btrfs root snapshots
when installed on Btrfs. These are separate recovery mechanisms.

| Mechanism | Scope | Behavior |
| --- | --- | --- |
| Protected Aether update | The six coordinated Aether packages | Verify old/new signed archives; restore previous packages after a failed or interrupted installation |
| User-requested Aether rollback | The latest retained protected transaction | Reinstall the exact previous package versions and preserve personal files |
| Btrfs snapshot | Files inside the root subvolume | Read-only checkpoint; manual restoration from Live media |
| Kernel, bootloader, firmware, partitions or complete root | Whole-system recovery | No automatic boot-menu/root rollback is claimed |

The package operation is **compensating recovery**, not an atomic two-slot
filesystem update. It needs a bootable system, a usable package database and
the retained verified archives. It never restores `/home` from a snapshot.

## Protected package recovery

`pkexec /usr/bin/aether-system upgrade-aether` checks the enrolled HTTPS Aether
repository. It verifies the pinned signing fingerprint with gpgv, the signed
index hash and validity period, and each old/new archive's SHA256, size, name,
architecture and exact coordinated dependency version. All six currently
installed versions must still be present in the signed repository.

APT's simulation must change only the six Aether packages. New external
dependencies, removals, mixed component versions, unsafe recovery configuration
or missing previous packages block this protected path. Use the explicit
system-update workflow to resolve Debian dependencies first, then retry.

Before changing packages the updater saves a root-owned receipt and all twelve
archives in `/var/lib/aether-system/recovery`, together with a self-contained
recovery guard. The guard survives an older aether-power package being restored.
During installation the regular sleep/shutdown inhibitor is held. An installation
error triggers a verified, offline APT reinstall of the previous six archives.
The program then checks every resulting dpkg version/status and `dpkg --audit`.
The failed update and recovery outcome remain visible; an error is not relabeled
as a successful upgrade.

APT 3 requires canonical archive names in its cache when `--no-download` is
used. Each transaction therefore has a private `apt-cache` containing independent,
hash-verified copies of the retained originals. The twelve original archives are
limited to 768 MiB combined, and the twelve cache copies to another 768 MiB.
Preparation reserves both sets plus 2 GiB free space. Recovery can reconstruct
missing cache entries from the originals without a network connection.

An interrupted receipt is reconciled by `aether-update-recover.service` on the
next boot, before the display manager but after `multi-user.target`. This order
allows Debian maintainer scripts to restart Aether's power service. If all new
versions were fully installed before the receipt write was interrupted, they
are verified and retained. Otherwise the previous package set is restored.
Recovery waits for mains power; reconnecting AC requests the same fixed oneshot
through a udev event. There is no recovery polling daemon or automatic reboot.
An unsuccessful recovery stops for administrator review, with at most two
package-recovery attempts including an explicit retry. Automatic installation
is switched off after a restore so the rejected release is not immediately
installed again.

`pkexec /usr/bin/aether-system rollback-aether` restores the latest eligible
transaction after the user's confirmation. All hashes and dpkg identities are
rechecked. If another tool has changed an Aether component to an unrelated
version, the retained receipt cannot authorize a downgrade.

The retained desktop helper runs as the signed-in user after a successful
rollback. For RC4 to RC3 it converts only RC4's Aether Launchpad panel widgets
to the RC3 launcher and preserves dock pins/favorites. Exact Aether-generated
greeter and console-banner settings are reconciled; custom administrator
settings remain unchanged. Log out and back in to load the restored desktop.

The initial upgrade from an existing RC3 client does not retroactively receive
these protections: the mechanism becomes available once RC4 is installed.
Qualification can exercise RC3 to RC4 with the new helper in a disposable VM;
this is distinct from the original RC3 updater's behavior.

Only the current and preceding protected package cache directories are retained.
Partially downloaded new caches are removed on failure; no user directory is
part of this cleanup. `clean-cache` still applies only to APT's ordinary cache.
Unexpected files or unsafe ownership in a transaction directory stop automatic
pruning and leave that directory intact for inspection.

## First use the least disruptive recovery path

If the desktop fails after a kernel update, first try the previous installed
kernel in the bootloader's advanced options. Keep a working Live USB available.
If the machine cannot boot, start the Live session and mount its data read-only
to copy important files before changing the installation.

If a package upgrade was interrupted, examine APT's output and the maintenance
log. `dpkg --audit` can identify unfinished package configuration. Do not start
multiple package managers in parallel. Finishing the interrupted package
operation is often sufficient; choosing to replace the root filesystem is a
separate recovery action.

RC4 records its maintenance outcomes in `/var/lib/aether-system/history.json`.
Read `aether-system history --json` for the latest operation, phase, timestamps,
package count and error. `aether-system preflight --json` performs a read-only
package audit. A `failed`, `interrupted` or unfinished `running` record is not a
completed update. The next locked maintenance operation marks an abandoned
running record interrupted; a power loss can therefore leave a running record
visible until another operation starts. Full APT output is in the administrator
log `/var/log/aether/maintenance.log`.

Updating files and loading them into the running session are separate events.
RC4 reports application, session and reboot recommendations. It does not reboot
automatically. `/run/reboot-required` is positive evidence when present; its
absence alone does not certify that the running kernel and services are current.

## Snapshot contents

Snapshots are stored below `/.aether-snapshots/`. Their identifiers use
`aether-YYYYMMDDTHHMMSSZ-xxxxxxxx`. Manifests in `/var/lib/aether-system/`
record the source root subvolume, timestamp and read-only verification.

A root snapshot includes ordinary files in that root subvolume. It does not
include nested subvolumes such as a separate home subvolume, other mounted
filesystems, separate `/boot`, or the EFI System Partition. A snapshot on the
same disk does not protect against that disk failing.

`aether-system recovery-plan SNAPSHOT_ID --json` validates the matching Aether
manifest and returns the manual recovery scope without modifying the machine.
The installed guide is `/usr/share/doc/aether-system/RECOVERY.md`.

To reclaim space from an unwanted Aether snapshot, select it in Recovery and
confirm removal, or run `pkexec /usr/bin/aether-system remove-snapshot SNAPSHOT_ID`.
The helper accepts only exact Aether IDs below `/.aether-snapshots`, rejects
symlinks, requires a matching ownership manifest and verifies the actual Btrfs
read-only property. It never accepts an arbitrary filesystem path. A failed
Btrfs deletion retains its manifest; block reclamation after success can be
asynchronous. There is no automatic snapshot pruning in this release.

`pkexec /usr/bin/aether-system clean-cache` clears downloaded APT archives and
reports measured cache bytes removed. It does not uninstall software, run an
automatic package autoremove or delete personal files.

## Manual restoration from Live media

Restoration requires inspecting the actual partition and subvolume layout.
The tool intentionally does not generate a universal destructive command:
an ext4 installation, an encrypted Btrfs installation, a flat Btrfs root, and
an `@`-subvolume root require different steps.

For an experienced administrator, the recovery sequence is:

1. Identify the correct system filesystem, unlock encryption if present and
   mount the Btrfs top level from Live media. Verify filesystem identity and the
   snapshot's manifest. Do not choose a device merely because its name resembles
   the original installation's name.
2. Verify that the selected snapshot exists, is read-only and contains the
   expected `/etc`, `/usr` and `/var` data. Check whether `/home`, `/boot` and EFI
   were separate. Preserve those separately where required.
3. Create a **new writable subvolume** from the snapshot. Keep the current root
   intact as a recovery fallback. Do not overwrite or delete the current root
   while the installed system is running.
4. Update the restored installation's mount configuration and bootloader root
   subvolume selection to agree. If `/boot` is separate, install a kernel and
   regenerate an initramfs that matches the restored `/lib/modules`; a file
   snapshot alone does not repair that mismatch.
5. Rebuild the boot configuration from the restored installation, with the
   actual EFI/boot mounts present. Verify entries and then boot the restored
   root. Keep the original root and Live USB until login, storage, networking
   and suspend have been checked.

An automated version of this flow must be tested against the image's real
installer layouts, boot modes and encryption options before it can become a
product rollback feature. No successful restore is asserted by unit tests or
by creating a snapshot alone.
