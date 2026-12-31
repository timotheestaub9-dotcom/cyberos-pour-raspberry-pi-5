#!/bin/bash
# Ajoute à work/cyberos.img les paquets de packages.txt qui manquent (sans refaire l'étape 1)
set -euo pipefail
cd "$(dirname "$0")/../work"; . ../build/mount.sh; M=/mnt/cy
mountpoint -q $M || { mount -o "loop,offset=$(off cyberos.img 1)" cyberos.img $M; mount --bind boot $M/boot/firmware; for d in proc sys dev dev/pts; do mount --bind /$d $M/$d; done; }
[ -e /proc/sys/fs/binfmt_misc/qemu-aarch64 ] || cat /usr/lib/binfmt.d/qemu-aarch64.conf > /proc/sys/fs/binfmt_misc/register
mkdir -p $M/tmp/build; cp ../build/packages.txt $M/tmp/build/; cp /root/.ccr/ca-bundle.crt $M/tmp/build/ca.crt
cat /etc/resolv.conf > $M/etc/resolv.conf
printf 'Acquire::https::CaInfo "/tmp/build/ca.crt";\nAcquire::http::Proxy "%s";\nAcquire::https::Proxy "%s";\n' "${HTTPS_PROXY:-}" "${HTTPS_PROXY:-}" > $M/etc/apt/apt.conf.d/99build
chroot $M bash -c 'export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8; printf "#!/bin/sh\nexit 101\n" > /usr/sbin/policy-rc.d; chmod +x /usr/sbin/policy-rc.d
apt-get update -q && apt-get install -y -q --no-install-recommends --no-upgrade $(grep -v "^#" /tmp/build/packages.txt); r=$?; apt-get clean; rm -f /usr/sbin/policy-rc.d; exit $r'
