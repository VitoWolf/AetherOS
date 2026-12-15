# Aether offline installer

Configuration targets Debian's Calamares **3.3.14-1**. It keeps the upstream
partition, mount, user, encryption, initramfs and bootloader modules. Aether adds
five small Python job modules for authenticated media validation and offline
package handling. The UI is branded with native widgets, a light stylesheet and
a static QML installation screen.

## RC5 account choice and Live discoverability

The visible launcher first presents two native Qt choices: a password with a
minimum of four characters, or explicit personal-PC access without a password.
The latter keeps autologin enabled, disables the Calamares password fields and
validates empty password/selected autologin before any partition operation.
The selected mode is root-owned; the privileged launcher accepts only the two
literal modes and holds a single-instance lock for the Calamares process.

Calamares 3.3.14 does **not** implement an empty-or-minimum-length rule, and it
ignores a `maxLength` of zero. RC5 does not depend on either unsupported behavior.
The password path uses `minLength: 4`, `maxLength: 128`, no `libpwquality` length
override. The passwordless path has no minimum, disabled fields, and a separate
pre-partition check for the empty obscured value (no decoding or logging).
Qt designable properties target the actual 3.3.14 widget object names.

After users and displaymanager jobs have completed, the passwordless profile
validates the new local administrator, configures exact UID/name PAM checks
for only `sddm` and `kde`, locks the ordinary password, and saves the personal
polkit opt-in. The shared PAM stack, SSH and sudo are unchanged. Aether Control's
`set-password` command can later set a 4–128 character password and remove those
two local exceptions. The complete contract is in `system/ACCESS.it.md`.
Debian 13 ships SDDM PAM in `/etc/pam.d`, but KDE's service is also supported
in `/usr/lib/pam.d`. The latter receives a local override, without modifying
the vendor file. An unchanged generated override is removed when a password
is set so future vendor PAM updates remain effective.

The `0990-aether-session` boot hook enables the ephemeral Live account without
a password to remember and adds an exact installer action for the active local
Live administrator. A user autostart resolves the localized XDG Desktop folder
and copies the executable **Installa Aether OS** shortcut there. It does not
launch Calamares automatically. These Live overlay changes are not extracted
by unpackfs into the installed target, and installer-only files are removed by
the cleanup job.

The new account tests include negative input, authentication scope, real Qt
widget properties, preserved ordinary installation behavior and untouched
remote/shared PAM files. `system/tests/test_access_rc5.py` executes the generated
polkit JavaScript and includes a real PAM test using a private temporary confdir;
the latter explicitly skips on kernels denying NETLINK_AUDIT, and must then be
run in the VM. No test modifies host users or global PAM/polkit files.

## Build integration

Run outside the chroot against the prepared image:

```sh
python3 build-tools/configure-installer.py /absolute/path/to/rootfs
python3 -m unittest discover -s build-tools/installer -p 'test_*.py' -v
```

The image needs Debian `calamares`, `calamares-settings-debian`, the normal
partition/filesystem tools, `grub-pc-bin`, `grub-efi-amd64-bin`, Debian's signed
EFI/GRUB packages, `cryptsetup`, `cryptsetup-initramfs`, `keyutils`,
`initramfs-tools`, `squashfs-tools`, `python3`, APT and its signature verifier.
`xhost` improves compatibility when launching the root installer via XWayland.

`make-media-repo.sh` supplies the exact-version bootloader packages under the
ISO's `pool/` and `dists/trixie/main/binary-amd64/`, signs its InRelease/Release,
and installs **only the public key** at
`/usr/share/keyrings/aether-media-keyring.gpg`. The signing private key must
remain in build scratch and must never be copied into an image or source bundle.

Required offline package names are `grub-pc`, `grub-efi-amd64`, `grub-common`,
`grub2-common`, `grub-pc-bin` and `grub-efi-amd64-bin`, plus any dependency not
already installed in the image. `grub-efi` may also be included. Preflight uses
the installed image's real dpkg status and APT dependency solver to check that
the chosen firmware's package is installable with this local repository.

The canonical launcher is `/usr/bin/aether-installer`; the Debian launcher name
is retained as a compatibility alias. The launcher checks for a Live session,
temporarily permits the local root GUI through XWayland if needed, obtains a
`systemd-inhibit` block for `idle:sleep:shutdown`, and invokes Polkit/Calamares
inside that block. The lock lasts until the installer exits. The existing
cleanup trap revokes the XWayland permission on both success and failure, and
the launcher's exit status remains that of the child. Failure to acquire the
lock prevents the installer from starting. No permanent sleep policy is changed.
It never starts installation at login or chooses a disk itself.

