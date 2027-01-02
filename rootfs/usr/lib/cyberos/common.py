"""CyberOS — thème, réglages et petites fonctions partagées."""
import json
import os
import subprocess
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

LIB = Path(__file__).resolve().parent
SHARE = Path(os.environ.get("CYBEROS_SHARE", "/usr/share/cyberos"))
CONF_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "cyberos"
CONF = CONF_DIR / "settings.json"

BG, PANEL, LINE = "#05070d", "#0a101c", "#17324a"
CYAN, PINK, GREEN, YELLOW, TEXT, DIM = (
    "#00f0ff", "#ff2a6d", "#05ffa1", "#ffd319", "#d6f6ff", "#6f93a8")

DEFAULTS = {
    "layout": "azerty",       # azerty | qwerty | qwertz
    "kbd_auto": True,         # le clavier sort tout seul quand on touche un champ texte
    "kbd_sound": False,
    "transform": "270",       # orientation : normal | 90 | 180 | 270
    "scale": 1.5,
    "sleep_min": 10,          # 0 = jamais
    "welcomed": False,
    "claude_appelle": False,  # Claude appelle sans attendre qu'on touche « Appeler »
}


def load_settings():
    s = dict(DEFAULTS)
    try:
        s.update(json.loads(CONF.read_text()))
    except (OSError, ValueError):
        pass
    return s


def save_settings(**kw):
    s = load_settings()
    s.update(kw)
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONF.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2))
    tmp.replace(CONF)
    return s


CSS = f"""
* {{ font-family: "JetBrains Mono", monospace; outline: none; -gtk-icon-shadow: none; text-shadow: none; box-shadow: none; }}
window, .bg {{ background: {BG}; color: {TEXT}; font-size: 15px; }}
window.clear {{ background: transparent; }}
label {{ color: {TEXT}; }}
.brand {{ font-family: "Orbitron"; font-weight: 800; letter-spacing: 3px; color: {CYAN}; }}
.h1 {{ font-family: "Orbitron"; font-weight: 700; font-size: 24px; color: {CYAN}; }}
.h2 {{ font-family: "Orbitron"; font-weight: 600; font-size: 16px; color: {TEXT}; }}
.dim, label.dim {{ color: {DIM}; font-size: 13px; }}
.ok, label.ok {{ color: {GREEN}; }} .warn, label.warn {{ color: {YELLOW}; }} .bad, label.bad {{ color: {PINK}; }}
.accent, label.accent {{ color: {CYAN}; }}
button {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 6px; color: {TEXT}; padding: 8px 16px; min-height: 32px; }}
button label {{ color: inherit; }}
button:active, button:checked {{ background: #0b3a4a; border-color: {CYAN}; color: {CYAN}; }}
button:disabled {{ color: #3d5666; }}
button.primary {{ background: {CYAN}; border-color: {CYAN}; color: {BG}; font-weight: bold; }}
button.primary:active {{ background: #7ff7ff; }}
button.danger {{ border-color: {PINK}; color: {PINK}; }}
button.danger:active {{ background: #3a0a1c; }}
entry, spinbutton {{ background: #03050a; color: {TEXT}; border: 1px solid {LINE}; border-radius: 6px; min-height: 40px; padding: 0 12px; caret-color: {CYAN}; }}
entry:focus {{ border-color: {CYAN}; }}
.card {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 8px; padding: 14px; }}
list, row, viewport, scrolledwindow, stack {{ background: transparent; }}
row {{ border-bottom: 1px solid {LINE}; padding: 4px 6px; }}
row:selected, row:active {{ background: #0b2a38; }}
switch {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 16px; min-width: 60px; min-height: 28px; }}
switch:checked {{ background: #0b5a66; border-color: {CYAN}; }}
switch slider {{ background: {TEXT}; border-radius: 14px; min-width: 28px; min-height: 26px; border: none; }}
switch image {{ color: transparent; }}
scale trough {{ background: {LINE}; min-height: 8px; border-radius: 4px; border: none; }}
scale highlight {{ background: {CYAN}; border-radius: 4px; }}
scale slider {{ background: {TEXT}; min-width: 28px; min-height: 28px; border-radius: 14px; margin: -11px; border: none; }}
scrollbar slider {{ background: {LINE}; min-width: 8px; border-radius: 4px; }}
check {{ min-width: 26px; min-height: 26px; margin-right: 10px; background: {PANEL}; border: 1px solid {DIM}; border-radius: 5px; color: {CYAN}; }}
combobox button {{ min-height: 40px; }}
menu, .menu, .popup, popover {{ background: {PANEL}; border: 1px solid {LINE}; }}
menuitem {{ padding: 10px; color: {TEXT}; }} menuitem:hover {{ background: #0b3a4a; }}

.bar {{ background: rgba(5,7,13,0.94); border-bottom: 1px solid {LINE}; }}
.bar button {{ background: transparent; border: none; border-radius: 0; padding: 0 12px; min-height: 46px; min-width: 24px; font-size: 14px; }}
.bar button:active {{ background: #0b3a4a; }}
.bar button.tab {{ border-left: 1px solid {LINE}; padding: 0 14px; color: {DIM}; }}
.bar button.tab.on {{ color: {CYAN}; background: #0a1a26; border-bottom: 2px solid {CYAN}; }}
.bar button.x {{ padding: 0 10px; color: {DIM}; }}
.bar button.x.on {{ background: #0a1a26; border-bottom: 2px solid {CYAN}; }}

.tile {{ background: rgba(8,14,26,0.82); border: 1px solid {LINE}; border-radius: 10px; padding: 10px; }}
.tile:active {{ background: #0b3a4a; border-color: {CYAN}; }}
.tile .name {{ font-family: "Orbitron"; font-weight: 600; font-size: 14px; }}
.glass {{ background: rgba(5,9,18,0.78); border: 1px solid {LINE}; border-radius: 10px; padding: 16px; }}
.clock {{ font-family: "Orbitron"; font-weight: 700; font-size: 62px; color: {CYAN}; }}
.chip {{ background: rgba(8,14,26,0.82); border: 1px solid {LINE}; border-radius: 6px; padding: 6px 14px; font-size: 14px; }}
.side button {{ border: none; background: transparent; border-radius: 0; border-left: 3px solid transparent; padding: 10px 18px; min-height: 40px; }}
.side button:checked {{ border-left-color: {CYAN}; background: #0a1a26; color: {CYAN}; }}
.side {{ border-right: 1px solid {LINE}; background: {PANEL}; }}
"""


