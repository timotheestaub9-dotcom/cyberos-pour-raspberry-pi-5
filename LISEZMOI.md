# CyberOS 1.3 — Raspberry Pi 5 + Touch Display 2 (10 pouces)

## 1. Avant de brancher : le câble d'alimentation de l'écran

Prise blanche à 3 trous, fils rouge et noir, sur les broches GPIO. Ports USB vers le bas :

- **rouge = broche 2**, tout en haut à droite (5 V)
- **noir = broche 6**, deux broches plus bas dans la même colonne (GND)

À l'envers, l'écran peut être abîmé. Branche ou débranche toujours courant coupé.

## 2. Flasher la carte microSD (16 Go minimum, 32 Go ou plus conseillé)

1. Raspberry Pi Imager → Modèle : **Raspberry Pi 5**
2. Système : tout en bas, **Utiliser une image personnalisée** → `CyberOS-1.3-pi5.img.xz` (ne pas décompresser)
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
- `cyber appel NUMÉRO` prépare un appel dans le Téléphone.
- `cyber chrome` installe Google Chrome à la place de Chromium.

## 5. Téléphoner avec le numéro de ta box

Appli **Téléphone**, page **Ma ligne**, bouton **Chercher ma box**. Le deck doit être relié à la box (câble Ethernet ou Wi-Fi).
Il faut un **casque USB ou Bluetooth avec micro** : le Pi 5 n'a ni micro ni haut-parleur.

**Box qui acceptent un téléphone par le réseau** (FRITZ!Box, Internet-Box de Swisscom) : rien à acheter.
Crée un téléphone IP dans les réglages de la box, puis recopie son identifiant et son mot de passe dans « Direct sur la box ».

**Les autres box** (Livebox, Freebox, SFR, Bbox…) ne donnent pas ces codes. Pour garder ton numéro, il faut un petit
boîtier avec une prise LINE (FXO), par exemple le Grandstream HT813 :

1. Prise téléphone de la box → prise **LINE** du boîtier. Prise réseau du boîtier → box.
2. Dans la page web du boîtier, recopie les réglages affichés dans « Boîtier téléphone » (l'adresse du deck y est déjà).
3. Dans CyberOS, mets l'adresse du boîtier et touche **Enregistrer**.
4. Demande à la box de toujours donner la même adresse au deck, sinon les appels reçus ne le trouveront plus.

Si la ligne reste occupée après un appel, active dans le boîtier la détection de tonalité de fin (« PSTN Disconnect Tone »).

« Autre opérateur » sert pour une ligne achetée sur Internet : ce sera un autre numéro que celui de ta box.

**Urgences :** garde un mobile. Sans courant ou sans Internet, le deck ne peut pas appeler.

Essayé avec une fausse box dans un émulateur, pas encore avec une vraie box ni un vrai boîtier.

## 6. Zero : le couteau suisse façon Flipper Zero

Appli **ZERO** sur l'accueil : un écran à pixels avec une croix, OK et RETOUR (au doigt, ou au clavier avec les flèches,
Entrée et Échap). RETOUR long ramène au bureau. Ton poulpe gagne des niveaux quand tu t'en sers.

**Marche tout de suite :** 9 jeux (Serpent, Blocs, 2048, Oiseau, Casse-briques, Démineur, Morpion, Simon, Labyrinthe 3D), codes de connexion
à 6 chiffres, chronomètre, minuteur, horloge, calculatrice, code QR, code-barres, dés, compteur, métronome, morse, générateur de son,
musique, dessin, notes, réseaux Wi-Fi, appareils Bluetooth, broches GPIO, Archive (le Pi 5 n'a pas de haut-parleur : casque USB ou Bluetooth pour le son).

**Avec un petit module en plus** (le Pi n'a pas ces radios à l'intérieur). Branche toujours **courant coupé**. L'écran garde les broches 2 et 6.

| Menu | Module | Branchement (numéro de broche) |
|---|---|---|
| Infrarouge | récepteur VS1838B ou TSOP38238 | signal 11, + 1 (3,3 V), - 9 |
| | module émetteur infrarouge | signal 12, + 1 (3,3 V), - 9 |
| NFC | PN532, réglé sur I2C | VCC 1 (3,3 V), GND 9, SDA 3, SCL 5 |
| RFID 125 kHz | lecteur USB 125 kHz (EM4100) | une prise USB, c'est tout |
| | ou RDM6300 | + 4 (5 V), - 14, TX vers 10 **par un pont de résistances** (5 V vers 3,3 V) |
| iButton | lecteur 1-Wire | données 7, masse 9, résistance 4,7 k entre 7 et 1 |
| Sub-GHz | CC1101 (**3,3 V seulement**) | VCC 17, GND 20, MOSI 19, MISO 21, SCK 23, CSN 24, GDO0 22 |
| Capteurs météo | clé USB RTL-SDR et son antenne | une prise USB |

Sans module, chaque menu affiche ce qu'il faut et comment le brancher.

**Ce qui n'est pas pareil que sur le Flipper :**

- Sub-GHz : **écoute seulement**, pas d'émission.
- NFC, RFID et iButton : lecture et enregistrement. Pas de copie ni d'imitation de badge. L'écriture marche sur les étiquettes NTAG vierges.
- Pas de Bad USB ni de clé U2F : le Pi 5 ne peut se faire passer pour un clavier USB que par sa prise d'alimentation.
- Pas de télécommande Bluetooth.

Les fichiers sont dans `~/Zero`, aux formats du Flipper (.ir, .nfc, .rfid, .ibtn, .sub, .fmf) : tu peux y copier les tiens.
Le code du verrou ferme Zero, pas tout CyberOS.

Essayé avec de faux modules dans un émulateur, pas encore avec les vrais. Projet indépendant, sans lien avec Flipper Devices.
Les codes des télécommandes universelles viennent de flipperzero-firmware (GPL-3.0).

## Écran à l'envers ou noir ?

- À l'envers : Réglages → Écran → Paysage inversé.
- Noir : remets la carte dans ton ordinateur, ouvre `config.txt` et enlève le `#` d'une des deux lignes
  `dtoverlay=vc4-kms-dsi-ili79600-10-1inch…` à la fin (la 2e si le ruban est sur le connecteur DISP 0).
- Secours : un écran HDMI marche aussi. Ctrl+Alt+F2 avec un clavier USB donne une console.

## Reconstruire l'image

`build/1-base.sh`, `build/2-configure.sh`, `build/3-image.sh` (Linux, root, qemu-user-static, mtools, jq).
`build/slim.sh` (appelé par l'étape 2) allège l'image ; `build/add-packages.sh` ajoute les paquets manquants sans tout refaire ; `build/qemu-test.sh` démarre l'image dans un émulateur.
`tests/tout.sh` lance les essais de Zero (Linux, python3, Pillow, qrencode) ; `xvfb-run python3 tests/zero_fenetre.py` essaie sa fenêtre.
