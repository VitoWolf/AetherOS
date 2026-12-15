#!/bin/sh
# Install into an already populated Debian root tree, never onto the build host.
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
system_source=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
system_target=${1:?Usage: install-system.sh ABSOLUTE_ROOTFS}
case "$system_target" in
  /) echo 'Refusing to install into the build host root.' >&2; exit 2 ;;
  /*) ;;
  *) echo 'An absolute image root path is required.' >&2; exit 2 ;;
esac
[ -d "$system_target" ] || { echo 'Image root directory does not exist.' >&2; exit 2; }
system_target=$(CDPATH= cd -- "$system_target" && pwd -P)
[ "$system_target" != / ] || { echo 'Refusing to install into the build host root.' >&2; exit 2; }
[ -d "$system_target/etc" ] || { echo 'The Debian image root is not populated.' >&2; exit 2; }
install -Dm755 "$system_source/aether_power.py" "$system_target/usr/bin/aether-power"
install -Dm755 "$system_source/aether_system.py" "$system_target/usr/bin/aether-system"
for system_module in aether_automation.py aether_recovery.py; do
  install -Dm644 "$system_source/$system_module" "$system_target/usr/lib/aether-system/$system_module"
done
for system_unit in aether-auto-update.service aether-auto-update.timer; do
  install -Dm644 "$system_source/config/$system_unit" "$system_target/usr/lib/systemd/system/$system_unit"
done
# Conffile survives a downgrade. The root-owned recovery runner is persisted
# separately before a transaction, never shipped as mutable package state.
install -Dm644 "$system_source/config/aether-update-recover.service" "$system_target/etc/systemd/system/aether-update-recover.service"
install -Dm644 "$system_source/config/aether-recovery-session.desktop" "$system_target/etc/xdg/autostart/aether-recovery-session.desktop"
install -Dm644 "$system_source/config/80-aether-recovery.rules" "$system_target/etc/udev/rules.d/80-aether-recovery.rules"
# No timer enablement here: automatic updates require the user's explicit opt-in.
install -Dm755 "$system_source/aether_diagnostics.py" "$system_target/usr/bin/aether-diagnostics"
install -Dm755 "$system_source/aether_assistant.py" "$system_target/usr/bin/aether-assistant"
install -Dm644 "$system_source/../docs/ASSISTANT.it.md" "$system_target/usr/share/doc/aether-system/ASSISTANT.it.md"
install -Dm644 "$system_source/../docs/AURORA-STATUS.it.md" "$system_target/usr/share/doc/aether-system/AURORA-STATUS.it.md"
install -Dm644 "$system_source/config/aether-power.service" "$system_target/usr/lib/systemd/system/aether-power.service"
install -Dm644 "$system_source/config/10-aether-ddc.conf" "$system_target/usr/lib/systemd/user/plasma-powerdevil.service.d/10-aether-ddc.conf"
for system_policy in org.aetheros.power.policy org.aetheros.system.policy; do
  install -Dm644 "$system_source/config/$system_policy" "$system_target/usr/share/polkit-1/actions/$system_policy"
done
install -Dm644 "$system_source/config/60-aether-logind.conf" "$system_target/etc/systemd/logind.conf.d/60-aether.conf"
install -Dm644 "$system_source/config/20aether-energy" "$system_target/etc/apt/apt.conf.d/20aether-energy"
for system_maintenance in apt-daily.service apt-daily-upgrade.service plocate-updatedb.service fstrim.service; do
  install -Dm644 "$system_source/config/10-aether-ac-only.conf" "$system_target/etc/systemd/system/$system_maintenance.d/10-aether-ac-only.conf"
done
install -d -m755 "$system_target/etc/tlp.d" "$system_target/var/lib/aether-power" "$system_target/var/lib/aether-system"
install -d -m755 "$system_target/etc/systemd/system/multi-user.target.wants"
ln -sfn /usr/lib/systemd/system/aether-power.service "$system_target/etc/systemd/system/multi-user.target.wants/aether-power.service"
if [ -f "$system_target/usr/lib/systemd/system/tlp.service" ]; then
  ln -sfn /usr/lib/systemd/system/tlp.service "$system_target/etc/systemd/system/multi-user.target.wants/tlp.service"
elif [ -f "$system_target/lib/systemd/system/tlp.service" ]; then
  ln -sfn /lib/systemd/system/tlp.service "$system_target/etc/systemd/system/multi-user.target.wants/tlp.service"
fi
# One owner of CPU/EPP/platform policies. KDE PowerDevil still owns brightness/lid UI.
ln -sfn /dev/null "$system_target/etc/systemd/system/power-profiles-daemon.service"
if [ -L "$system_target/var/lib/aether-power/profile" ]; then
  echo 'Refusing a symbolic link for the saved energy profile.' >&2
  exit 2
fi
if [ ! -e "$system_target/var/lib/aether-power/profile" ]; then
  printf '%s\n' efficiency > "$system_target/var/lib/aether-power/profile"
  chmod 0644 "$system_target/var/lib/aether-power/profile"
fi
for system_document in README.md API.md RECOVERY.md AUTOMATION.it.md; do
  if [ -f "$system_source/$system_document" ]; then
    install -Dm644 "$system_source/$system_document" "$system_target/usr/share/doc/aether-os/power/$system_document"
  fi
done
install -Dm644 "$system_source/RECOVERY.md" "$system_target/usr/share/doc/aether-system/RECOVERY.md"
echo 'Aether Power and maintenance utilities installed.'