def apply_theme():
    Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
    p = Gtk.CssProvider()
    p.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER)


def cls(widget, *names):
    for n in names:
        widget.get_style_context().add_class(n)
    return widget


def label(text="", *classes, x=0.0, wrap=False, select=False):
    w = Gtk.Label(label=text, xalign=x)
    if wrap:
        w.set_line_wrap(True)
        w.set_max_width_chars(60)
    w.set_selectable(select)
    return cls(w, *classes)


def button(text, cb=None, *classes, icon=None):
    b = Gtk.Button()
    if icon:
        box = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        box.add(image(icon, 20))
        if text:
            box.add(Gtk.Label(label=text))
        b.add(box)
    else:
        b.add(Gtk.Label(label=text))
    if cb:
        b.connect("clicked", lambda *_: cb())
    b.set_can_focus(False)
    return cls(b, *classes)


def image(name, size):
    """Icône SVG nette même avec l'écran en échelle 1.5."""
    path = str(SHARE / "icons" / f"{name}.svg")
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_size(path, size * 2, size * 2)
        surf = Gdk.cairo_surface_create_from_pixbuf(pb, 2, None)
        return Gtk.Image.new_from_surface(surf)
    except GLib.Error:
        return Gtk.Label(label="?")


def box(vertical=True, spacing=10, *children, margin=0):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                spacing=spacing)
    if margin:
        b.set_property("margin", margin)
    for c in children:
        b.add(c)
    return b


def scroll(child):
    s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
    s.set_kinetic_scrolling(True)
    s.set_overlay_scrolling(True)
    s.add(child)
    return s


def run(cmd, timeout=30, stdin=None):
    """Lance une commande, renvoie (code, sortie). Ne lève jamais."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=stdin,
                           env={**os.environ, "LC_ALL": "C.UTF-8"})
        return r.returncode, (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip()
    except subprocess.TimeoutExpired:
        return 124, "Délai dépassé"
    except OSError as e:
        return 127, str(e)


def bg(fn, done=None):
    """fn() dans un thread, done(résultat) dans la boucle GTK."""
    def work():
        try:
            res = fn()
        except Exception as e:  # noqa: BLE001 - on veut l'afficher, pas planter l'interface
            res = e
        if done:
            GLib.idle_add(lambda: (done(res), False)[1])
    threading.Thread(target=work, daemon=True).start()


def spawn(cmd):
    try:
        subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        print("spawn:", e, flush=True)


def kbd(action):
    """show | hide | toggle | reload"""
    sig = {"show": "USR1", "hide": "USR2", "toggle": "WINCH", "reload": "HUP"}[action]
    subprocess.run(["pkill", "-" + sig, "-u", str(os.getuid()), "-f", "cyberos/keyboard.py"],
                   check=False)


def watch_entry(entry):
    """Filet de sécurité : demande le clavier dès qu'on touche ce champ."""
    entry.connect("button-release-event", lambda *_: (kbd("show"), False)[1])
    return entry


class AppWindow(Gtk.Window):
    """Fenêtre plein écran des applis CyberOS, avec onglets à gauche."""

    def __init__(self, app_id, title):
        GLib.set_prgname(app_id)
        super().__init__(title=title)
        apply_theme()
        self.set_default_size(1000, 640)
        self.set_decorated(False)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                               transition_duration=120)
        self.side = cls(box(True, 0), "side")
        root = box(False, 0)
        root.pack_start(self.side, False, False, 0)
        root.pack_start(self.stack, True, True, 0)
        self.side.pack_start(label(title, "h2"), False, False, 0)
        self.side.get_children()[0].set_property("margin", 18)
        self.add(root)
        self._grp = None
        self.connect("destroy", Gtk.main_quit)

    def page(self, name, title, content, on_show=None):
        sc = scroll(content)
        content.set_property("margin", 22)
        self.stack.add_named(sc, name)
        rb = Gtk.RadioButton.new_from_widget(self._grp) if self._grp else Gtk.RadioButton()
        self._grp = self._grp or rb
        rb.set_mode(False)
        rb.set_can_focus(False)
        rb.add(Gtk.Label(label=title, xalign=0))
        rb.connect("toggled", lambda b: b.get_active() and self._go(name, on_show))
        self.side.pack_start(rb, False, False, 0)
        content._tab = rb
        if len(self.stack.get_children()) == 1 and on_show:
            GLib.idle_add(lambda: (on_show(), False)[1])

    def _go(self, name, on_show):
        self.stack.set_visible_child_name(name)
        if on_show:
            on_show()

    def open(self, name=None):
        self.show_all()
        if name:
            ch = self.stack.get_child_by_name(name)
            if ch:
                ch.get_child().get_child()._tab.set_active(True)
        self.set_focus(None)          # pas de clavier qui surgit à l'ouverture
        Gtk.main()


__all__ = [n for n in dir() if not n.startswith("_")]
