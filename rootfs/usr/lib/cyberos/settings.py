#!/usr/bin/python3
"""Réglages + écran de bienvenue."""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
import sysinfo  # noqa: E402

ZONES = ["Europe/Paris", "Europe/Zurich", "Europe/Brussels", "Europe/Luxembourg", "Europe/London", "America/Montreal",
         "America/New_York", "America/Los_Angeles", "Africa/Casablanca", "Asia/Tokyo", "UTC"]
COUNTRIES = [("FR", "France"), ("CH", "Suisse"), ("BE", "Belgique"), ("LU", "Luxembourg"), ("DE", "Allemagne"),
             ("IT", "Italie"), ("ES", "Espagne"), ("GB", "Royaume-Uni"), ("CA", "Canada"), ("US", "États-Unis"), ("JP", "Japon")]


def admin(*a, stdin=None):
    return run(["sudo", "-n", "cyber-admin", *a], 60, stdin)


def backlight():
    d = sorted(glob.glob("/sys/class/backlight/*"))
    return d[0] if d else None


def choice(options, current, cb):
    """Boutons segmentés."""
    row, grp = box(False, 8), None
    for key, txt in options:
        rb = Gtk.RadioButton.new_with_label_from_widget(grp, txt)
        grp = grp or rb
        rb.set_mode(False)
        rb.set_can_focus(False)
        rb.set_active(key == current)
        rb.connect("toggled", lambda b, k=key: b.get_active() and cb(k))
        row.add(rb)
    return row


def combo(options, current, cb):
    c = Gtk.ComboBoxText()
    for k, t in options:
        c.append(k, t)
    c.set_active_id(current)
    c.connect("changed", lambda w: cb(w.get_active_id()))
    c.set_halign(Gtk.Align.START)
    return c


