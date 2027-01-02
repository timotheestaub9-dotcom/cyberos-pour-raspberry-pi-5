# CyberOS pour Raspberry Pi 5

Un OS « cyberdeck » tactile pour Raspberry Pi 5 et Touch Display 2 (10 pouces) : clavier à l'écran, terminal avec
commandes enregistrées, Claude, navigateur, Wi-Fi, Bluetooth, téléphone
par la box, outils réseau et **mode alerte** (Wi-Fi sans box, SOS, guides, boussole au soleil, sans Internet). **Claude Code peut piloter le deck** : écran, applis, terminal, téléphone.
Basé sur Raspberry Pi OS Lite (64 bits).

- **[LISEZMOI.md](LISEZMOI.md)** : branchement, installation avec Raspberry Pi Imager, utilisation, dépannage
- `rootfs/` : les fichiers de CyberOS, tels qu'ils sont copiés dans le système
- `tests/` : les essais
- `build/` : les scripts qui fabriquent l'image et la testent dans un émulateur

L'image prête à flasher (`CyberOS-1.5-pi5.img.xz`, 403 Mo) n'est pas dans ce dépôt : elle est trop grosse pour Git.
Testée en émulation seulement, pas encore sur un vrai Raspberry Pi 5.
