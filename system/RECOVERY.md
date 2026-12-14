# Recovery scope for Aether OS 1.0.0-rc.3

This build creates read-only Btrfs root snapshots when installed on Btrfs.
It does **not** provide a tested automatic boot-menu rollback, an immutable
two-slot updater, or a full backup of every partition. The control application
must not display those features as available.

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

RC3 records its maintenance outcomes in `/var/lib/aether-system/history.json`.
Read `aether-system history --json` for the latest operation, phase, timestamps,
package count and error. `aether-system preflight --json` performs a read-only
package audit. A `failed`, `interrupted` or unfinished `running` record is not a
completed update. The next locked maintenance operation marks an abandoned
running record interrupted; a power loss can therefore leave a running record
visible until another operation starts. Full APT output is in the administrator
log `/var/log/aether/maintenance.log`.

Updating files and loading them into the running session are separate events.
RC3 reports application, session and reboot recommendations. It does not reboot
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