This wrapper addresses a concrete Live test: during filesystem copying,
`systemd-inhibit --list` had no installer sleep/shutdown block and PowerDevil's
session `ListInhibitions` was empty. In the exact upstream Calamares 3.3.14
source, `JobQueue::start()` uses `PowerManagementInterface`, whose request goes
to `org.freedesktop.PowerManagement.Inhibit` on the **session bus**. That bus is
not reliably available to the root process launched through `pkexec`; the
presence of separate login-manager code in Calamares does not protect this job
queue. Aether therefore holds the logind inhibitor outside `pkexec`, in the
Live user's launcher. PowerDevil 6.3 imports logind `sleep` and `idle` inhibitors
into its session policy. `IdleAction=ignore` in logind alone would not disable
PowerDevil's own idle suspension. A privileged explicit override remains
possible, and a lock cannot prevent power loss or a critical battery shutdown.

## Debian desktop-entry diversion

`calamares-settings-debian` hides the upstream launcher by diverting
`/usr/share/applications/calamares.desktop` to `calamares.desktop.orig`.
Its normal removal script restores that original. Aether leaves the diverted
path absent and uses its own `org.aetheros.Installer.desktop` entry. Creating a
second file at the diverted path would obstruct the package's removal during
installation; that conflict was observed in the real target APT purge.

For an image configured by the earlier builder, configuration removes only the
exact 67-byte Aether `Hidden=true` placeholder after verifying the unique dpkg
diversion record, its `calamares-settings-debian` owner, the expected `.orig`
destination and a regular original file. Foreign content, symbolic links,
missing evidence or an unexpected diversion cause an error before configuration
writes. The original file and diversion database remain unchanged so Debian's
maintainer script can perform its own restore. The same limited migration can
be run without applying any other configuration:

```sh
python3 build-tools/configure-installer.py /absolute/path/to/debian-root --remove-legacy-desktop-only
```

The target cleanup's package allowlist, APT simulation and unexpected-removal
guard are unchanged.

A **targeted real recovery test passed** on the disposable UEFI target created
from the earlier ISO with SHA-256
`599358c9ffebe05e45667b094950ce13a117fe67746c101bab646b8b2845a3e7`.
That installation originally failed at cleanup job **31/38**. After the guarded
removal of the exact legacy stub, the existing Live `remove_live_components`
helper was run again against the still-mounted target. Its actual APT purge,
including Debian's maintainer scripts, completed successfully. The subsequent
`dpkg --audit` returned **0 with empty stdout and stderr**. The observed runtime
markers were `AETHER_CLEANUP_RETRY_PASS`, `DPKG_AUDIT_EXIT 0`, and
`AETHER_CLEANUP_RETRY_END`.

This verifies the narrow cleanup recovery. It does **not** turn the failed
Calamares run into a successful complete installation: jobs after 31/38 had
been skipped. A separate fresh run from the corrected final ISO subsequently
passed complete installation and installed-disk boot, as recorded below.

## Language and location defaults

The Locale page starts at **Europe/Rome**, with no GeoIP lookup or Internet
requirement. Calamares 3.3.14 derives the default regional formats from the
timezone's country: Italy selects `it_IT` from the supported locales. The
Welcome page's language choice remains independent, and users can change the
location, language or regional formats in the normal UI. No unsupported
format-default key or forced `LC_ALL` is used. Changing the installer map does
not alter the running Live session's clock configuration.

## Job sequence and data handling

1. The user chooses language, keyboard, disk/partition plan and user account,
   sees Calamares's summary, and explicitly confirms installation.
2. Before any partition job, APT verifies the pinned offline-media signature
   and dependency closure in a temporary directory. This does not install
   anything or alter the running Live system's APT state.
3. Standard Calamares modules create/mount the user's chosen layout and extract
   the immutable SquashFS. The running Live user's overlay is not copied.
4. Aether binds the medium read-only into the target and uses an isolated
   source-list option for package operations. No online repository is consulted.
5. Bootloader package postinst scripts are preseeded not to guess a disk or
   change NVRAM. The upstream Calamares bootloader job installs to the selected
   target. After success, the choice is recorded for future GRUB upgrades.
6. Only a fixed Live-package list is purged, after simulating and checking the
   removal plan. There is no generic `autoremove`. The final initramfs is rebuilt
   after removing live-boot/live-config.
7. The private media mount is released, temporary APT data is removed, and
   official HTTPS Debian sources with Debian's archive keyring are written.
   No network update is attempted at this point. The user chooses when to reboot.

## Filesystems and recovery

The default is Btrfs with root `@`, home `@home`, cache `@cache` and logs `@log`.
The root snapshot feature therefore preserves system state without recursively
copying those separate subvolumes. ext4 is available as an alternative and its
snapshot limitation is shown by the power/system API. Small swap is the default;
no swap or a hibernation-sized swap partition can be selected. Selecting swap
does not certify resume reliability.

