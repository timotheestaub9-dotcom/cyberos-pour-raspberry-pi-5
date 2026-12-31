"""Fichiers de Cyber Zero : ~/Zero/… aux formats du Flipper (.ir .nfc .rfid .ibtn .sub .fmf), et état de l'animal."""
import json
import os
import re
from pathlib import Path

RACINE = Path(os.environ.get("ZERO_DIR", Path.home() / "Zero"))
PARTAGE = Path(os.environ.get("CYBEROS_SHARE", "/usr/share/cyberos")) / "zero"
# dossier (mêmes noms que sur la carte SD du Flipper), extension, nom affiché
TYPES = {"infrared": (".ir", "Infrarouge"), "nfc": (".nfc", "NFC"), "lfrfid": (".rfid", "RFID 125 kHz"),
         "ibutton": (".ibtn", "iButton"), "subghz": (".sub", "Sub-GHz"), "music_player": (".fmf", "Musique"),
         "dessins": (".pbm", "Dessins"), "textes": (".txt", "Textes")}


def dossier(genre):
    d = RACINE / genre
    d.mkdir(parents=True, exist_ok=True)
    return d


def liste(genre):
    try:
        return sorted((p for p in dossier(genre).rglob("*" + TYPES[genre][0]) if p.is_file()), key=lambda p: p.name.lower())
    except OSError:
        return []


def nom_libre(genre, nom):
    nom = re.sub(r"[^\w .-]", "_", nom).strip(" .") or "sans nom"
    ext, d = TYPES[genre][0], dossier(genre)
    p, i = d / (nom + ext), 2
    while p.exists():
        p, i = d / f"{nom} {i}{ext}", i + 1
    return p


def ecris(p, texte, prive=False):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600 if prive else 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(texte)
    tmp.replace(p)


def lis_fff(p):
    """Format « clé: valeur » du Flipper -> [(clé, valeur)], sans les commentaires."""
    out = []
    for l in Path(p).read_text(encoding="utf-8", errors="replace").splitlines():
        if l.startswith("#") or ":" not in l:
            continue
        k, v = l.split(":", 1)
        out.append((k.strip(), v.strip()))
    return out


def dico(p):
    return dict(lis_fff(p))


def fff(*champs):
    return "".join(f"{k}: {v}\n" if k != "#" else f"# {v}\n".replace("#  \n", "#\n") for k, v in champs)


def hexa(b):
    return " ".join(f"{x:02X}" for x in b)


def octets(s):
    return bytes.fromhex(re.sub(r"[^0-9A-Fa-f]", "", s))


def lis_json(nom, defaut):
    try:
        v = json.loads((RACINE / nom).read_text())
        return v if isinstance(v, type(defaut)) else defaut
    except (OSError, ValueError):
        return defaut


def ecris_json(nom, v):
    ecris(RACINE / nom, json.dumps(v, ensure_ascii=False, indent=1), prive=True)
