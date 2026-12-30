"""Bluetooth via BlueZ (D-Bus), avec un agent d'appairage qui affiche les codes."""
from gi.repository import Gio, GLib

AGENT = "/org/cyberos/agent"
XML = """<node><interface name="org.bluez.Agent1">
<method name="Release"/><method name="Cancel"/>
<method name="RequestPinCode"><arg type="o" direction="in"/><arg type="s" direction="out"/></method>
<method name="DisplayPinCode"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
<method name="RequestPasskey"><arg type="o" direction="in"/><arg type="u" direction="out"/></method>
<method name="DisplayPasskey"><arg type="o" direction="in"/><arg type="u" direction="in"/><arg type="q" direction="in"/></method>
<method name="RequestConfirmation"><arg type="o" direction="in"/><arg type="u" direction="in"/></method>
<method name="RequestAuthorization"><arg type="o" direction="in"/></method>
<method name="AuthorizeService"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
</interface></node>"""


class Bluetooth:
    def __init__(self, show, say):
        self.show, self.say, self.adapter = show, say, None
        self.pairing = None          # seul l'appareil qu'on vient de choisir peut s'appairer
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        self.bus.register_object(AGENT, info, self.agent, None, None)
        try:
            self._call("/org/bluez", "org.bluez.AgentManager1", "RegisterAgent", GLib.Variant("(os)", (AGENT, "KeyboardDisplay")))
            self._call("/org/bluez", "org.bluez.AgentManager1", "RequestDefaultAgent", GLib.Variant("(o)", (AGENT,)))
        except GLib.Error as e:
            self.err(e)
        self._t = 0
        self.bus.signal_subscribe("org.bluez", None, None, None, None, Gio.DBusSignalFlags.NONE, lambda *_: self.later())

    def _call(self, path, iface, method, args=None, cb=None, timeout=8000):
        if cb:
            def done(b, res):
                try:
                    b.call_finish(res)
                    cb(None)
                except GLib.Error as e:
                    cb(e)
            self.bus.call("org.bluez", path, iface, method, args, None, 0, timeout, None, done)
            return None
        return self.bus.call_sync("org.bluez", path, iface, method, args, None, 0, timeout, None)

    def err(self, e):
        m = Gio.DBusError.get_remote_error(e) or ""
        t = {"org.bluez.Error.AuthenticationFailed": "Appairage refusé, réessaie.",
             "org.bluez.Error.AuthenticationCanceled": "Appairage annulé.",
             "org.bluez.Error.ConnectionAttemptFailed": "L'appareil ne répond pas : remets-le en mode appairage.",
             "org.freedesktop.DBus.Error.ServiceUnknown": "Le service Bluetooth n'est pas démarré.",
             "org.bluez.Error.NotReady": "Le Bluetooth est éteint."}.get(m, e.message.split(": ")[-1])
        self.say(False, t)

    def later(self):
        if not self._t:
            self._t = GLib.timeout_add(400, self._tick)

    def _tick(self):
        self._t = 0
        self.refresh()
        return False

    def refresh(self):
        try:
            objs = self._call("/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects").unpack()[0]
        except GLib.Error as e:
            return self.err(e)
        self.adapter = next((p for p, i in objs.items() if "org.bluez.Adapter1" in i), None)
        if not self.adapter:
            return self.say(False, "Pas de Bluetooth détecté.")
        devs = []
        for p, i in objs.items():
            d = i.get("org.bluez.Device1")
            if d and (d.get("Name") or d.get("Paired")):
                devs.append({"path": p, "name": d.get("Alias") or d["Address"], "paired": d.get("Paired", False),
                             "connected": d.get("Connected", False), "rssi": d.get("RSSI", -999)})
        devs.sort(key=lambda d: (not d["connected"], not d["paired"], -d["rssi"], d["name"]))
        return self.show(devs)

    def scan(self, secs):
        if not self.adapter:
            return False
        try:
            self._call(self.adapter, "org.freedesktop.DBus.Properties", "Set",
                       GLib.Variant("(ssv)", ("org.bluez.Adapter1", "Powered", GLib.Variant("b", True))))
            self._call(self.adapter, "org.bluez.Adapter1", "StartDiscovery")
        except GLib.Error as e:
            self.err(e)
            return False
        self.say(None, "Recherche…")

        def stop():
            self._call(self.adapter, "org.bluez.Adapter1", "StopDiscovery", cb=lambda _e: None)
            self.say(None, "")
            return False
        GLib.timeout_add_seconds(secs, stop)
        return True

    def call(self, path, method):
        self._call(path, "org.bluez.Device1", method, cb=lambda e: self.err(e) if e else self.refresh(), timeout=40000)

    def connect(self, path, paired):
        self.say(None, "Connexion…")

        def connected(e):
            if e:
                return self.err(e)
            self.say(True, "Connecté.")
            return self.refresh()

        def ready(e):
            self.pairing = None
            if e:
                return self.err(e)
            self._call(path, "org.freedesktop.DBus.Properties", "Set",
                       GLib.Variant("(ssv)", ("org.bluez.Device1", "Trusted", GLib.Variant("b", True))), cb=lambda _e: None)
            return self._call(path, "org.bluez.Device1", "Connect", cb=connected, timeout=40000)
        if paired:
            ready(None)
        else:
            self.pairing = path
            self._call(path, "org.bluez.Device1", "Pair", cb=ready, timeout=60000)

    def forget(self, path):
        self._call(self.adapter, "org.bluez.Adapter1", "RemoveDevice", GLib.Variant("(o)", (path,)),
                   cb=lambda e: self.err(e) if e else self.refresh())

    def agent(self, _c, _s, _p, _i, method, params, inv):
        a = params.unpack()
        if a and a[0] != self.pairing and method != "AuthorizeService":
            inv.return_dbus_error("org.bluez.Error.Rejected", "non demandé")
            return
        if method == "DisplayPasskey":
            self.say(None, f"Tape ce code sur l'appareil puis Entrée : {a[1]:06d}")
        elif method == "DisplayPinCode":
            self.say(None, f"Tape ce code sur l'appareil puis Entrée : {a[1]}")
        elif method == "RequestConfirmation":
            self.say(None, f"Code affiché sur l'appareil : {a[1]:06d}")
        elif method == "RequestPinCode":
            inv.return_value(GLib.Variant("(s)", ("0000",)))
            return
        elif method == "RequestPasskey":
            inv.return_dbus_error("org.bluez.Error.Rejected", "non géré")
            return
        inv.return_value(None)
