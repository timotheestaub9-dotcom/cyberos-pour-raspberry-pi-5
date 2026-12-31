#!/usr/bin/python3
"""cyber — la commande à tout faire de CyberOS.

  cyber               menu des commandes (tape pour chercher)
  cyber list          toutes les commandes enregistrées
  cyber run ID        lance une commande enregistrée
  cyber add NOM CMD   enregistre ta propre commande
  cyber rm ID         supprime une de tes commandes
  cyber code          Claude Code
  cyber update        met tout à jour
  cyber appel NUMÉRO  prépare un appel dans le Téléphone
  cyber health        température, tension, mémoire
  cyber subnet        réseau local actuel (ex. 192.168.1.0/24)
  cyber chrome        installe Google Chrome à la place de Chromium
"""
import ipaddress
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commands_db as db  # noqa: E402
import sysinfo  # noqa: E402

C, P, G, Y, D, N = "\033[96m", "\033[95m", "\033[92m", "\033[93m", "\033[2m", "\033[0m"


def subnet():
    r = subprocess.run(["ip", "-j", "-4", "route", "get", "1.1.1.1"], capture_output=True, text=True).stdout
    try:
        dev = json.loads(r)[0]["dev"]
        a = subprocess.run(["ip", "-j", "-4", "addr", "show", dev], capture_output=True, text=True).stdout
        i = next(x for x in json.loads(a)[0]["addr_info"] if x["scope"] == "global")
        net = ipaddress.ip_network(f"{i['local']}/{i['prefixlen']}", strict=False)
        if net.prefixlen < 22:       # hôtel, campus… : on reste sur le bloc de 256 adresses autour de nous
            net = ipaddress.ip_network(f"{i['local']}/24", strict=False)
        return str(net)
    except (ValueError, LookupError, StopIteration):
        return None


def fill(cmd):
    answers = {}

    def ask(m):
        q, d = m.group(1), m.group(2)
        if q not in answers:
            if d == "gateway":
                d = sysinfo.gateway() or "192.168.1.1"
            v = input(f"{C}{q}{N}" + (f" {D}[{d}]{N}" if d else "") + " : ").strip() or (d or "")
            if not v:
                raise KeyboardInterrupt
            answers[q] = shlex.quote(v)
        return answers[q]
    return db.PARAM.sub(ask, cmd)


def run_cmd(ident):
    c = db.get(ident)
    if not c:
        sys.exit(f"Commande inconnue : {ident}  (cyber list)")
    print(f"{C}▌{c.name}{N} {D}{c.desc}{N}")
    try:
        cmd = fill(c.cmd)
        print(f"{D}$ {cmd}{N}\n")
        r = subprocess.run(["bash", "-c", cmd]).returncode
        if r not in (0, 130):
            print(f"\n{Y}Terminé avec le code {r}{N}")
        return r
    except (KeyboardInterrupt, EOFError):
        print()
        return 130


def menu():
    cmds = db.load()
    width = max(len(c.name) for c in cmds)
    lines = [f"{c.id}\t{P}{c.cat:<10}{N} {C}{c.name:<{width}}{N}  {D}{c.desc}{N}" for c in cmds]
    if not shutil.which("fzf"):
        return listing()
    r = subprocess.run(["fzf", "--ansi", "--delimiter=\t", "--with-nth=2", "--layout=reverse", "--height=100%",
                        "--prompt=cyber › ", "--border=none", "--info=inline",
                        "--color=fg:#d6f6ff,bg:-1,hl:#ff2a6d,fg+:#00f0ff,bg+:#0a1a26,prompt:#00f0ff,pointer:#ff2a6d"],
                       input="\n".join(lines), stdout=subprocess.PIPE, text=True)
    if r.returncode == 0 and r.stdout.strip():
        return run_cmd(r.stdout.split("\t", 1)[0])
    return 0


