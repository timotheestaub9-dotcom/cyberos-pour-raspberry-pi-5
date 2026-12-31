#!/usr/bin/python3
"""Cyber Zero — la fenêtre : écran à pixels, croix, OK et RETOUR, au doigt ou au clavier."""
import math
import os
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
import cairo  # noqa: E402
from zero import accueil, jeux  # noqa: E402
from zero.core import H, W  # noqa: E402

LONG, REPETE, VITE = 500, 350, 110       # ms
APRES = GLib.PRIORITY_HIGH_IDLE + 30    # après les doigts et l'affichage : un relâchement en retard n'est jamais pris pour un appui long
CLES = {"Up": "haut", "Down": "bas", "Left": "gauche", "Right": "droite", "KP_Up": "haut", "KP_Down": "bas", "KP_Left": "gauche",
        "KP_Right": "droite", "Escape": "retour", "Return": "ok", "KP_Enter": "ok", "space": "ok", "BackSpace": "retour"}


class Zero(Gtk.Window):
    def __init__(self):
        GLib.set_prgname("cyber-zero")
        super().__init__(title="Zero")
        apply_theme()
        self.set_default_size(1280, 740)
        self.set_decorated(False)
        self.a, self.b = accueil.demarre()
        self.a.apres = GLib.idle_add
        self.doigts, self.touches, self.t0, self.vue = {}, {}, time.monotonic(), None
        self.d = Gtk.DrawingArea(can_focus=True)
        E = Gdk.EventMask
        self.d.add_events(E.BUTTON_PRESS_MASK | E.BUTTON_RELEASE_MASK | E.BUTTON1_MOTION_MASK | E.TOUCH_MASK)
        self.d.connect("draw", self.dessine)
        self.d.connect("touch-event", self.doigt)
        self.d.connect("button-press-event", lambda _w, e: e.type == Gdk.EventType.BUTTON_PRESS and self.pose("souris", e.x, e.y))
        self.d.connect("button-release-event", lambda _w, e: self.leve("souris"))
        self.d.connect("motion-notify-event", lambda _w, e: self.bouge("souris", e.x, e.y))
        self.connect("key-press-event", self.clavier)
        self.connect("key-release-event", lambda _w, e: self.fin(e.hardware_keycode) or True)
        self.connect("focus-out-event", lambda *_: self.pause())
        self.connect("destroy", self.quitte)
        self.add(self.d)
        GLib.timeout_add(33, self.tic, priority=GLib.PRIORITY_HIGH_IDLE + 10)

    def quitte(self, *_):
        self.a.accueil()                 # ferme la page en cours : le matériel est rendu, les sorties GPIO sont éteintes
        Gtk.main_quit()
        return False

    # --- touches ------------------------------------------------------------------------
    def debut(self, qui, k):
        """Une touche s'enfonce (doigt, souris ou clavier)."""
        if qui in self.touches:
            return
        p = self.a.page
        info = self.touches[qui] = {"k": k, "page": p, "t": 0, "fait": False}
        self.a.tenues.add(k)
        if k in ("ok", "retour"):
            if p.jeu:
                self.a.touche(k)
                info["fait"] = True
            info["t"] = GLib.timeout_add(LONG, self.longue, info, priority=APRES)
        else:
            self.a.touche(k)
            info["t"] = GLib.timeout_add(REPETE, self.repete, info, True, priority=APRES)
        self.d.queue_draw()

    def longue(self, info):
        info["t"], info["fait"] = 0, True
        if self.a.page is info["page"]:
            self.a.long(info["k"])
        return False

    def repete(self, info, premiere):
        if self.a.page is info["page"]:
            self.a.touche(info["k"])
        if premiere:
            info["t"] = GLib.timeout_add(VITE, self.repete, info, False, priority=APRES)
        return not premiere

    def fin(self, qui):
        info = self.touches.pop(qui, None)
        if not info:
            return
        if info["t"]:
            GLib.source_remove(info["t"])
        if not any(i["k"] == info["k"] for i in self.touches.values()):
            self.a.tenues.discard(info["k"])
        if self.a.page is info["page"]:
            if not info["fait"] and info["k"] in ("ok", "retour"):
                self.a.touche(info["k"])
            else:
                self.a.page.relache(info["k"])
        self.a.sale = True
        self.d.queue_draw()

    def pause(self):
        """La fenêtre passe derrière : on relâche tout, le jeu se met en pause."""
        for i in self.touches.values():
            if i["t"]:
                GLib.source_remove(i["t"])
        self.touches, self.doigts = {}, {}
        self.a.tenues.clear()
        p = self.a.page
        if isinstance(p, jeux.Jeu) and not p.fini:
            p.pause = self.a.sale = True
        return False

    def clavier(self, _w, e):
        nom, c = Gdk.keyval_name(e.keyval) or "", chr(Gdk.keyval_to_unicode(e.keyval) or 0)
        if e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK):
            return False
        if self.a.page.clavier and nom in ("Return", "KP_Enter", "BackSpace"):
            self.a.tape("\b" if nom == "BackSpace" else "\r")
        elif nom in CLES and not (nom == "space" and self.a.page.clavier):
            self.debut(e.hardware_keycode, CLES[nom])
        elif c.isprintable():
            self.a.tape(c)
        return True

    # --- doigts -------------------------------------------------------------------------
    def doigt(self, _w, e):
        t, s = e.type, e.get_event_sequence()
        i = str(hash(s))
        if t == Gdk.EventType.TOUCH_BEGIN:
            self.pose(i, e.touch.x, e.touch.y)
        elif t == Gdk.EventType.TOUCH_UPDATE:
            self.bouge(i, e.touch.x, e.touch.y)
        else:
            self.leve(i)
        return True

    def geo(self):
        """Place de l'écran et des touches : (échelle, x, y), {touche: (cx, cy, demi-largeur, demi-hauteur)}."""
        w, h = self.d.get_allocated_width(), self.d.get_allocated_height()
        if w > h:
            k = max(2, min((w - 340) // W, (h - 60) // H))
            libre = w - k * W - 42                                   # 24 à gauche de l'écran, 14 de cadre, 4 au bord
            r = max(20, min(68, int(libre / 6), int((h - 20) / 7.4)))
            x, y, cx = 24, (h - k * H) // 2, w - 4 - libre // 2
            if self.b.r["gaucher"]:
                x, cx = w - k * W - 24, 4 + libre // 2
            cy = h // 2 - int(r * .68)
        else:
            k = max(2, min((w - 40) // W, (h - 420) // H))
            r = max(20, min(80, int(w / 6.2), int((h - k * H - 110) / 7.4)))
            x, y, cx, cy = (w - k * W) // 2, 40, w // 2, k * H + 74 + r * 3
        p = 2 * r * .98
        return (k, x, y), {"haut": (cx, cy - p, r * .95, r), "bas": (cx, cy + p, r * .95, r), "gauche": (cx - p, cy, r, r * .95),
                           "droite": (cx + p, cy, r, r * .95), "ok": (cx, cy, r * .92, r * .92), "retour": (cx, cy + p + r * 1.75, r * 1.7, r * .6)}

    def pose(self, i, x, y):
        (k, x0, y0), pad = self.geo()
        for nom, (cx, cy, a, b) in pad.items():
            if abs(x - cx) <= a + 5 and abs(y - cy) <= b + 5:
                self.debut("d" + i, nom)
                self.doigts[i] = None
                return True
        px, py = int((x - x0) // k), int((y - y0) // k)
        if 0 <= px < W and 0 <= py < H:
            self.doigts[i] = {"x": px, "y": py, "page": self.a.page, "glisse": False, "x1": px, "y1": py}
            if self.a.page.direct:
                self.a.toucher(px, py)
        return True

    def bouge(self, i, x, y):
        d = self.doigts.get(i)
        if not d or d["page"] is not self.a.page:
            return True
        (k, x0, y0), _pad = self.geo()
        px, py, p = int((x - x0) // k), int((y - y0) // k), d["page"]
        if hasattr(p, "glisse"):
            p.glisse(d["x1"], d["y1"], px, py)
            d["x1"], d["y1"], self.a.sale = px, py, True
            return True
        dx, dy = px - d["x"], py - d["y"]
        pas = 9 if p.jeu else 12
        if not p.direct and max(abs(dx), abs(dy)) >= pas:              # glisser : flèches (dans une liste, le texte suit le doigt)
            if abs(dx) > abs(dy):
                self.a.touche("droite" if dx > 0 else "gauche") if p.jeu else None
            else:
                self.a.touche(("bas" if dy > 0 else "haut") if p.jeu else ("haut" if dy > 0 else "bas"))
            d["x"], d["y"], d["glisse"] = px, py, True
        return True

    def leve(self, i):
        d = self.doigts.pop(i, None)
        if d and not d["glisse"] and not d["page"].direct and d["page"] is self.a.page:
            self.a.toucher(d["x"], d["y"])
        self.fin("d" + i)
        return True

    # --- image --------------------------------------------------------------------------
    def tic(self):
        t, p = time.monotonic(), self.a.page
        if p.ips and t - self.t0 >= .97 / p.ips:
            if self.is_active() or not isinstance(p, (accueil.Bureau, accueil.Verrou, jeux.Jeu)):
                self.a.tic(min(.3, t - self.t0))
            self.t0 = t
        elif not p.ips:
            self.t0 = t
        if self.a.sale:
            self.a.rends()
            (k, x, y), _pad = self.geo()
            avant, self.vue = self.vue, (k, x, y, self.b.r["couleur"])
            if avant == self.vue:
                self.d.queue_draw_area(x, y, k * W, k * H)       # l'écran seul : le reste n'a pas bougé
            else:
                self.d.queue_draw()
        return True

    def dessine(self, w, cr):
        (k, x, y), pad = self.geo()
        c = Gdk.RGBA()
        c.parse(self.b.r["couleur"] or accueil.COULEURS[0][1])
        rgb = (c.red, c.green, c.blue)
        cr.set_source_rgb(.031, .043, .067)
        cr.paint()

        def rond(cx, cy, a, b, r):
            cr.new_sub_path()
            for sx, sy, q in ((1, -1, -1), (1, 1, 0), (-1, 1, 1), (-1, -1, 2)):
                cr.arc(cx + sx * (a - r), cy + sy * (b - r), r, q * math.pi / 2, (q + 1) * math.pi / 2)
            cr.close_path()
        # l'écran et son cadre
        rond(x + k * W / 2, y + k * H / 2, k * W / 2 + 14, k * H / 2 + 14, 16)
        cr.set_source_rgb(.004, .008, .016)
        cr.fill_preserve()
        cr.set_source_rgba(*rgb, .55)
        cr.set_line_width(2)
        cr.stroke()
        s = cairo.ImageSurface(cairo.FORMAT_A8, W, H)
        b, n = s.get_data(), s.get_stride()
        for j in range(H):
            b[j * n:j * n + W] = self.a.t.p[j * W:(j + 1) * W].translate(ENCRE)
        s.mark_dirty()
        cr.rectangle(x, y, k * W, k * H)
        cr.set_source_rgb(*rgb)
        cr.fill()
        cr.save()
        cr.translate(x, y)
        cr.scale(k, k)
        cr.set_source_rgb(.05, .03, .02)
        m = cairo.SurfacePattern(s)
        m.set_filter(cairo.FILTER_NEAREST)
        cr.mask(m)
        cr.restore()
        # les touches
        bas = {i["k"] for i in self.touches.values()}
        for nom, (cx, cy, a, h) in pad.items():
            on = nom in bas
            rond(cx, cy, a - 4, h - 4, h - 5 if nom == "ok" else 16)
            cr.set_source_rgba(*rgb, .95 if on else .16 if nom == "ok" else .08)
            cr.fill_preserve()
            cr.set_source_rgba(*rgb, 1 if on else .7)
            cr.stroke()
            cr.set_source_rgb(*((.03, .04, .06) if on else rgb))
            if nom in ("ok", "retour"):
                cr.select_font_face("JetBrains Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(h * (.6 if nom == "ok" else .62))
                t = "OK" if nom == "ok" else "RETOUR"
                e = cr.text_extents(t)
                cr.move_to(cx - e.width / 2 - e.x_bearing, cy + e.height / 2)
                cr.show_text(t)
            else:
                ang, r = {"droite": 0, "bas": 1, "gauche": 2, "haut": 3}[nom] * math.pi / 2, h * .3
                for q, v in enumerate((0, 2.3, -2.3)):
                    (cr.line_to if q else cr.move_to)(cx + r * math.cos(ang + v), cy + r * math.sin(ang + v))
                cr.close_path()
                cr.fill()
        return False


ENCRE = bytes((0, 255)) + bytes(254)

if __name__ == "__main__":
    z = Zero()
    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, lambda: z.destroy() or False)
    z.show_all()
    z.d.grab_focus()
    Gtk.main()
