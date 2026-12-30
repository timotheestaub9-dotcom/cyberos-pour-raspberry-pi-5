#!/bin/bash
# Étape 3 : démonte, rétrécit, recompose la partition de démarrage -> dist/CyberOS-*.img.xz
set -euo pipefail
cd "$(dirname "$0")/../work"; . ../build/mount.sh; M=/mnt/cy; V=$(cat ../rootfs/usr/share/cyberos/version)
if mountpoint -q $M; then
  rm -rf $M/tmp/build $M/tmp/* $M/etc/apt/apt.conf.d/99build $M/root/.cache; : > $M/etc/resolv.conf
  for d in dev/pts dev sys proc boot/firmware; do umount $M/$d; done; umount $M
fi
# système de fichiers neuf : pas de restes de la construction (se compresse mieux), même UUID, contenu copié à l'identique
o=$(off cyberos.img 1); S=/mnt/cy-src; N=/mnt/cy-new; mkdir -p $S $N
mount -o "ro,loop,offset=$o" cyberos.img $S
U=$(blkid -p -O "$o" -s UUID -o value cyberos.img); mb=$(( $(du -xsm $S | cut -f1) + 500 ))
rm -f root.ext4; truncate -s ${mb}M root.ext4
mkfs.ext4 -q -F -L rootfs -U "$U" -m 1 -O ^orphan_file -E lazy_itable_init=0,lazy_journal_init=0 root.ext4
mount -o loop root.ext4 $N; rsync -aHAXx --numeric-ids $S/ $N/
d=$(rsync -aHAXxni --numeric-ids --checksum --delete --exclude=/lost+found $S/ $N/ | head -5); [ -z "$d" ] || { echo "copie différente : $d"; exit 1; }
umount $N $S; e2fsck -fn root.ext4 >/dev/null
rm -f out.img; dd if=cyberos.img of=out.img bs=512 count=16384 status=none; truncate -s $((o + mb * 1048576)) out.img
echo ", $((mb * 2048))" | sfdisk -q -N 2 out.img
dd if=root.ext4 of=out.img bs=1M oflag=seek_bytes seek="$o" conv=notrunc,sparse status=none; rm -f root.ext4
rm -f new.fat; truncate -s $((1048576 * 512)) new.fat; mkfs.vfat -F 32 -n bootfs -h 16384 new.fat >/dev/null; mcopy -s -Q -i new.fat boot/* ::/
dd if=new.fat of=out.img bs=512 seek=16384 conv=notrunc status=none
mkdir -p ../dist; f=../dist/CyberOS-$V-pi5.img; mv out.img "$f"; ls -lh "$f"
