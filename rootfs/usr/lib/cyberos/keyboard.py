#!/usr/bin/python3
"""CyberOS Keyboard — clavier tactile façon iPad, avec Ctrl/Alt/Esc/Tab et flèches.

- sort tout seul quand une appli demande du texte (protocole input-method-v2)
- envoie de vraies touches (virtual-keyboard-v1) : marche partout, terminal compris
- appui long = accents / symboles ; double appui sur un modificateur = verrouillé
Signaux : USR1 montrer, USR2 cacher, WINCH basculer, HUP recharger les réglages
"""
import math
import os
import signal
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CYAN, DIM, GREEN, LINE, PINK, TEXT, load_settings, save_settings  # noqa: E402
import gi  # noqa: E402

gi.require_version("GtkLayerShell", "0.1")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango, PangoCairo  # noqa: E402

SHIFT, CTRL, ALT, SUPER, ALTGR = 1, 4, 8, 64, 128

# --- caractère -> (code evdev, modificateurs) -------------------------------------------------
CHARS = {}
for row, first in (("1234567890-=", 2), ("qwertyuiop[]", 16), ("asdfghjkl;'", 30), ("zxcvbnm,./", 44)):
    for i, c in enumerate(row):
        CHARS[c] = (first + i, 0)
for row, first in (("!@#$%^&*()_+", 2), ("QWERTYUIOP{}", 16), ('ASDFGHJKL:"', 30), ("ZXCVBNM<>?", 44)):
    for i, c in enumerate(row):
        CHARS[c] = (first + i, SHIFT)
CHARS.update({"`": (41, 0), "~": (41, SHIFT), "\\": (43, 0), "|": (43, SHIFT), " ": (57, 0)})
SPECIAL = {"esc": 1, "bksp": 14, "tab": 15, "enter": 28, "left": 105, "right": 106, "up": 103,
           "down": 108, "home": 102, "end": 107, "pgup": 104, "pgdn": 109, "del": 111,
           **{f"f{i}": 58 + i for i in range(1, 11)}, "f11": 87, "f12": 88}
MODS = {"shift": SHIFT, "ctrl": CTRL, "alt": ALT, "super": SUPER}

# Les accents vivent sur F13..F24 (inutilisées), 4 niveaux chacune.
EXTRA = ["éÉ«‹", "èÈ»›", "êÊ€¢", "ëË£¥", "àÀ§¶", "âÂ°º", "ùÙµ±", "ûÛ²³", "çÇœŒ", "îÎæÆ", "ïÏ…·", "ôÔüÜ"]
MORE = ["ñÑöÖ", "äÄß¿"]


def build_keymap():
    lines = []
    for i, chars in enumerate(EXTRA + MORE):
        name = f"<FK{13 + i}>" if i < 12 else ("<HNGL>", "<HJCV>")[i - 12]
        code = 183 + i if i < 12 else (122, 123)[i - 12]
        syms = ", ".join(f"U{ord(c):04X}" for c in chars)
        lines.append(f'  replace key {name} {{ type[Group1]="FOUR_LEVEL", symbols[Group1]=[ {syms} ] }};')
        for c, m in zip(chars, (0, SHIFT, ALTGR, SHIFT | ALTGR)):
            CHARS[c] = (code, m)
    return ('xkb_keymap {\n xkb_keycodes { include "evdev+aliases(qwerty)" };\n'
            ' xkb_types { include "complete" };\n xkb_compat { include "complete" };\n'
            ' xkb_symbols { include "pc+us+inet(evdev)+level3(ralt_switch)"\n' + "\n".join(lines) + "\n };\n};\n")


VARIANTS = {"e": "éèêë€", "a": "àâäæ", "u": "ùûü", "i": "îï", "o": "ôöœ", "c": "ç", "n": "ñ", "s": "ß§",
            "'": '"`', ",": ";<", ".": ":>…", "/": "\\|?", "-": "_~", "?": "¿!",
            "1": "!&", "2": "@é", "3": '#"', "4": "$'", "5": "%(", "6": "^-", "7": "&è", "8": "*_", "9": "(ç", "0": ")à"}

# --- dispositions : (touche, largeur) ---------------------------------------------------------
TOP = [("esc", 1.1), *[(c, 1) for c in "1234567890"], ("bksp", 1.5)]


