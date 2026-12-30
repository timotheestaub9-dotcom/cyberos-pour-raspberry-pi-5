# CyberOS 1.0 — Raspberry Pi 5 + Touch Display 2 (10 pouces)

## 1. Avant de brancher : le câble d'alimentation de l'écran

Prise blanche à 3 trous, fils rouge et noir, sur les broches GPIO. Ports USB vers le bas :

- **rouge = broche 2**, tout en haut à droite (5 V)
- **noir = broche 6**, deux broches plus bas dans la même colonne (GND)

À l'envers, l'écran peut être abîmé. Branche ou débranche toujours courant coupé.

## 2. Flasher la carte microSD (16 Go minimum, 32 Go ou plus conseillé)

1. Raspberry Pi Imager → Modèle : **Raspberry Pi 5**
2. Système : tout en bas, **Utiliser une image personnalisée** → `CyberOS-1.0-pi5.img.xz` (ne pas décompresser)
3. Stockage : ta carte microSD → **Écrire**. Si Imager propose des réglages, réponds **Non**.
4. Carte dans le Pi (sous la carte, côté opposé aux ports USB), puis courant.

Le premier démarrage agrandit le système à la taille de la carte : compte une à deux minutes.

## 3. Alimentation

Le Pi 5 et l'écran veulent **5 V / 5 A : l'alim officielle 27 W USB-C**. Un câble USB-A sur un chargeur de téléphone
ou un PC peut démarrer, mais avec des redémarrages ou un éclair d'alerte. `cyber health` te dit si la tension est bonne.
Un ventilateur ou un dissipateur (Active Cooler) est conseillé.

## 4. Utiliser

- Utilisateur `cyber`, mot de passe d'usine `cyberos` : change-le dans Réglages → Sécurité.
- Le clavier sort quand tu touches un champ de texte. Icône clavier en haut : montrer / cacher.
- Appui long = accents et symboles. Double appui sur CTRL / ALT / ⇧ = verrouillé.
- En haut : tes applis ouvertes, touche pour passer de l'une à l'autre, ✕ pour fermer, CYBEROS pour l'accueil.
- Dans le terminal : `cyber` (menu), `cyber add "Nom" "commande"` (ajoute la tienne), `ia` (Claude Code), `maj` (mises à jour).
- Claude Code se télécharge tout seul à la première ouverture (Internet nécessaire).
- `cyber chrome` installe Google Chrome à la place de Chromium.

## Écran à l'envers ou noir ?

- À l'envers : Réglages → Écran → Paysage inversé.
- Noir : remets la carte dans ton ordinateur, ouvre `config.txt` et enlève le `#` d'une des deux lignes
  `dtoverlay=vc4-kms-dsi-ili79600-10-1inch…` à la fin (la 2e si le ruban est sur le connecteur DISP 0).
- Secours : un écran HDMI marche aussi. Ctrl+Alt+F2 avec un clavier USB donne une console.

## Reconstruire l'image

`build/1-base.sh`, `build/2-configure.sh`, `build/3-image.sh` (Linux, root, qemu-user-static, mtools, jq).
`build/slim.sh` (appelé par l'étape 2) allège l'image ; `build/add-packages.sh` ajoute les paquets manquants sans tout refaire ; `build/qemu-test.sh` démarre l'image dans un émulateur.
