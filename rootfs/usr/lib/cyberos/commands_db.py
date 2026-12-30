"""Lecture des commandes enregistrées (système + perso)."""
import os
import re
from pathlib import Path
from typing import NamedTuple

SYSTEM = Path(os.environ.get("CYBEROS_COMMANDS", "/etc/cyberos/commands.tsv"))
USER = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "cyberos" / "commands.tsv"
# {Question} ou {Question=défaut} ; les accolades JSON/awk ({ .x }, {print}) ne commencent pas par une majuscule
PARAM = re.compile(r"\{([A-Z][^{}=]*|utilisateur@adresse)(?:=([^{}]*))?\}")


class Command(NamedTuple):
    id: str
    cat: str
    name: str
    desc: str
    cmd: str


def load():
    out = {}
    for f in (SYSTEM, USER):
        try:
            lines = f.read_text().splitlines()
        except OSError:
            continue
        for ln in lines:
            p = ln.split("\t", 4)
            if ln.startswith("#") or len(p) != 5:
                continue
            out[p[0]] = Command(*p)
    return list(out.values())


def get(ident):
    return next((c for c in load() if c.id == ident), None)


def add(name, cmd, desc="", cat="Perso"):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "cmd"
    ids, ident, n = {c.id for c in load()}, base, 2
    while ident in ids:
        ident, n = f"{base}-{n}", n + 1
    clean = [x.replace("\t", " ").replace("\n", " ").strip() for x in (ident, cat, name, desc or cmd[:50], cmd)]
    USER.parent.mkdir(parents=True, exist_ok=True)
    with USER.open("a") as f:
        f.write("\t".join(clean) + "\n")
    return ident


def remove(ident):
    try:
        lines = USER.read_text().splitlines()
    except OSError:
        return False
    keep = [x for x in lines if x.split("\t", 1)[0] != ident]
    USER.write_text("".join(x + "\n" for x in keep))
    return len(keep) != len(lines)
