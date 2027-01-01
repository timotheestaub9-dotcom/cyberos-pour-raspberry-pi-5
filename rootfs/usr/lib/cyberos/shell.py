#!/usr/bin/python3
"""CyberOS Shell — barre du haut + écran d'accueil."""
import datetime as dt
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
import commands_db  # noqa: E402
import sysinfo  # noqa: E402
import gi  # noqa: E402

gi.require_version("GtkLayerShell", "0.1")
from gi.repository import GtkLayerShell as LS  # noqa: E402
from proto.wlr_foreign_toplevel_management_unstable_v1 import ZwlrForeignToplevelManagerV1  # noqa: E402
from survie import commande as alerte  # noqa: E402
from wl import Conn  # noqa: E402

BROWSER = ["cyber-browser"]
# id, nom, sous-titre, icône, commande, app_id attendu (None = toujours une nouvelle fenêtre)
APPS = [
    ("term", "TERMINAL", "bash + 40 commandes", "terminal", ["foot", "--app-id=cyber-term"], "cyber-term"),
    ("claude", "CLAUDE", "claude.ai, ton compte", "claude", ["cyber-browser", "--claude"], "chrome-claude.ai"),
    ("web", "NAVIGATEUR", "Chromium", "web", BROWSER, ("chromium", "google-chrome")),
    ("code", "CLAUDE CODE", "l'agent, en terminal", "code", ["foot", "--app-id=cyber-code", "-e", "cyber", "code"], "cyber-code"),
    ("net", "RÉSEAU", "Wi-Fi, Ethernet, partage", "network", ["cyber-net"], "cyber-net"),
    ("bt", "BLUETOOTH", "clavier, casque, manette", "bluetooth", ["cyber-net", "bluetooth"], "cyber-net"),
    ("deck", "COMMANDES", "un doigt, une commande", "deck", ["cyber-deck"], "cyber-deck"),
    ("sys", "MONITEUR", "CPU, RAM, process", "monitor", ["foot", "--app-id=cyber-sys", "-e", "btop"], "cyber-sys"),
    ("files", "FICHIERS", "tes documents", "files", ["env", "GTK_THEME=Adwaita:dark", "pcmanfm"], "pcmanfm"),
    ("phone", "TÉLÉPHONE", "appelle avec ta box", "phone", ["cyber-phone"], "cyber-phone"),
    ("set", "RÉGLAGES", "écran, clavier, son", "settings", ["cyber-settings"], "cyber-settings"),
    ("alerte", "ALERTE", "survie, Wi-Fi sans box", "alerte", ["cyber-alerte"], "cyber-alerte"),
]
CHIPS = ["ip-publique", "scan-lan", "speedtest", "meteo", "matrix"]
SHORT = {"cyber-term": "TERMINAL", "cyber-net": "RÉSEAU", "cyber-deck": "COMMANDES", "cyber-settings": "RÉGLAGES", "cyber-phone": "TÉLÉPHONE", "cyber-alerte": "ALERTE",
         "cyber-code": "CLAUDE CODE", "cyber-sys": "MONITEUR", "chromium": "WEB", "google-chrome": "WEB", "pcmanfm": "FICHIERS"}


def short(win):
    a = win["app"].lower()
    if a.startswith("chrome-claude"):
        return "CLAUDE"
    return SHORT.get(a) or SHORT.get(a.split("-browser")[0]) or (win["title"] or a or "?")[:16].upper()


class Windows:
    """Liste des fenêtres ouvertes, via wlr-foreign-toplevel."""

    def __init__(self, changed):
        self.changed, self.list, self._idle = changed, [], 0
        self.c = Conn(tl=(ZwlrForeignToplevelManagerV1, 3))
        self.c.globals["tl"].dispatcher["toplevel"] = self._new
        self.c.attach()

    def _new(self, _m, h):
        w = {"h": h, "title": "", "app": "", "active": False, "min": False}
        self.list.append(w)
        h.dispatcher["title"] = lambda _h, t: w.update(title=t)
        h.dispatcher["app_id"] = lambda _h, a: w.update(app=a)

        def state(_h, arr):
            st = list(memoryview(bytes(arr)).cast("I")) if isinstance(arr, (bytes, bytearray)) else list(arr)
            w.update(active=2 in st, min=1 in st)
        h.dispatcher["state"] = state
        h.dispatcher["done"] = lambda _h: self._poke()
        h.dispatcher["closed"] = lambda _h: self._closed(w)

    def _closed(self, w):
        if w in self.list:
            self.list.remove(w)
        w["h"].destroy()
        self._poke()

    def _poke(self):
        if not self._idle:
            self._idle = GLib.idle_add(self._emit)

    def _emit(self):
        self._idle = 0
        self.changed()
        return False

    def activate(self, w):
        w["h"].unset_minimized()
        w["h"].activate(self.c.seat)
        self.c.flush()

    def close(self, w):
        w["h"].close()
        self.c.flush()

    def home(self):
        for w in self.list:
            w["h"].set_minimized()
        self.c.flush()

    def find(self, app):
        ids = (app,) if isinstance(app, str) else app
        hits = [w for w in self.list if w["app"].lower().startswith(ids)]
        return hits[-1] if hits else None