class Settings(AppWindow):
    def __init__(self):
        super().__init__("cyber-settings", "RÉGLAGES")
        self.s = load_settings()
        self.page("bienvenue", "Bienvenue", self.welcome())
        self.page("ecran", "Écran", self.screen())
        self.page("clavier", "Clavier", self.keyboard())
        self.page("son", "Son", self.sound())
        self.page("compte", "Sécurité", self.security())
        self.page("claude", "Claude", self.claude())
        self.page("region", "Région", self.region())
        self.page("infos", "À propos", self.about())

    def welcome(self):
        def step(n, t, d, b):
            r = cls(box(False, 14, label(n, "h1")), "card")
            r.pack_start(box(True, 2, label(t, "h2"), label(d, "dim", wrap=True)), True, True, 0)
            b.set_valign(Gtk.Align.CENTER)
            r.pack_end(b, False, False, 0)
            return r
        return box(True, 12, label("Bienvenue dans CyberOS", "h1"),
                   step("1", "Internet", "Wi-Fi, ou branche simplement un câble Ethernet.", button("Ouvrir", lambda: spawn(["cyber-net", "wifi"]), "primary")),
                   step("2", "Mot de passe", "Celui d'usine est « cyberos ». Choisis le tien.", button("Changer", lambda: self.goto("compte"), "primary")),
                   step("3", "Claude", "Connecte ton compte, il reste mémorisé.", button("Ouvrir", lambda: spawn(["cyber-browser", "--claude"]), "primary")),
                   step("4", "Clavier et région", "AZERTY, QWERTY ou QWERTZ. Heure et pays du Wi-Fi.", button("Régler", lambda: self.goto("clavier"), "primary")),
                   box(False, 0, button("C'est bon, ne plus afficher", self.finish)))

    def goto(self, name):
        self.stack.get_child_by_name(name).get_child().get_child()._tab.set_active(True)

    def finish(self):
        save_settings(welcomed=True)
        self.destroy()

    def screen(self):
        bl = backlight()
        parts = [label("Écran", "h1")]
        if bl:
            mx = int(sysinfo._read(bl + "/max_brightness", "100") or 100)
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 1)
            sc.set_draw_value(False)
            sc.set_value(100 * int(sysinfo._read(bl + "/brightness", str(mx)) or mx) / mx)

            def setb(w):
                try:
                    with open(bl + "/brightness", "w") as f:
                        f.write(str(max(1, round(mx * w.get_value() / 100))))
                except OSError as e:
                    print(e)
            sc.connect("value-changed", setb)
            parts += [label("Luminosité", "dim"), sc]

        def rot(v):
            save_settings(transform=v)
            spawn(["cyber-screen", "apply"])

        def scale(v):
            save_settings(scale=float(v))
            spawn(["cyber-screen", "apply"])
        parts += [label("Orientation", "dim"),
                  choice([("270", "Paysage"), ("90", "Paysage inversé"), ("normal", "Portrait"), ("180", "Portrait inversé")], self.s["transform"], rot),
                  label("Taille de l'interface", "dim"),
                  choice([("1.25", "Petite"), ("1.5", "Normale"), ("1.875", "Grande")], str(self.s["scale"]), scale),
                  label("Mise en veille de l'écran", "dim"),
                  choice([("5", "5 min"), ("10", "10 min"), ("30", "30 min"), ("0", "Jamais")], str(self.s["sleep_min"]),
                         lambda v: (save_settings(sleep_min=int(v)), spawn(["cyber-screen", "idle"])))]
        return box(True, 12, *parts)

    def keyboard(self):
        def setl(v):
            save_settings(layout=v)
            kbd("reload")
        sw = Gtk.Switch(active=self.s["kbd_auto"], halign=Gtk.Align.START)
        sw.connect("notify::active", lambda w, _p: (save_settings(kbd_auto=w.get_active()), kbd("reload")))
        t = watch_entry(Gtk.Entry(placeholder_text="Essaie ici"))
        return box(True, 14, label("Clavier", "h1"), label("Disposition", "dim"),
                   choice([("azerty", "AZERTY"), ("qwerty", "QWERTY"), ("qwertz", "QWERTZ")], self.s["layout"], setl),
                   label("Sortir tout seul quand on touche un champ de texte", "dim"), sw, t,
                   label("Appui long sur une lettre : accents. Double appui sur CTRL, ALT ou ⇧ : verrouillé (rose). "
                         "Glisse le doigt pour choisir dans la bulle.", "dim", wrap=True))

    def sound(self):
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        sc.set_draw_value(False)
        m = re.search(r"([\d.]+)", run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], 5)[1])
        sc.set_value(float(m.group(1)) * 100 if m else 50)
        sc.connect("value-changed", lambda w: spawn(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{w.get_value():.0f}%"]))
        return box(True, 14, label("Son", "h1"), label("Volume", "dim"), sc,
                   label("Le Raspberry Pi 5 n'a pas de haut-parleur ni de prise jack : utilise un casque Bluetooth, l'USB ou le HDMI.", "dim", wrap=True))

    def security(self):
        p1 = watch_entry(Gtk.Entry(placeholder_text="Nouveau mot de passe", visibility=False))
        p2 = watch_entry(Gtk.Entry(placeholder_text="Encore une fois", visibility=False))
        msg, smsg = label("", "dim", wrap=True), label("", "dim", wrap=True)

        def change():
            a, b = p1.get_text(), p2.get_text()
            if len(a) < 6 or a != b:
                msg.set_text("Les deux doivent être identiques, 6 caractères minimum.")
                return
            code, out = admin("password", stdin=a + "\n")
            msg.set_text("Mot de passe changé." if code == 0 else out)
            if code == 0:
                p1.set_text("")
                p2.set_text("")
        ssh = Gtk.Switch(active=run(["systemctl", "is-active", "--quiet", "ssh"], 5)[0] == 0, halign=Gtk.Align.START)

        def tog(w, on):
            code, out = admin("ssh", "on" if on else "off")
            smsg.set_text((f"ssh cyber@{sysinfo.network()['ip'] or 'cyberdeck.local'}" if on else "SSH éteint.") if code == 0 else out)
            w.set_state(on and code == 0)
            return True
        ssh.connect("state-set", tog)
        return box(True, 12, label("Mot de passe", "h1"), label("Utilisateur : cyber", "dim"), p1, p2,
                   box(False, 0, button("Changer", change, "primary")), msg,
                   label("Accès à distance (SSH)", "h2"), ssh, smsg,
                   label("Impossible à activer tant que le mot de passe d'usine n'est pas changé.", "dim", wrap=True))

    def claude(self):
        sw = Gtk.Switch(active=self.s["claude_appelle"], halign=Gtk.Align.START)
        sw.connect("notify::active", lambda w, _p: save_settings(claude_appelle=w.get_active()))
        return box(True, 14, label("Claude", "h1"),
                   label("Dans CLAUDE CODE, écris ce que tu veux : « appelle Maman », « ouvre YouTube », « range mes photos ». "
                         "Il voit l'écran, touche, écrit, ouvre les applis et se sert du terminal.", wrap=True),
                   box(False, 0, button("Ouvrir Claude Code", lambda: spawn(["foot", "--app-id=cyber-code", "-e", "cyber", "code"]), "primary")),
                   label("Appeler sans attendre mon doigt", "h2"), sw,
                   label("Éteint : tu touches « Appeler » à chaque fois. Allumé : l'appel part après 5 secondes, avec un bouton Annuler. "
                         "Les urgences, les numéros surtaxés et l'étranger attendent toujours ton doigt.", "dim", wrap=True),
                   label("La photo de l'écran part chez Anthropic pour que Claude la lise. Ferme ce que tu ne veux pas montrer.", "warn", wrap=True))

    def region(self):
        tz = run(["timedatectl", "show", "-p", "Timezone", "--value"], 5)[1] or "Europe/Paris"
        zones = ZONES if tz in ZONES else [tz, *ZONES]
        msg = label("", "dim")

        def res(r):
            msg.set_text("Enregistré." if r[0] == 0 else r[1])
        return box(True, 12, label("Région", "h1"), label("Fuseau horaire", "dim"),
                   combo([(z, z.replace("_", " ")) for z in zones], tz, lambda v: res(admin("timezone", v))),
                   label("Pays du Wi-Fi (canaux autorisés)", "dim"),
                   combo(COUNTRIES, sysinfo._read("/etc/cyberos/country", "FR"), lambda v: res(admin("country", v))), msg)

    def about(self):
        model = sysinfo._read("/proc/device-tree/model", "?").rstrip("\0")
        u, t = sysinfo.mem()
        _d, dt = sysinfo.disk()
        volt = "trop faible ! Prends l'alim 27 W officielle" if sysinfo.undervoltage() else "correcte"
        return box(True, 12, label("CyberOS", "h1"),
                   label(f"Version      {sysinfo._read(SHARE / 'version', 'dev')}\nMachine      {model}\nMémoire      {t:.1f} Go\n"
                         f"Stockage     {dt:.0f} Go\nNoyau        {os.uname().release}\nAlim         {volt}"),
                   box(False, 10, button("Mettre à jour", lambda: spawn(["cyber-run", "maj"]), "primary"),
                       button("Installer Google Chrome", lambda: spawn(["foot", "--app-id=cyber-term", "--hold", "-e", "cyber", "chrome"]))),
                   label("Basé sur Raspberry Pi OS (Debian). Pas affilié à Raspberry Pi ni à Anthropic.", "dim", wrap=True))


if __name__ == "__main__":
    Settings().open(sys.argv[1] if len(sys.argv) > 1 else "ecran")
