#!/bin/bash
# Exécuté DANS l'image, après copie de rootfs/
set -euo pipefail
export LC_ALL=C.UTF-8 PATH=/usr/sbin:/usr/bin:/sbin:/bin
echo cyberdeck > /etc/hostname; sed -i 's/raspberrypi/cyberdeck/g' /etc/hosts
grep -q cyberdeck /etc/hosts || echo "127.0.1.1 cyberdeck" >> /etc/hosts
sed -i 's/^# *\(fr_FR.UTF-8\|en_US.UTF-8\|fr_CH.UTF-8\)/\1/' /etc/locale.gen
locale -a | grep -q fr_FR.utf8 || locale-gen
echo 'LANG=fr_FR.UTF-8' > /etc/default/locale;
sed -i 's/^XKBLAYOUT=.*/XKBLAYOUT="fr"/; s/^XKBVARIANT=.*/XKBVARIANT=""/' /etc/default/keyboard
ln -sf /usr/share/zoneinfo/Europe/Paris /etc/localtime; echo Europe/Paris > /etc/timezone
old=$(getent passwd 1000 | cut -d: -f1 || true); [ -n "$old" ] && [ "$old" != cyber ] && userdel -r "$old" 2>/dev/null || true
id cyber >/dev/null 2>&1 || useradd -m -u 1000 -s /bin/bash cyber
for g in adm dialout cdrom sudo audio video plugdev games users input render netdev bluetooth gpio i2c spi; do
  getent group $g >/dev/null && usermod -aG $g cyber; done
echo 'cyber:cyberos' | chpasswd
umask 077; getent shadow cyber | cut -d: -f2 > /etc/cyberos/factory-hash; umask 022
touch /home/cyber/.hushlogin; mkdir -p /home/cyber/{Documents,Images,projets}
install -d /usr/share/fonts/truetype/cyberos; cp /usr/share/cyberos/fonts/*.ttf /usr/share/fonts/truetype/cyberos/; fc-cache -f
rm -rf /home/cyber/.local/share/claude /home/cyber/.local/bin/claude   # téléchargé à la 1re ouverture, voir /usr/bin/claude
mkdir -p /home/cyber/.config/cyberos
chown -R cyber:cyber /home/cyber
chmod 440 /etc/sudoers.d/010_cyber; visudo -cq; chown root:root /etc/sudoers.d/010_cyber
systemctl enable getty@tty1.service cyberos-radio.service cyberos-noyau.service bluetooth.service NetworkManager.service
systemctl disable ssh.service 2>/dev/null || true
systemctl disable userconfig.service NetworkManager-wait-online.service 2>/dev/null || true
systemctl set-default multi-user.target
update-desktop-database -q 2>/dev/null || true
python3 -m compileall -q /usr/lib/cyberos
for f in /var/lib/systemd/rfkill/*; do [ -e "$f" ] && echo 0 > "$f"; done
rm -f /usr/sbin/policy-rc.d; rm -rf /var/lib/apt/lists/* /var/cache/apt/*.bin /var/log/*.log /var/log/apt/*
: > /etc/machine-id; rm -f /var/lib/dbus/machine-id /etc/ssh/ssh_host_*