The password profile accepts 4–128 characters, with root login disabled and
automatic login initially unchecked. The explicit passwordless profile uses
the per-account local login and personal permissions described above. No
destructive partition choice is preselected and the final install confirmation
remains enabled. Legacy BIOS and x86-64 UEFI are
configured; 32-bit UEFI is explicitly unsupported by this image. Disk encryption
uses the upstream GRUB-compatible LUKS1 setting. Actual encrypted installs and
Secure Boot still require end-to-end testing on the target boot path.

Creating read-only Btrfs snapshots does not implement automatic bootable rollback.
See the system recovery guide for the distinction and the physical validation
still required before a Stable release.

## Validation

Guard tests exercise target-path checks, symlink escapes, signature requirements,
isolated APT options, preflight-before-partition ordering, unexpected-removal
rejection, firmware-specific packages, user-password defaults and module syntax.
Configuration tests also verify that the diverted desktop path stays absent,
that only the known legacy stub is migrated, and that foreign content or
unverifiable diversion state is preserved and rejected before writes.
The focused launcher regression executes the generated shell with harmless
command fixtures and checks exact inhibitor arguments, foreground child lifetime,
exit-status propagation, XWayland cleanup and refusal to start without a lock.
This fixture test does not claim that a real D-Bus inhibitor was acquired.
They do not substitute for installing in a disposable VM and booting the
resulting disk. A successful GUI launch alone is not an installation test.

### Final-ISO VM installation and installed-system gates

The final ISO with SHA-256
`7b31e200f346ab47f052d0354ac5e14c0539176bd6b07ae2b4478344c0311aa1`
completed a **fresh offline UEFI installation** in a disposable QEMU VM with
four virtual CPUs and 4096 MiB RAM. Its installed, unencrypted Btrfs system then
booted with **no ISO attached**. The root was the installed `/@` subvolume;
`dpkg --audit` returned zero with no output, the Live account was absent, and
the root password remained locked.

The installer had a real logind `block` inhibitor for `shutdown:sleep:idle`,
identified as `Aether Installer`, during this run. Four separate installed-system
gates completed with `PASS` and exit code zero:

| Gate | Actual observed postcondition |
| --- | --- |
| Services | Aether Power and TLP were already `active/exited`, with `Result=success` and `ExecMainStatus=0`; the test did not restart them. TLP was enabled and no competing power manager was active. |
| Snapshot | The public CLI created a new root snapshot and listed it. Btrfs independently returned `ro=true`; a write attempt failed with `EROFS`. The snapshot was retained. |
| Power profiles | Ultra and then Efficiency applied successfully. Backend responses, persistent/runtime profile files and the generated TLP configuration agreed; Efficiency remained selected. |
| Telemetry | The VM's sysfs exposed no battery or cpufreq policies. The API represented the missing battery data, CPU controls and instantaneous package watts as `null`, with power source `unknown`. |

The structured outcomes are in `validation.json`. These results apply to the
tested VM and installation path. They do not establish physical-PC compatibility,
battery endurance, idle watts, performance, encrypted installation, Secure Boot
or automatic snapshot rollback. Suspend/resume is a separate gate and is not
inferred from these four results.

Primary configuration references, exact upstream tag:

- [Calamares partition configuration](https://github.com/calamares/calamares/blob/v3.3.14/src/modules/partition/partition.conf)
- [Calamares mount/Btrfs configuration](https://github.com/calamares/calamares/blob/v3.3.14/src/modules/mount/mount.conf)
- [Calamares user/password configuration](https://github.com/calamares/calamares/blob/v3.3.14/src/modules/users/users.conf)
- [Calamares locale configuration](https://github.com/calamares/calamares/blob/v3.3.14/src/modules/locale/locale.conf)
- [Calamares language/location format selection](https://github.com/calamares/calamares/blob/v3.3.14/src/modules/locale/LocaleConfiguration.cpp)
- [Calamares initramfs configuration](https://github.com/calamares/calamares/blob/v3.3.14/src/modules/initramfs/initramfs.conf)
- [Calamares branding configuration](https://github.com/calamares/calamares/blob/v3.3.14/src/branding/default/branding.desc)
- [Calamares job-queue inhibition implementation](https://github.com/calamares/calamares/blob/v3.3.14/src/libcalamares/JobQueue.cpp)
- [Exact Debian upstream Calamares 3.3.14 source archive](https://deb.debian.org/debian/pool/main/c/calamares/calamares_3.3.14.orig.tar.gz)
- [systemd 257 inhibitor command and lifetime](https://www.freedesktop.org/software/systemd/man/257/systemd-inhibit.html)
- [PowerDevil 6.3.6 source archive, logind-to-session policy mapping](https://deb.debian.org/debian/pool/main/p/powerdevil/powerdevil_6.3.6.orig.tar.xz)

License for new Aether code: GPL-3.0-or-later. Existing Calamares and Debian
package code remains under its original licenses and attribution.
