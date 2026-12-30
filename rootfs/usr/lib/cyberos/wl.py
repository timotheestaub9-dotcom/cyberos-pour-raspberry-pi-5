"""Connexion Wayland directe (pywayland) branchée sur la boucle GLib."""
import os

from gi.repository import GLib
from pywayland.client import Display

from proto.wayland import WlSeat


class Conn:
    def __init__(self, **wanted):
        """wanted: nom=(Interface, version max)"""
        self.display = Display(os.environ.get("WAYLAND_DISPLAY", "wayland-0"))
        self.display.connect()
        self.seat = None
        self.globals = {}
        self._wanted = {v[0].name: (k, *v) for k, v in wanted.items()}
        reg = self.display.get_registry()
        reg.dispatcher["global"] = self._global
        self._reg = reg
        self.display.roundtrip()

    def _global(self, reg, ident, iface, version):
        if iface == "wl_seat" and self.seat is None:
            self.seat = reg.bind(ident, WlSeat, min(version, 5))
        elif iface in self._wanted:
            name, cls, maxv = self._wanted[iface]
            self.globals[name] = reg.bind(ident, cls, min(version, maxv))

    def attach(self):
        self.display.roundtrip()
        self.display.flush()
        GLib.io_add_watch(self.display.get_fd(), GLib.PRIORITY_DEFAULT,
                          GLib.IOCondition.IN | GLib.IOCondition.HUP, self._ready)

    def _ready(self, _fd, cond):
        if cond & GLib.IOCondition.HUP:
            os._exit(0)          # le compositeur est parti, la session nous relancera
        self.display.read()
        self.display.dispatch(block=False)
        self.display.flush()
        return True

    def flush(self):
        self.display.flush()
