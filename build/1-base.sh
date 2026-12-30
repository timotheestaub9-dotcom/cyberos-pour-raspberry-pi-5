#!/bin/bash
# Étape 1 : image officielle -> work/cyberos.img agrandie, paquets installés
set -euo pipefail
cd "$(dirname "$0")/../work"; . ../build/mount.sh; M=/mnt/cy
[ -e /proc/sys/fs/binfmt_misc/qemu-aarch64 ] || cat /usr/lib/binfmt.d/qemu-aarch64.conf > /proc/sys/fs/binfmt_misc/register
cp --sparse=always base.img cyberos.img; truncate -s 6G cyberos.img
echo ', +' | sfdisk -q -N 2 cyberos.img
L=$(losetup -f --show -o "$(off cyberos.img 1)" cyberos.img); e2fsck -fp "$L" || true; resize2fs "$L"; losetup -d "$L"
mkdir -p $M; mount -o "loop,offset=$(off cyberos.img 1)" cyberos.img $M
rm -rf boot; mkdir boot; dd if=base.img of=boot.fat bs=512 skip=16384 count=1048576 status=none; mcopy -s -n -i boot.fat ::/ boot/
mount --bind boot $M/boot/firmware
for d in proc sys dev dev/pts; do mount --bind /$d $M/$d; done
mkdir -p $M/tmp/build; cp ../build/{packages.txt,chroot.sh} $M/tmp/build/
rm -f $M/etc/resolv.conf; cp /etc/resolv.conf $M/etc/resolv.conf
cp /root/.ccr/ca-bundle.crt $M/tmp/build/ca.crt
mkdir -p $M/etc/apt/apt.conf.d; printf 'Acquire::https::CaInfo "/tmp/build/ca.crt";\nAcquire::http::Proxy "%s";\nAcquire::https::Proxy "%s";\n' "${HTTPS_PROXY:-}" "${HTTPS_PROXY:-}" > $M/etc/apt/apt.conf.d/99build
sed -i 's|http://|https://|' $M/etc/apt/sources.list.d/*.sources
chroot $M bash /tmp/build/chroot.sh
