#!/bin/bash
# Exécuté DANS l'image (émulation arm64)
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 PATH=/usr/sbin:/usr/bin:/sbin:/bin
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d; chmod +x /usr/sbin/policy-rc.d
apt-get update -q
# Pi 5 uniquement : le noyau générique ne sert pas
apt-get purge -y -q 'linux-image-*-rpi-v8' linux-image-rpi-v8 'linux-headers-*' || true
# shellcheck disable=SC2046
apt-get install -y -q --no-install-recommends $(grep -v '^#' /tmp/build/packages.txt)
apt-get purge -y -q cloud-init rpi-cloud-init-mods userconf-pi || true
apt-get autoremove -y -q --purge; apt-get clean
