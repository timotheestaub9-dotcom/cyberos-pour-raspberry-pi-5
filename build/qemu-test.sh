#!/bin/bash
# Démarre l'image finale dans un Raspberry « virtuel » (machine arm64 générique, écran 1200x1920, tactile).
# usage : [FULL=1] qemu-test.sh IMAGE.img   (noyau Ubuntu arm64 dans /tmp/qk/x)
# NET=,hostfwd=udp::5080-:5060 : ouvre un port de la machine de test vers l'émulateur (téléphone)
# FULL=1 : carte de 16 Go + initramfs et cmdline du Pi, pour tester le vrai premier démarrage (agrandissement)
set -e
IMG=$1; T=/tmp/qt; mkdir -p $T; . "$(dirname "$0")/mount.sh"; K=/tmp/qk/x; V=$(ls $K/lib/modules)
cp --sparse=always "$IMG" $T/t.img; truncate -s $([ -n "${FULL:-}" ] && echo 16G || echo +3G) $T/t.img
mkdir -p $T/m; mount -o "loop,offset=$(off $T/t.img 1)" $T/t.img $T/m
cp -r $K/lib/modules/"$V" $T/m/lib/modules/; [ -f "$T/m/lib/modules/$V/modules.dep" ] || depmod -b $T/m "$V"
[ -n "${FULL:-}" ] || sed -i 's|^\(PARTUUID=[^ ]*-01.*\)|#\1|' $T/m/etc/fstab          # le noyau de test n'a pas forcément vfat au même endroit
printf 'virtio_gpu\nvirtio_input\n' > $T/m/etc/modules-load.d/qemu.conf
ln -sf /dev/null $T/m/etc/systemd/system/dev-zram0.swap; mkdir -p $T/m/etc/rpi; rm -f $T/m/usr/lib/systemd/system-generators/*swap* $T/m/usr/lib/systemd/system-generators/*zram*   # pas de zram dans ce noyau
umount $T/m
zcat -f $K/boot/vmlinuz-"$V" > $T/Image
A="root=/dev/vda2 rootfstype=ext4 rw rootwait console=ttyAMA0 loglevel=4 fbcon=rotate:1 systemd.zram=0"; X=()
if [ -n "${FULL:-}" ]; then
  B="$(dirname "$0")/../work/boot"; rm -rf $T/i; mkdir -p $T/i/conf $T/i/usr/lib/modules/"$V"; m=$T/i/usr/lib/modules/$V
  find "$K/lib/modules/$V" \( -name 'virtio-rng.ko*' -o -name 'nls_iso8859-1.ko*' -o -name 'nls_ascii.ko*' \) -exec cp {} "$m"/ \;
  zstd -dq --rm "$m"/*.zst 2>/dev/null || true; cp "$K/lib/modules/$V"/modules.{order,builtin,builtin.modinfo} "$m"/
  ln -s usr/lib $T/i/lib; depmod -b $T/i "$V"; rm $T/i/lib; printf 'virtio-rng\nnls_iso8859-1\nnls_ascii\n' > $T/i/conf/modules
  (cd $T/i; find . | cpio -o -H newc --quiet) > $T/extra.cpio
  cp "$B/initramfs_2712" $T/initrd; truncate -s %4 $T/initrd; cat $T/extra.cpio >> $T/initrd
  A="$(sed 's/console=serial0,115200 console=tty1/console=tty1 console=ttyAMA0/; s/ quiet//; s/loglevel=3/loglevel=4/' "$B/cmdline.txt") systemd.zram=0"
  X=(-initrd $T/initrd -device virtio-rng-pci)
fi
exec qemu-system-aarch64 -M virt -cpu cortex-a76 -accel tcg,thread=multi -smp 4 -m 4096 -kernel $T/Image \
  -append "$A" "${X[@]}" \
  -drive file=$T/t.img,format=raw,if=none,id=d -device virtio-blk-pci,drive=d \
  -device virtio-gpu-pci,xres=1200,yres=1920 -device virtio-multitouch-pci -device virtio-net-pci,netdev=n -netdev "user,id=n${NET:-}" \
  -display none -vga none -chardev socket,id=c,path=$T/ser,server=on,wait=off,logfile=$T/serial.log -serial chardev:c -qmp unix:$T/qmp,server,nowait -monitor none