def listing():
    cat = None
    for c in sorted(db.load(), key=lambda c: c.cat):
        if c.cat != cat:
            cat = c.cat
            print(f"\n{P}{cat}{N}")
        print(f"  {C}{c.id:<14}{N} {c.name}  {D}{c.desc}{N}")
    return 0


def health():
    t = sysinfo.temp()
    u, tot = sysinfo.mem()
    if t is not None:
        print(f"Température   {(G if t < 70 else Y if t < 80 else P)}{t:.1f} °C{N}")
    print(f"Mémoire       {u:.1f} / {tot:.1f} Go")
    try:
        raw = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True).stdout
        v = int(raw.strip().split("=")[1], 16)
    except (OSError, IndexError, ValueError):
        print("Alimentation  non mesurable ici")
        return 0
    flags = {0: "tension trop faible en ce moment", 1: "fréquence bridée", 2: "ralenti en ce moment",
             3: "limite de température atteinte", 16: "tension trop faible depuis le démarrage",
             18: "a été ralenti depuis le démarrage", 19: "a déjà trop chauffé"}
    hits = [m for b, m in flags.items() if v >> b & 1]
    print(f"Alimentation  {G}OK{N}" if not hits else f"Alimentation  {Y}" + ", ".join(hits) + N)
    if v & 0x10001:
        print(f"\n{Y}Prends l'alim officielle 27 W (5 V / 5 A) : l'écran et l'USB tirent beaucoup.{N}")
    return 0


def update():
    r = subprocess.call("sudo apt-get update && sudo apt-get -y full-upgrade && sudo apt-get -y autoremove", shell=True)
    if os.path.exists(os.path.expanduser("~/.local/bin/claude")):
        subprocess.call(["claude", "update"])
    print(f"\n{G}À jour.{N} Redémarre si le noyau a changé." if r == 0 else f"\n{Y}La mise à jour s'est arrêtée (code {r}).{N}")
    return r


def code():
    d = os.path.expanduser("~/projets")
    os.makedirs(d, exist_ok=True)
    os.chdir(d)
    return subprocess.call(["claude"])


def chrome():
    if shutil.which("google-chrome-stable"):
        print("Google Chrome est déjà là.")
        return 0
    url = "https://dl.google.com/linux/direct/google-chrome-stable_current_arm64.deb"
    print("Téléchargement de Google Chrome (ARM64)…")
    r = subprocess.call(f"cd $(mktemp -d) && chmod 755 . && curl -fL -o chrome.deb {url} && sudo apt-get update && "
                        "sudo apt-get install -y ./chrome.deb", shell=True)
    print(f"{G}Chrome installé : la tuile Navigateur l'utilise maintenant.{N}" if r == 0 else f"{Y}Échec, Chromium reste en place.{N}")
    return r


def main():
    a = sys.argv[1:]
    if not a:
        return menu()
    cmd, rest = a[0], a[1:]
    if cmd == "list":
        return listing()
    if cmd == "run" and rest:
        return run_cmd(rest[0])
    if cmd == "add" and len(rest) >= 2:
        print(f"{G}Enregistrée :{N} cyber run {db.add(rest[0], ' '.join(rest[1:]))}")
        return 0
    if cmd == "rm" and rest:
        print("Supprimée." if db.remove(rest[0]) else "Pas trouvée dans tes commandes perso.")
        return 0
    if cmd == "subnet":
        s = subnet()
        if not s:
            sys.exit("Pas de réseau.")
        print(s)
        return 0
    if cmd == "appel":
        subprocess.Popen(["cyber-phone", " ".join(rest)] if rest else ["cyber-phone"], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0
    fn = {"code": code, "update": update, "health": health, "chrome": chrome}.get(cmd)
    if fn:
        return fn()
    if db.get(cmd):
        return run_cmd(cmd)
    print(__doc__)
    return 0 if re.match(r"-?-?h(elp)?$", cmd) else 1


if __name__ == "__main__":
    sys.exit(main())
