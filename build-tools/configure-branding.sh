#!/usr/bin/env bash
# Run inside an Aether image with /aether-source mounted.
set -Eeuo pipefail
[[ -f /aether-source/VERSION && -f /etc/debian_version ]] || exit 1
version=$(cat /aether-source/VERSION)
install -d /usr/share/aether /etc/live/config.conf.d /etc/sddm.conf.d \
  /etc/systemd/journald.conf.d /etc/NetworkManager/conf.d

# Keep the underlying Debian package metadata available and preserve branding
# when base-files is upgraded by apt.
if ! dpkg-divert --list /usr/lib/os-release | grep -q aether; then
  if ! dpkg-divert --list /usr/lib/os-release | grep -q .; then
    cp -a /usr/lib/os-release /usr/lib/os-release.debian
    dpkg-divert --local --no-rename --divert /usr/lib/os-release.debian --add /usr/lib/os-release
  fi
fi
cat > /usr/lib/os-release <<EOF
PRETTY_NAME="Aether OS $version (Debian 13)"
NAME="Aether OS"
VERSION_ID="$version"
VERSION="$version"
VERSION_CODENAME=trixie
ID=aether
ID_LIKE=debian
DEBIAN_CODENAME=trixie
LOGO=aether
HOME_URL="https://www.debian.org/"
SUPPORT_URL="https://www.debian.org/support"
BUG_REPORT_URL="https://www.debian.org/Bugs/"
EOF
ln -sfn ../usr/lib/os-release /etc/os-release
printf 'Aether OS %s — based on Debian 13\\n\\l\n' "$version" >/etc/issue
printf '%s\n' aether >/etc/hostname
cat > /etc/hosts <<'EOF'
127.0.0.1 localhost
127.0.1.1 aether
::1 localhost ip6-localhost ip6-loopback
EOF
cat >/etc/default/locale <<'EOF'
LANG=it_IT.UTF-8
EOF
printf 'en_US.UTF-8 UTF-8\nit_IT.UTF-8 UTF-8\n' >/etc/locale.gen
locale-gen
ln -sfn /usr/share/zoneinfo/Europe/Rome /etc/localtime
printf 'Europe/Rome\n' >/etc/timezone
cat >/etc/default/keyboard <<'EOF'
XKBMODEL="pc105"
XKBLAYOUT="it"
XKBVARIANT=""
XKBOPTIONS=""
BACKSPACE="guess"
EOF
cat >/etc/live/config.conf.d/10-aether.conf <<'EOF'
LIVE_HOSTNAME="aether"
LIVE_USERNAME="aether"
LIVE_USER_FULLNAME="Aether Live"
LIVE_LOCALES="it_IT.UTF-8"
LIVE_KEYBOARD_LAYOUTS="it"
LIVE_TIMEZONE="Europe/Rome"
EOF
cat >/etc/sddm.conf.d/10-aether.conf <<'EOF'
[Theme]
Current=aether
CursorTheme=breeze_cursors
[General]
Numlock=none
[Autologin]
Session=plasma.desktop
Relogin=false
EOF
cat >/etc/NetworkManager/conf.d/10-aether.conf <<'EOF'
[main]
plugins=keyfile
[connection]
wifi.powersave=1
EOF
# Wi-Fi power saving is controlled by TLP; NetworkManager must not overwrite it.
cat >/etc/systemd/journald.conf.d/10-aether.conf <<'EOF'
[Journal]
SystemMaxUse=128M
RuntimeMaxUse=32M
Compress=yes
EOF
cat >/etc/apt/sources.list <<'EOF'
deb https://deb.debian.org/debian trixie main contrib non-free non-free-firmware
deb https://deb.debian.org/debian trixie-updates main contrib non-free non-free-firmware
deb https://deb.debian.org/debian-security trixie-security main contrib non-free non-free-firmware
EOF
cat >/etc/apt/apt.conf.d/10aether <<'EOF'
APT::Install-Recommends "false";
APT::Get::AllowUnauthenticated "false";
Acquire::AllowInsecureRepositories "false";
EOF
systemctl enable sddm NetworkManager bluetooth systemd-timesyncd
systemctl set-default graphical.target
# Snapshots, indexing and telemetry must not start periodic work by default.
systemctl disable snapper-timeline.timer snapper-cleanup.timer 2>/dev/null || true
systemctl disable smartmontools.service smartd.service nvmf-autoconnect.service nvmefc-boot-connections.service 2>/dev/null || true
if [[ -f /usr/share/plymouth/themes/aether/aether.plymouth ]]; then
  plymouth-set-default-theme aether
fi
install -Dm755 /aether-source/build-tools/live-smoke.py /usr/libexec/aether/live-smoke
install -Dm755 /aether-source/build-tools/0990-aether-session /usr/lib/live/config/0990-aether-session
install -Dm644 /aether-source/build-tools/aether-live-smoke.service /usr/lib/systemd/system/aether-live-smoke.service
systemctl enable aether-live-smoke.service
install -Dm644 /aether-source/docs/QUICKSTART.it.md /usr/share/doc/aether-os/QUICKSTART.it.md
printf '%s\n' "$version" >/usr/share/aether/version

