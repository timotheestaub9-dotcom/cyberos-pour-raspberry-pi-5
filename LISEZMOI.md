# CyberOS 1.5 — Raspberry Pi 5 + Touch Display 2 (10 pouces)

## 1. Avant de brancher : le câble d'alimentation de l'écran

Prise blanche à 3 trous, fils rouge et noir, sur les broches GPIO. Ports USB vers le bas :

- **rouge = broche 2**, tout en haut à droite (5 V)
- **noir = broche 6**, deux broches plus bas dans la même colonne (GND)

À l'envers, l'écran peut être abîmé. Branche ou débranche toujours courant coupé.

## 2. Flasher la carte microSD (16 Go minimum, 32 Go ou plus conseillé)

1. Raspberry Pi Imager → Modèle : **Raspberry Pi 5**
2. Système : tout en bas, **Utiliser une image personnalisée** → `CyberOS-1.5-pi5.img.xz` (ne pas décompresser)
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

## 6. Mode alerte : quand il n'y a plus de réseau

Tuile **ALERTE** sur l'accueil, puis **Activer le mode alerte**. Rien ne démarre avant cet appui, et rien ne redémarre tout seul après une coupure.
Il n'y a rien à acheter : tout marche avec le Raspberry Pi seul.

**Le Wi-Fi sans box.** Le deck crée le réseau `SOS-CYBEROS`. Les téléphones, tablettes et ordinateurs à 10 ou 30 mètres scannent le code QR, et une page
s'ouvre (sinon : `http://10.43.0.1`). Ils peuvent s'écrire, envoyer un SOS au deck et lire les guides. Rien à installer.
**Ce Wi-Fi ne donne pas Internet**, et un SOS n'appelle pas les secours : il s'affiche sur le deck et chez les autres appareils connectés.
Pendant ce temps, le deck quitte le Wi-Fi de ta box. Il le retrouve quand tu touches **Quitter le mode alerte**.

| Onglet | Ce qu'il fait |
|---|---|
| État | nom, mot de passe et code QR du Wi-Fi, nombre d'appareils, réseau ouvert à tous ou non |
| Messages | la discussion ; un SOS rallume l'écran et passe devant |
| Signaux | SOS lumineux, texte en morse, lampe blanche, lumière rouge |
| Guides | 19 fiches : massage cardiaque, saignement, brûlure, eau, froid, feu, abri, sirènes… |
| Boussole | trouve le nord avec le soleil, la lune ou les étoiles, et la direction d'une autre ville |
| Soleil et lune | lever, coucher, lumière qui reste, phase de la lune |
| Minuteurs | rythme du massage cardiaque, eau qui bout, Javel, chronomètre |
| Mon sac, Ma fiche, Carnet | liste à préparer, infos médicales, notes |
| Énergie, heure | économie de batterie, durée estimée, réglage de l'heure |

**À savoir :**

- Pas de GPS : le Raspberry Pi n'en a pas. La boussole est un calcul. Il lui faut ta ville, la bonne heure et un ciel dégagé.
- Le Raspberry Pi n'a pas de haut-parleur : les sons demandent un casque ou une enceinte.
- Les messages restent sur la carte jusqu'à ce que tu les effaces. La fiche médicale n'est jamais envoyée sur le Wi-Fi.
- Les guides sont un aide-mémoire, pas une formation. Dès qu'un réseau marche, appelle le 112.
- Essayé dans un émulateur avec de fausses cartes Wi-Fi, pas encore sur un vrai Raspberry Pi 5.

Villes : GeoNames (CC BY 4.0) et Natural Earth (domaine public).

## 7. Claude pilote le deck

Tuile **CLAUDE CODE** (la tuile CLAUDE est le site claude.ai, elle ne peut pas toucher au deck). Il faut Internet et un compte qui donne droit à Claude Code.
Écris ce que tu veux, avec tes mots :

- « Appelle Maman »
- « Ouvre le navigateur et trouve la météo de demain »
- « Range mes photos par mois »
- « Baisse le son et la lumière »

Il voit l'écran, touche, écrit, ouvre et ferme les applis, et se sert du terminal avec tous les droits du deck. Claude Code contrôle ou te demande
les actions risquées. Tu l'arrêtes à tout moment avec **ESC**.

**Téléphone.** Ta ligne doit déjà marcher (partie 5). Claude compose, et c'est **toi qui parles**, avec ton casque. Un panneau montre le nom et le numéro :
touche **Appeler** ou **Annuler**. Pour qu'il appelle sans ton doigt : Réglages, **Claude**. L'appel part alors après 5 secondes. Les urgences, les numéros
surtaxés, l'étranger et les codes avec * ou # attendent toujours ton doigt.

**Attention :** les photos de l'écran partent chez Anthropic pour être lues. Ferme ce que tu ne veux pas montrer. Une page web peut aussi essayer de piéger
Claude avec de fausses consignes : garde un œil sur ce qu'il fait.

La commande derrière tout ça s'appelle `cyber-mains` ; tape-la dans le terminal pour voir ce qu'elle sait faire.

## Écran à l'envers ou noir ?

- À l'envers : Réglages → Écran → Paysage inversé.
- Noir : remets la carte dans ton ordinateur, ouvre `config.txt` et enlève le `#` d'une des deux lignes
  `dtoverlay=vc4-kms-dsi-ili79600-10-1inch…` à la fin (la 2e si le ruban est sur le connecteur DISP 0).
- Secours : un écran HDMI marche aussi. Ctrl+Alt+F2 avec un clavier USB donne une console.

## Reconstruire l'image

`build/1-base.sh`, `build/2-configure.sh`, `build/3-image.sh` (Linux, root, qemu-user-static, mtools, jq).
`build/slim.sh` (appelé par l'étape 2) allège l'image ; `build/add-packages.sh` ajoute les paquets manquants sans tout refaire ; `build/qemu-test.sh` démarre l'image dans un émulateur.
`tests/alerte_*.py` : essais du mode alerte (messagerie, calcul du soleil et de la lune, fenêtre avec `xvfb-run`).
`tests/mains.py` : essais des « mains » de Claude et des demandes d'appel.