def layer(win, name, lay, edges, exclusive=False, mode=LS.KeyboardMode.NONE):
    LS.init_for_window(win)
    LS.set_namespace(win, name)
    LS.set_layer(win, lay)
    for e in edges:
        LS.set_anchor(win, e, True)
    LS.set_keyboard_mode(win, mode)
    if exclusive:
        LS.auto_exclusive_zone_enable(win)


T, B, L, R = LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT


class Graph(Gtk.DrawingArea):
    """Courbe CPU, 60 dernières mesures."""

    def __init__(self):
        super().__init__()
        self.v = [0.0] * 60
        self.set_size_request(-1, 64)
        self.connect("draw", self.draw)

    def push(self, x):
        self.v = self.v[1:] + [x]
        self.queue_draw()

    def draw(self, _w, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        cr.set_line_width(1)
        cr.set_source_rgba(0.09, 0.20, 0.29, 1)
        for i in range(5):
            y = int(i * (h - 1) / 4) + .5
            cr.move_to(0, y)
            cr.line_to(w, y)
        cr.stroke()
        pts = [(i * w / 59, h - 1 - v / 100 * (h - 3)) for i, v in enumerate(self.v)]
        cr.move_to(0, h)
        for p in pts:
            cr.line_to(*p)
        cr.line_to(w, h)
        cr.close_path()
        cr.set_source_rgba(0, .94, 1, .16)
        cr.fill()
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        cr.set_source_rgb(0, .94, 1)
        cr.set_line_width(2)
        cr.stroke()
        return False


class Shell:
    def __init__(self):
        apply_theme()
        self.wins = None
        self.net = {}
        self.cpu, self.rates = sysinfo.Cpu(), sysinfo.Rates()
        self.launching = {}
        self.sos = 0
        if alerte.eco_active() and alerte.statut() is None:       # le courant a coupé pendant l'économie : l'écran redevient normal
            bg(lambda: alerte.eco(False))
        self.build_home()
        self.build_bar()
        self.wins = Windows(self.refresh_tabs)
        self.tick()
        GLib.timeout_add(2000, self.tick)
        self.net_poll()
        GLib.timeout_add_seconds(8, self.net_poll)
        self.portal_seen = False
        Gdk.Screen.get_default().connect("size-changed", lambda *_: GLib.timeout_add(300, self.rebuild_home))

    # --- barre --------------------------------------------------------------------------
    def build_bar(self):
        w = self.bar = cls(Gtk.Window(), "clear")
        layer(w, "cyber-bar", LS.Layer.TOP, (T, L, R), exclusive=True)
        root = cls(box(False, 0), "bar")
        home = button("", self.wins_home, icon="home")
        home.get_child().add(label("CYBEROS", "brand"))
        root.pack_start(home, False, False, 0)
        self.tabs = box(False, 0)
        sc = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER, hscrollbar_policy=Gtk.PolicyType.EXTERNAL)
        sc.add(self.tabs)
        root.pack_start(sc, True, True, 0)
        self.alab = Gtk.Label()
        self.abtn = Gtk.Button()
        self.abtn.set_can_focus(False)
        self.abtn.add(self.alab)
        self.alab.show()
        self.abtn.connect("clicked", lambda *_: self.launch("alerte"))
        self.abtn.set_no_show_all(True)
        root.pack_start(self.abtn, False, False, 0)
        self.clock = Gtk.Label()
        self.netlab = Gtk.Label()
        self.templab = Gtk.Label()
        for lab, cmd in ((self.templab, "sys"), (self.netlab, "net")):
            b = Gtk.Button()
            b.set_can_focus(False)
            b.add(lab)
            b.connect("clicked", lambda _b, c=cmd: self.net_click() if c == "net" else self.launch(c))
            root.pack_start(b, False, False, 0)
        root.pack_start(button("", lambda: kbd("toggle"), icon="keyboard"), False, False, 0)
        root.pack_start(self.clock, False, False, 8)
        root.pack_start(button("", self.power_menu, icon="power"), False, False, 0)
        w.add(root)
        w.show_all()

    def wins_home(self):
        kbd("hide")
        self.wins.home()

    def refresh_tabs(self):
        for c in self.tabs.get_children():
            c.destroy()
        for w in self.wins.list:
            on = "on" if w["active"] and not w["min"] else "off"
            self.tabs.add(button(short(w), lambda w=w: self.wins.activate(w), "tab", on))
            self.tabs.add(button("✕", lambda w=w: self.wins.close(w), "x", on))
        self.tabs.show_all()

    def alerte_poll(self):
        """Mode alerte allumé : rappel dans la barre. Nouveau SOS : on rallume l'écran et on montre le message."""
        e = alerte.statut()
        self.abtn.set_visible(e is not None)
        n = e["sos"] if e else 0
        if e:
            self.alab.set_markup(f'<span foreground="{PINK}"><b>▲ {f"{n} SOS" if n else "ALERTE"}</b></span>')
        if n > self.sos:
            spawn(["wlopm", "--on", "*"])
            self.launch("alerte")
        self.sos = n

    def tick(self):
        self.alerte_poll()
        now = dt.datetime.now()
        self.clock.set_markup(f'<b>{now:%H:%M}</b>')
        cpu, t, (mu, mt) = self.cpu.percent(), sysinfo.temp(), sysinfo.mem()
        if t is not None:
            col = PINK if t > 80 else YELLOW if t > 70 else DIM
            self.templab.set_markup(f'<span foreground="{col}">{t:.0f}°C</span>')
        else:
            self.templab.set_markup(f'<span foreground="{DIM}">{cpu:.0f}%</span>')
        self.graph.push(cpu)
        jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
        mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
                "novembre", "décembre"]
        self.big.set_text(f"{now:%H:%M}")
        self.date.set_text(f"{jours[now.weekday()]} {now.day} {mois[now.month - 1]} {now.year}")
        du, dtot = sysinfo.disk()
        dn, up = self.rates.get(self.net.get("dev") or "eth0")
        vals = {
            "CPU": f"{cpu:.0f} %" + (f"  {t:.0f} °C" if t is not None else ""),
            "RAM": f"{mu:.1f} / {mt:.1f} Go",
            "DISQUE": f"{du:.0f} / {dtot:.0f} Go",
            "RÉSEAU": self.net_text(),
            "IP": self.net.get("ip") or "—",
            "DÉBIT": f"↓ {sysinfo.human(dn)}  ↑ {sysinfo.human(up)}",
            "ALLUMÉ": sysinfo.uptime(),
        }
        for k, v in vals.items():
            self.stats[k].set_text(v)
        return True

    def net_text(self):
        n = self.net
        if not n:
            return "…"
        if n["state"] == "portal":
            return "portail à ouvrir"
        parts = (["Ethernet"] if n["eth"] else []) + ([n["wifi"]] if n["wifi"] else []) + (["Wi-Fi du deck"] if n["hotspot"] else [])
        return " + ".join(parts) or "hors ligne"

    def net_poll(self):
        def done(n):
            if isinstance(n, Exception):
                return
            self.net = n
            col = {"full": GREEN, "portal": YELLOW, "limited": YELLOW}.get(n["state"], PINK)
            if n["state"] == "unknown" and n["ip"]:
                col = GREEN
            txt = "PORTAIL" if n["state"] == "portal" else "ETH" if n["eth"] else (
                f"WIFI {n['signal']}%" if n["wifi"] else "HOTSPOT" if n["hotspot"] else "HORS LIGNE")
            self.netlab.set_markup(f'<span foreground="{col}">● {txt}</span>')
            if n["state"] == "portal" and not self.portal_seen:
                self.portal_seen = True
                spawn(["cyber-browser", "--portal"])
            elif n["state"] == "full":
                self.portal_seen = False
        bg(sysinfo.network, done)
        return True

    def net_click(self):
        if self.net.get("state") == "portal":
            spawn(["cyber-browser", "--portal"])
        else:
            self.launch("net")

    # --- accueil ------------------------------------------------------------------------
    def build_home(self):
        w = self.home = cls(Gtk.Window(), "clear")
        layer(w, "cyber-home", LS.Layer.BOTTOM, (T, B, L, R))
        self.fill_home()
        w.show_all()

    def rebuild_home(self):
        ch = self.home.get_child()
        if ch:
            ch.destroy()
        self.fill_home()
        self.home.show_all()
        self.tick()
        return False

    def fill_home(self):
        d = Gdk.Display.get_default()
        geo = (d.get_primary_monitor() or d.get_monitor(0)).get_geometry()
        wide = geo.width > geo.height
        self.big, self.date = label("--:--", "clock"), label("", "dim")
        self.graph, self.stats = Graph(), {}
        left = cls(box(True, 8), "glass")
        left.add(self.big)
        left.add(self.date)
        left.pack_start(self.graph, True, True, 10)
        for k in ("CPU", "RAM", "DISQUE", "RÉSEAU", "IP", "DÉBIT", "ALLUMÉ"):
            v = label("…", x=1.0)
            v.set_ellipsize(3)
            r = box(False, 8, label(k, "dim"))
            r.pack_end(v, True, True, 0)
            self.stats[k] = v
            left.pack_start(r, False, False, 3)
        grid = Gtk.Grid(row_spacing=12, column_spacing=12, column_homogeneous=True, row_homogeneous=True)
        cols = 4 if wide else 3
        # première rangée : les grosses tuiles
        for i, a in enumerate(APPS):
            grid.attach(self.tile(a, i < cols), i % cols, i // cols, 1, 1)
        chips = box(False, 10)
        for cid in CHIPS:
            c = commands_db.get(cid)
            if c:
                chips.pack_start(button("› " + c.name, lambda i=cid: spawn(["cyber-run", i]), "chip"), wide, wide, 0)
        right = box(True, 14)
        right.pack_start(grid, True, True, 0)
        if wide:
            right.pack_start(chips, False, False, 0)
        root = box(wide is False, 16, margin=18)
        if wide:
            left.set_size_request(330, -1)
        root.pack_start(left, False, False, 0)
        root.pack_start(right, True, True, 0)
        self.home.add(root)

    def tile(self, app, big=False):
        ident, name, sub, icon, _cmd, _app = app
        b = Gtk.Button()
        b.set_can_focus(False)
        inner = box(True, 6, valign_c(image(icon, 52 if big else 38)), label(name, "name", x=0.5))
        s = label(sub, "dim", x=0.5)
        s.set_ellipsize(3)
        inner.add(s)
        inner.set_valign(Gtk.Align.CENTER)
        b.add(inner)
        b.connect("clicked", lambda *_: self.launch(ident))
        return cls(b, "tile")

    def launch(self, ident):
        app = next(a for a in APPS if a[0] == ident)
        w = self.wins.find(app[5]) if app[5] else None
        if w and ident != "bt":
            return self.wins.activate(w)
        # évite le double lancement si on tape deux fois pendant l'ouverture
        if time.monotonic() - self.launching.get(ident, 0) < 3:
            return None
        self.launching[ident] = time.monotonic()
        return spawn(app[4])

    # --- menu alimentation --------------------------------------------------------------
    def power_menu(self):
        w = cls(Gtk.Window(), "clear")
        layer(w, "cyber-power", LS.Layer.OVERLAY, (T, B, L, R))
        LS.set_exclusive_zone(w, -1)
        shade = Gtk.EventBox()
        shade.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(0.01, 0.02, 0.04, 0.86))
        shade.connect("button-release-event", lambda *_: w.destroy())

        def act(cmd):
            w.destroy()
            spawn(cmd)
        row = box(False, 18,
                  button("Éteindre", lambda: act(["systemctl", "poweroff"]), "danger", icon="power"),
                  button("Redémarrer", lambda: act(["systemctl", "reboot"]), icon="reload"),
                  button("Écran off", lambda: act(["cyber-screen", "off"]), icon="moon"),
                  button("Annuler", w.destroy))
        for c in row.get_children():
            c.set_size_request(180, 84)
        row.set_halign(Gtk.Align.CENTER)
        row.set_valign(Gtk.Align.CENTER)
        shade.add(row)
        w.add(shade)
        w.show_all()


def valign_c(w):
    w.set_halign(Gtk.Align.CENTER)
    return w


if __name__ == "__main__":
    GLib.set_prgname("cyber-shell")
    Shell()
    if not load_settings()["welcomed"]:
        spawn(["cyber-settings", "bienvenue"])
    Gtk.main()
