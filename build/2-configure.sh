#!/bin/bash
# Étape 2 : fichiers CyberOS + configuration (relançable)
set -euo pipefail
cd "$(dirname "$0")/../work"; . ../build/mount.sh; M=/mnt/cy
mountpoint -q $M || { mount -o "loop,offset=$(off cyberos.img 1)" cyberos.img $M; mount --bind boot $M/boot/firmware; for d in proc sys dev dev/pts; do mount --bind /$d $M/$d; done; }
[ -e /proc/sys/fs/binfmt_misc/qemu-aarch64 ] || cat /usr/lib/binfmt.d/qemu-aarch64.conf > /proc/sys/fs/binfmt_misc/register
rm -rf $M/usr/lib/cyberos $M/usr/share/cyberos
rsync -rlpt --chown=root:root --exclude=__pycache__ --exclude=factory-hash ../rootfs/ $M/
mkdir -p $M/tmp/build; cp ../build/configure.sh $M/tmp/build/
cp -r $M/etc/skel/. $M/home/cyber/ 2>/dev/null || true
cp ../build/slim.sh $M/tmp/build/; chroot $M bash /tmp/build/slim.sh
chroot $M bash /tmp/build/configure.sh
# --- démarrage : silencieux, écran 10" détecté tout seul, console tournée comme le bureau
C=$M/boot/firmware/cmdline.txt; R=$(grep -o 'root=[^ ]*' $C)
echo "console=serial0,115200 console=tty1 $R rootfstype=ext4 fsck.repair=yes rootwait resize quiet loglevel=3 logo.nologo vt.global_cursor_default=0 fbcon=rotate:1 cfg80211.ieee80211_regdom=FR" > $C
F=$M/boot/firmware/config.txt
grep -q CyberOS $F || cat >> $F <<'T'

# --- CyberOS ---
# Le Touch Display 2 officiel (5, 7 ou 10 pouces) est détecté tout seul.
# Si le 10 pouces reste noir : enlève le # d'UNE des deux lignes, selon le connecteur utilisé.
#dtoverlay=vc4-kms-dsi-ili79600-10-1inch
#dtoverlay=vc4-kms-dsi-ili79600-10-1inch,dsi0
disable_splash=1
T
rm -f $M/boot/firmware/{user-data,meta-data,network-config}
echo "CyberOS $(cat ../rootfs/usr/share/cyberos/version), basé sur $(head -1 $M/etc/rpi-issue)" > $M/boot/firmware/issue.txt
# --- allègement : démarrage des Pi 4 et avant (inutile au Pi 5), doubles du noyau (recréés au 1er démarrage)
rm -f $M/boot/firmware/{start,fixup}*.{elf,dat}
cmp -s $M/boot/vmlinuz-*-rpi-2712 $M/boot/firmware/kernel_2712.img && rm -f $M/boot/vmlinuz-*-rpi-2712
cmp -s $M/boot/initrd.img-*-rpi-2712 $M/boot/firmware/initramfs_2712 && rm -f $M/boot/initrd.img-*-rpi-2712
true