def letters(kind):
    r1, r2, r3 = {
        "azerty": ("azertyuiop", "qsdfghjklm", "wxcvbn"),
        "qwerty": ("qwertyuiop", "asdfghjkl", "zxcvbnm"),
        "qwertz": ("qwertzuiop", "asdfghjkl", "yxcvbnm"),
    }[kind]
    tail = "',.-/" if len(r3) == 6 else ",.-/"
    mid = [(c, 1) for c in r2] if len(r2) == 10 else [(c, 1) for c in r2] + [("'", 1)]
    return [
        TOP,
        [("tab", 1.3), *[(c, 1) for c in r1], ("del", 1.3)],
        [("ctrl", 1.3), *mid, ("enter", 1.3)],
        [("shift", 1.3), *[(c, 1) for c in r3 + tail], ("up", 1)],
        [("sym", 1.3), ("alt", 1.1), ("lang", 1), ("é", 1), (" ", 4.2), ("|", 1),
         ("left", 1), ("down", 1), ("right", 1), ("hide", 1.1)],
    ]


SYMBOLS = [
    TOP,
    [("tab", 1.3), *[(c, 1) for c in "!@#$%^&*()"], ("del", 1.3)],
    [("ctrl", 1.3), *[(c, 1) for c in "[]{}<>=+-_"], ("enter", 1.3)],
    [("fn", 1.3), *[(c, 1) for c in "`~\\|/:;\"?"], ("home", 1), ("up", 1), ("end", 1)],
    [("abc", 1.3), ("alt", 1.1), *[(c, 1) for c in "éèàç€"], (" ", 2.2), ("left", 1), ("down", 1), ("right", 1), ("hide", 1.1)],
]
FN = [
    [("esc", 1), *[(f"f{i}", 1) for i in range(1, 13)]],
    [("tab", 1.2), *[(c, 1) for c in "éèêëàâùûçô"], ("bksp", 1.2)],
    [("ctrl", 1.2), *[(c, 1) for c in "ÉÈÀÇîïœæ«»"], ("enter", 1.2)],
    [("shift", 1.2), ("super", 1.2), *[(c, 1) for c in "€£§°µ…"], ("pgup", 1.2), ("up", 1), ("pgdn", 1.2)],
    [("abc", 1.3), ("alt", 1.1), ("sym", 1.1), ("del", 1), (" ", 4), ("left", 1), ("down", 1), ("right", 1), ("hide", 1.1)],
]
LABEL = {"esc": "ESC", "bksp": "⌫", "tab": "TAB", "ctrl": "CTRL", "alt": "ALT", "shift": "⇧", "enter": "⏎",
         "del": "SUPPR", "up": "↑", "down": "↓", "left": "←", "right": "→", "sym": "#+=", "abc": "ABC", "fn": "FN",
         "hide": "▼", "home": "⇤", "end": "⇥", "pgup": "PgUp", "pgdn": "PgDn", "super": "◆"}
REPEAT = {"bksp", "del", "left", "right", "up", "down", " ", "pgup", "pgdn"}


class Out:
    """Envoi des touches au compositeur."""

    def __init__(self, on_active):
        from proto.input_method_unstable_v2 import ZwpInputMethodManagerV2
        from proto.virtual_keyboard_unstable_v1 import ZwpVirtualKeyboardManagerV1
        from wl import Conn
        self.c = Conn(vk=(ZwpVirtualKeyboardManagerV1, 1), im=(ZwpInputMethodManagerV2, 1))
        self.vk = self.c.globals["vk"].create_virtual_keyboard(self.c.seat)
        data = build_keymap().encode() + b"\0"
        with tempfile.TemporaryFile() as f:
            f.write(data)
            f.flush()
            self.vk.keymap(1, f.fileno(), len(data))
            self.c.flush()
        self._next = None
        self.im = None
        if "im" in self.c.globals:
            self.im = self.c.globals["im"].get_input_method(self.c.seat)
            self.im.dispatcher["activate"] = lambda *_: setattr(self, "_next", True)
            self.im.dispatcher["deactivate"] = lambda *_: setattr(self, "_next", False)

            def done(*_):
                if self._next is not None:
                    v, self._next = self._next, None
                    GLib.idle_add(lambda: (on_active(v), False)[1])
            self.im.dispatcher["done"] = done
        self.c.attach()
        self.mods = 0

    def _t(self):
        return int(time.monotonic() * 1000) & 0xFFFFFFFF

    def key(self, code, mods, state):
        if state:
            self.vk.modifiers(mods, 0, 0, 0)
        self.vk.key(self._t(), code, state)
        if not state:
            self.vk.modifiers(0, 0, 0, 0)
        self.c.flush()

    def tap(self, code, mods=0):
        self.key(code, mods, 1)
        self.key(code, mods, 0)


