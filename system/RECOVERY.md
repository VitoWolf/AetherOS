# Recovery scope for Aether OS 1.0.0-rc.1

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

## Snapshot contents

Snapshots are stored below `/.aether-snapshots/`. Their identifiers use
`aether-YYYYMMDDTHHMMSSZ-xxxxxxxx`. Manifests in `/var/lib/aether-system/`
record the source root subvolume, timestamp and read-only verification.

A root snapshot includes ordinary files in that root subvolume. It does not
include nested subvolumes such as a separate home subvolume, other mounted
filesystems, separate `/boot`, or the EFI System Partition. A snapshot on the
same disk does not protect against that disk failing.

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
