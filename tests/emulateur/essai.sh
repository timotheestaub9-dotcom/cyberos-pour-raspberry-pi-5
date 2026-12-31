#!/bin/bash
# Dans l’émulateur : vrai noyau Linux, matériel simulé par le noyau.
# À copier ici : rc-core.ko rc-loopback.ko gpio-sim.ko i2c-stub.ko (paquet linux-modules-extra du noyau de test)
cd "$(dirname "$0")"; sudo insmod ./rc-core.ko 2>/dev/null; sudo insmod ./rc-loopback.ko; sudo insmod ./gpio-sim.ko; sudo insmod ./i2c-stub.ko chip_addr=0x24,0x76
C=/sys/kernel/config; mountpoint -q $C || sudo mount -t configfs none $C
sudo mkdir -p $C/gpio-sim/pi/b; echo 54 | sudo tee $C/gpio-sim/pi/b/num_lines >/dev/null; echo pinctrl-rp1 | sudo tee $C/gpio-sim/pi/b/label >/dev/null; echo 1 | sudo tee $C/gpio-sim/pi/live >/dev/null
sudo udevadm settle; ls -l /dev/lirc* /dev/gpiochip* /dev/i2c-*
exec python3 essai.py