LONG = 330      # appui long, en ms


class Press:
    __slots__ = ("key", "timer", "popup", "sel", "held", "done", "mods", "t0")

    def __init__(self, key):
        self.key, self.timer, self.popup, self.sel = key, 0, None, -1
        self.held, self.done, self.mods = None, False, 0


class Keyboard(Gtk.Window):
    def __init__(self):
        super().__init__()
        GLib.set_prgname("cyber-keyboard")
        self.set_app_paintable(True)
        self.conf = load_settings()
        self.layer = "abc"
        self.mod = {}               # nom -> 1 (une fois) | 2 (verrouillé)
        self.mod_t = {}
        self.press = {}
        self.keys = []
        self.visible = False
        self.hide_timer = 0
        self.wants = False
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "cyber-keyboard")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        for e in (GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT, GtkLayerShell.Edge.BOTTOM):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.TOUCH_MASK | Gdk.EventMask.BUTTON_PRESS_MASK |
                             Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.area.connect("draw", self.draw)
        self.area.connect("size-allocate", lambda *_: self.relayout())
        self.area.connect("touch-event", self.on_touch)
        self.area.connect("button-press-event", lambda _w, e: self.down("mouse", e.x, e.y) if e.button == 1 else True)
        self.area.connect("motion-notify-event", lambda _w, e: self.move("mouse", e.x, e.y))
        self.area.connect("button-release-event", lambda _w, e: self.up("mouse") if e.button == 1 else True)
        self.add(self.area)
        self.area.show()
        self.out = Out(self.on_active)

    # --- affichage ------------------------------------------------------------------------
    def popup_clavier(self, on):
        if self.hide_timer:
            GLib.source_remove(self.hide_timer)
            self.hide_timer = 0
        if on == self.visible:
            return
        self.visible = on
        if on:
            d = Gdk.Display.get_default()
            geo = (d.get_primary_monitor() or d.get_monitor(0)).get_geometry()
            h = 318 if geo.width > geo.height else 330
            self.area.set_size_request(-1, min(h, int(geo.height * 0.46)))
            GtkLayerShell.auto_exclusive_zone_enable(self)
            self.show()
        else:
            for k in list(self.press):
                self.cancel(k)
            self.mod.clear()
            self.layer = "abc"
            self.hide()

    def on_active(self, active):
        self.wants = active
        if not self.conf["kbd_auto"]:
            return
        if active:
            if not physical_keyboard():
                self.popup_clavier(True)
        elif not self.hide_timer and self.visible:
            # petit délai : on passe souvent d'un champ à l'autre
            self.hide_timer = GLib.timeout_add(350, self._late_hide, priority=GLib.PRIORITY_DEFAULT_IDLE)

    def _late_hide(self):
        self.hide_timer = 0
        if not self.wants:
            self.popup_clavier(False)
        return False

    def reload(self):
        self.conf = load_settings()
        self.relayout()

    def rows(self):
        return {"abc": letters(self.conf["layout"]), "sym": SYMBOLS, "fn": FN}[self.layer]

    def relayout(self):
        w, h = self.area.get_allocated_width(), self.area.get_allocated_height()
        rows, pad, gap = self.rows(), 6, 6
        weights = [0.84, 1, 1, 1, 1]
        rh = (h - 2 * pad - gap * (len(rows) - 1)) / sum(weights)
        y, self.keys = pad, []
        for r, wt in zip(rows, weights):
            unit = (w - 2 * pad - gap * (len(r) - 1)) / sum(k[1] for k in r)
            x = pad
            for name, kw in r:
                self.keys.append((name, x, y, unit * kw, rh * wt))
                x += unit * kw + gap
            y += rh * wt + gap
        self.area.queue_draw()

    def shifted(self, c):
        return c.upper() if self.mod.get("shift") and c.upper() in CHARS else c

    def draw(self, _w, cr):
        w, h = self.area.get_allocated_width(), self.area.get_allocated_height()
        cr.set_source_rgb(0.016, 0.024, 0.045)
        cr.paint()
        cr.set_source_rgba(*rgb(CYAN), 0.7)
        cr.rectangle(0, 0, w, 1)
        cr.fill()
        down = {p.key[0] for p in self.press.values() if not p.done}
        for k in self.keys:
            name, x, y, kw, kh = k
            special = len(name) > 1
            state = self.mod.get(name, 0)
            rrect(cr, x + .5, y + .5, kw - 1, kh - 1, 7)
            if name in down:
                cr.set_source_rgb(0.0, 0.42, 0.48)
            elif state == 2:
                cr.set_source_rgb(*rgb(PINK))
            elif state == 1:
                cr.set_source_rgb(0.0, 0.62, 0.68)
            elif special:
                cr.set_source_rgb(0.035, 0.06, 0.10)
            else:
                cr.set_source_rgb(0.06, 0.105, 0.17)
            cr.fill_preserve()
            cr.set_source_rgb(*rgb(CYAN if name in down or name == "enter" else LINE))
            cr.set_line_width(1)
            cr.stroke()
            if name == "lang":
                t, size, col = self.conf["layout"][:2].upper(), 13, GREEN
            elif name == " ":
                t, size, col = "C Y B E R", 11, DIM
            else:
                t = LABEL.get(name) or (name.upper() if special else self.shifted(name))
                size = 21 if len(t) == 1 else 13
                col = TEXT if not special or state else ("#9fd8e6")
            text(cr, t, x + kw / 2, y + kh / 2, size, col, bold=not special)
            if not special and name in VARIANTS and self.layer == "abc" and not name.isalpha():
                text(cr, VARIANTS[name][0], x + kw - 11, y + 11, 11, DIM)
        for p in self.press.values():
            if p.popup:
                self.draw_popup(cr, p)
        return False

    def popup_rects(self, p):
        _n, x, y, kw, kh = p.key
        n, w = len(p.popup), max(kw * 0.9, 58)
        total = n * w
        px = min(max(4, x + kw / 2 - w / 2), self.area.get_allocated_width() - total - 4)
        py = max(3, y - kh - 6) if y > 20 else y + kh + 6      # la bulle au-dessus du doigt
        return [(px + i * w, py, w, kh) for i in range(n)]

    def draw_popup(self, cr, p):
        rects = self.popup_rects(p)
        x, y, w, h = rects[0]
        rrect(cr, x - 3, y - 2, w * len(rects) + 6, h + 4, 9)
        cr.set_source_rgb(0.02, 0.10, 0.14)
        cr.fill_preserve()
        cr.set_source_rgb(*rgb(CYAN))
        cr.set_line_width(1.5)
        cr.stroke()
        for i, (x, y, w, h) in enumerate(rects):
            if i == p.sel:
                rrect(cr, x + 2, y + 2, w - 4, h - 4, 6)
                cr.set_source_rgb(*rgb(CYAN))
                cr.fill()
            text(cr, p.popup[i], x + w / 2, y + h / 2, 22, "#05070d" if i == p.sel else TEXT, bold=True)

    # --- toucher --------------------------------------------------------------------------
    def on_touch(self, _w, e):
        t, seq = e.touch.type, e.get_event_sequence()
        if t == Gdk.EventType.TOUCH_BEGIN:
            return self.down(seq, e.touch.x, e.touch.y, e.touch.time)
        if t == Gdk.EventType.TOUCH_UPDATE:
            return self.move(seq, e.touch.x, e.touch.y)
        if t == Gdk.EventType.TOUCH_END:
            return self.up(seq, e.touch.time)
        self.cancel(seq)
        return True

    def hit(self, x, y):
        best, dist = None, 14 ** 2
        for k in self.keys:
            dx = max(k[1] - x, 0, x - k[1] - k[3])
            dy = max(k[2] - y, 0, y - k[2] - k[4])
            if dx * dx + dy * dy < dist:
                best, dist = k, dx * dx + dy * dy
        return best

    def modmask(self):
        return sum(MODS[m] for m in self.mod)

    def after_key(self):
        for m in [m for m, v in self.mod.items() if v == 1]:
            del self.mod[m]
        self.area.queue_draw()

    def send_char(self, c):
        c = self.shifted(c)
        code, m = CHARS[c]
        extra = self.modmask()
        if not c.isalpha():
            extra &= ~SHIFT
        self.out.tap(code, m | extra)
        self.after_key()

    def down(self, seq, x, y, t=0):
        k = self.hit(x, y)
        if not k:
            return True
        # frappe rapide : le doigt précédent est validé dès que le suivant se pose
        for other, q in list(self.press.items()):
            if not q.done and not q.held and not q.popup:
                self.commit(q)
        p = self.press[seq] = Press(k)
        p.t0 = t
        n = k[0]
        if n in MODS:
            now = time.monotonic()
            if self.mod.get(n) == 1 and now - self.mod_t.get(n, 0) < 0.4:
                self.mod[n] = 2
            elif n in self.mod:
                del self.mod[n]
            else:
                self.mod[n] = 1
            self.mod_t[n] = now
            p.done = True
        elif n in REPEAT:
            code = SPECIAL.get(n) or CHARS[n][0]
            p.held, p.mods = code, self.modmask()
            self.out.key(code, p.mods, 1)      # l'appli gère elle-même la répétition
        elif n in VARIANTS:
            p.timer = GLib.timeout_add(LONG, self.long_press, p)
        self.area.queue_draw()
        return True

    def long_press(self, p):
        p.timer = 0
        if not p.done:
            v = VARIANTS[p.key[0]]
            p.popup = "".join(self.shifted(c) for c in v)
            p.sel = 0
            self.area.queue_draw()
        return False

    def move(self, seq, x, y):
        p = self.press.get(seq)
        if p and p.popup:
            r = self.popup_rects(p)
            sel = min(max(int((x - r[0][0]) // r[0][2]), 0), len(r) - 1)
            if sel != p.sel:
                p.sel = sel
                self.area.queue_draw()
        return True

    def up(self, seq, t=0):
        p = self.press.pop(seq, None)
        if p:
            if p.popup and p.t0 and t - p.t0 < LONG:
                p.popup = None      # deck ralenti : la bulle est sortie, mais le doigt n'est pas resté
            self.commit(p)
        self.area.queue_draw()
        return True

    def cancel(self, seq):
        p = self.press.pop(seq, None)
        if p:
            if p.timer:
                GLib.source_remove(p.timer)
            if p.held:
                self.out.key(p.held, p.mods, 0)
        self.area.queue_draw()

    def commit(self, p):
        if p.timer:
            GLib.source_remove(p.timer)
            p.timer = 0
        if p.held:
            self.out.key(p.held, p.mods, 0)
            p.held = None
            p.done = True
            return self.after_key()
        if p.done:
            return None
        p.done = True
        n = p.key[0]
        if p.popup:
            c = p.popup[p.sel]
            self.out.tap(*CHARS[c])
            p.popup = None
            return self.after_key()
        if n in ("abc", "sym", "fn"):
            self.layer = n
            self.relayout()
        elif n == "lang":
            order = ["azerty", "qwerty", "qwertz"]
            nxt = order[(order.index(self.conf["layout"]) + 1) % 3]
            self.conf = save_settings(layout=nxt)
            self.relayout()
        elif n == "hide":
            GLib.idle_add(lambda: (self.popup_clavier(False), False)[1])
        elif n in SPECIAL:
            self.out.tap(SPECIAL[n], self.modmask())
            self.after_key()
        else:
            self.send_char(n)
        return None


def physical_keyboard():
    """Vrai clavier USB/Bluetooth branché ? Alors on laisse l'écran libre."""
    try:
        for blk in open("/proc/bus/input/devices").read().split("\n\n"):
            if "kbd" in blk and any(l.startswith("B: EV=1200") for l in blk.splitlines()):
                if "virtual" not in blk.lower():
                    return True
    except OSError:
        pass
    return False


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    for cx, cy, a in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        cr.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
    cr.close_path()


def text(cr, s, cx, cy, size, color, bold=False):
    lay = PangoCairo.create_layout(cr)
    f = Pango.FontDescription("JetBrains Mono")
    f.set_absolute_size(size * Pango.SCALE)
    if bold:
        f.set_weight(Pango.Weight.SEMIBOLD)
    lay.set_font_description(f)
    lay.set_text(s, -1)
    w, h = lay.get_pixel_size()
    cr.set_source_rgb(*rgb(color))
    cr.move_to(cx - w / 2, cy - h / 2)
    PangoCairo.show_layout(cr, lay)


def main():
    k = Keyboard()

    # Priorité basse obligatoire : afficher la fenêtre avant que GDK ait fini sa lecture Wayland
    # bloque tout (gtk-layer-shell fait un aller-retour pendant qu'une lecture est en attente).
    def on(sig, fn):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT_IDLE, sig, lambda *_: (fn(), True)[1])
    on(signal.SIGUSR1, lambda: k.popup_clavier(True))
    on(signal.SIGUSR2, lambda: k.popup_clavier(False))
    signal.signal(signal.SIGWINCH, lambda *_: GLib.idle_add(lambda: (k.popup_clavier(not k.visible), False)[1]))
    on(signal.SIGHUP, k.reload)
    if "--show" in sys.argv:
        k.popup_clavier(True)
    Gtk.main()


if __name__ == "__main__":
    main()
