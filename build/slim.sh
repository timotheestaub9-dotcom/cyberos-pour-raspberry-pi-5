#!/bin/bash
# Étape 2b, DANS l'image : retire ce qui ne sert pas à un Pi 5 (tout se réinstalle avec apt)
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 PATH=/usr/sbin:/usr/bin:/sbin:/bin
cat > /etc/dpkg/dpkg.cfg.d/cyberos-leger <<'T'
path-exclude=/usr/share/doc/*
path-include=/usr/share/doc/*/copyright
path-exclude=/usr/share/info/*
path-exclude=/usr/share/man/*
path-include=/usr/share/man/man[1-9]*/*
path-include=/usr/share/man/fr/*
path-exclude=/usr/share/locale/*
path-include=/usr/share/locale/fr/*
path-include=/usr/share/locale/en*/*
path-include=/usr/share/locale/de/*
path-include=/usr/share/locale/it/*
path-include=/usr/share/locale/locale.alias
path-exclude=/usr/lib/chromium/libVkLayer_khronos_validation.so
path-exclude=/usr/lib/chromium/locales/*
path-include=/usr/lib/chromium/locales/fr*
path-include=/usr/lib/chromium/locales/en*
path-include=/usr/lib/chromium/locales/de*
path-include=/usr/lib/chromium/locales/it*
T
apt-get purge -y -q build-essential gdb manpages-dev pkg-config mkvtoolnix rpicam-apps-lite rpi-connect-lite rpi-update sq strace \
  firmware-atheros firmware-mediatek firmware-libertas \
  gcc gcc-14 cpp cpp-14 dpkg-dev libc6-dev linux-libc-dev libcrypt-dev 2>&1 | grep -vE '^(Removing|Purging)' || true
apt-get autoremove -y -q --purge >/dev/null
find /usr/share/doc -mindepth 1 -type f ! -name copyright -delete; find /usr/share/doc -mindepth 1 -type l -delete; find /usr/share/doc -mindepth 1 -type d -empty -delete
rm -rf /usr/share/info/*
find /usr/share/man -mindepth 1 -maxdepth 1 -type d ! -name 'man[1-9]*' ! -name fr -exec rm -rf {} +
find /usr/share/locale -mindepth 1 -maxdepth 1 -type d ! -name fr ! -name 'en*' ! -name de ! -name it -exec rm -rf {} +
find /usr/lib/chromium/locales -type f ! -name 'fr*' ! -name 'en*' ! -name 'de*' ! -name 'it*' -delete
b=/usr/lib/firmware/raspberrypi; rm -rf $b/bootloader-2711/{latest,default,stable,beta}/* 2>/dev/null || true
for d in "$b"/bootloader-2712/*/; do [ -L "${d%/}" ] || find "$d" -maxdepth 1 -name 'pieeprom-*.bin' | sort | head -n -1 | xargs -r rm -f; done
rm -f /usr/lib/chromium/libVkLayer_khronos_validation.so   # outil de développeur
apt-get clean; apt-get check -q
