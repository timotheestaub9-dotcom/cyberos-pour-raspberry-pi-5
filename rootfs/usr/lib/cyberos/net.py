#!/usr/bin/python3
"""Réseau : Wi-Fi, Ethernet, partage (hotspot/routeur), Bluetooth, outils."""
import ipaddress
import os
import re
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
import sysinfo  # noqa: E402

HOTSPOT = "CyberOS-Hotspot"


def nmcli(*a, timeout=45):
    code, out = run(["nmcli", *a], timeout)
    return code == 0, re.sub(r"^(Error|Erreur)\s*:\s*", "", out)


def ports_eth():
    return [f[0] for f in sysinfo.nm("-f", "DEVICE,TYPE", "device") if f[1] == "ethernet"]


def port_wifi():
    return next((f[0] for f in sysinfo.nm("-f", "DEVICE,TYPE", "device") if f[1] == "wifi"), None)


def eth_profile(dev):
    """Nom du profil actif sur ce port ; en crée un si besoin."""
    for f in sysinfo.nm("-f", "NAME,DEVICE", "connection", "show", "--active"):
        if f[1] == dev:
            return f[0]
    name = f"Ethernet {dev}"
    if not any(f[0] == name for f in sysinfo.nm("-f", "NAME", "connection", "show")):
        nmcli("connection", "add", "type", "ethernet", "ifname", dev, "con-name", name)
    return name


class Net(AppWindow):
    def __init__(self):
        super().__init__("cyber-net", "RÉSEAU")
        self.page("wifi", "Wi-Fi", self.wifi_ui(), lambda: self.wifi_scan(False))
        self.page("ethernet", "Ethernet", self.eth_ui(), self.eth_load)
        self.page("partage", "Partage", self.share_ui(), self.share_load)
        self.page("bluetooth", "Bluetooth", self.bt_ui(), self.bt_load)
        self.page("outils", "Outils", self.tools_ui(), self.tools_load)

    def say(self, lab, ok, text):
        for c in ("ok", "bad", "dim"):
            lab.get_style_context().remove_class(c)
        cls(lab, {True: "ok", False: "bad", None: "dim"}[ok])
        lab.set_text(text)

    # --- Wi-Fi --------------------------------------------------------------------------
    def wifi_ui(self):
        self.w_msg = label("", "dim", wrap=True)
        self.w_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.w_sw = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.w_sw.connect("state-set", self.wifi_toggle)
        head = box(False, 14, label("Wi-Fi", "h1"), self.w_sw)
        head.pack_end(button("Actualiser", self.wifi_scan, icon="reload"), False, False, 0)
        return box(True, 14, head, self.w_msg, self.w_list)

    def wifi_toggle(self, _s, on):
        if getattr(self, "_quiet", False):
            return False
        bg(lambda: (run(["sudo", "-n", "rfkill", "unblock", "wifi"]) if on else None,
                    nmcli("radio", "wifi", "on" if on else "off")),
           lambda _: GLib.timeout_add(2500, lambda: (self.wifi_scan(), False)[1]))
        return False

    def wifi_scan(self, force=True):
        self.say(self.w_msg, None, "Recherche des réseaux…")
        for r in self._revs(self.w_list) if force else ():
            r.set_reveal_child(False)

        def work():
            on = sysinfo.nm("radio", "wifi")
            known = {f[0] for f in sysinfo.nm("-f", "NAME,TYPE", "connection", "show") if "wireless" in f[1]}
            nets = {}
            for f in sysinfo.nm("-f", "IN-USE,SSID,SIGNAL,SECURITY,FREQ", "device", "wifi", "list", "--rescan", "yes",
                                timeout=30):
                if len(f) < 5 or not f[1]:
                    continue
                n = {"on": f[0] == "*", "ssid": f[1], "sig": int(f[2] or 0), "sec": f[3], "freq": f[4]}
                o = nets.get(n["ssid"])
                if not o or n["on"] or (n["sig"] > o["sig"] and not o["on"]):
                    nets[n["ssid"]] = n
            return bool(on and on[0][0] == "enabled"), known, sorted(
                nets.values(), key=lambda n: (not n["on"], n["ssid"] not in known, -n["sig"]))

        def done(res):
            if isinstance(res, Exception):
                return self.say(self.w_msg, False, str(res))
            on, known, nets = res
            self._quiet = True
            self.w_sw.set_active(on)
            self._quiet = False
            if any(r.get_reveal_child() for r in self._revs(self.w_list)):
                return self.say(self.w_msg, None, "")   # un mot de passe est peut-être en train d'être tapé
            for c in self.w_list.get_children():
                c.destroy()
            for n in nets:
                self.w_list.add(self.wifi_row(n, n["ssid"] in known))
            self.w_list.show_all()
            for rev in self._revs(self.w_list):
                rev.set_reveal_child(False)
            return self.say(self.w_msg, None, "" if nets else (
                "Aucun réseau trouvé." if on else "Le Wi-Fi est éteint."))
        bg(work, done)

    def _revs(self, w):
        return [r for row in w.get_children() for r in row.get_child().get_children() if isinstance(r, Gtk.Revealer)]

    def wifi_row(self, n, known):
        bars = "▂▄▆█"[: 1 + min(3, n["sig"] // 26)]
        top = box(False, 12, label(bars, "accent" if n["on"] else "dim"))
        name = label(n["ssid"], *(["accent"] if n["on"] else []))
        name.set_ellipsize(3)
        top.pack_start(name, True, True, 0)
        top.pack_end(label(("connecté" if n["on"] else "connu" if known else "") + ("  libre" if not n["sec"] else ""), "dim"),
                     False, False, 0)
        rev = Gtk.Revealer(transition_duration=120)
        body = box(True, 10, margin=6)
        msg = label("", "dim", wrap=True)
        ssid = n["ssid"]

        def result(r):
            ok, out = r if isinstance(r, tuple) else (False, str(r))
            if ok:
                kbd("hide")
                self.say(msg, True, "Connecté.")
                GLib.timeout_add(1200, lambda: (self.wifi_scan(), False)[1])
            else:
                bad = "secret" in out.lower() or "802-11-wireless-security" in out
                self.say(msg, False, "Mot de passe refusé." if bad else out)

        if n["on"]:
            body.add(box(False, 10, button("Déconnecter", lambda: bg(lambda: nmcli("connection", "down", ssid), lambda _: self.wifi_scan())),
                         button("Oublier", lambda: bg(lambda: nmcli("connection", "delete", ssid), lambda _: self.wifi_scan()), "danger")))
        elif known:
            def go():
                self.say(msg, None, "Connexion…")
                bg(lambda: nmcli("connection", "up", ssid), result)
            body.add(box(False, 10, button("Se connecter", go, "primary"),
                         button("Oublier", lambda: bg(lambda: nmcli("connection", "delete", ssid), lambda _: self.wifi_scan()), "danger")))
        else:
            user = watch_entry(Gtk.Entry(placeholder_text="Identifiant"))
            pw = watch_entry(Gtk.Entry(placeholder_text="Mot de passe", visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD))
            eap = "802.1X" in n["sec"]
            if eap:
                body.add(user)
            if n["sec"]:
                eye = button("Voir", lambda: pw.set_visibility(not pw.get_visibility()))
                line = box(False, 8)
                line.pack_start(pw, True, True, 0)
                line.pack_start(eye, False, False, 0)
                body.add(line)

            def connect(*_):
                self.say(msg, None, "Connexion…")
                p, u = pw.get_text(), user.get_text()

                def work():
                    if eap:
                        nmcli("connection", "delete", ssid)
                        ok, out = nmcli("connection", "add", "type", "wifi", "con-name", ssid, "ssid", ssid,
                                        "wifi-sec.key-mgmt", "wpa-eap", "802-1x.eap", "peap", "802-1x.phase2-auth",
                                        "mschapv2", "802-1x.identity", u, "802-1x.password", p)
                        r = nmcli("connection", "up", ssid) if ok else (ok, out)
                    else:
                        r = nmcli("device", "wifi", "connect", ssid, *(["password", p] if n["sec"] else []))
                    if not r[0]:
                        nmcli("connection", "delete", ssid)     # ne garde pas un profil cassé
                    return r
                bg(work, result)
            pw.connect("activate", connect)
            body.add(box(False, 10, button("Se connecter", connect, "primary")))
        body.add(msg)
        rev.add(body)

        def toggle(*_):
            opened = rev.get_reveal_child()
            for r in self._revs(self.w_list):
                r.set_reveal_child(False)
            rev.set_reveal_child(not opened)
        ev = Gtk.Button()
        ev.set_can_focus(False)
        ev.set_relief(Gtk.ReliefStyle.NONE)
        ev.add(top)
        ev.connect("clicked", toggle)
        return box(True, 0, ev, rev)

    # --- Ethernet -----------------------------------------------------------------------
    def eth_ui(self):
        self.e_info = label("…", select=False, wrap=True)
        self.e_msg = label("", "dim", wrap=True)
        self.e_mode = {}
        grp = None
        row = box(False, 8)
        for key, txt in (("auto", "Automatique (DHCP)"), ("manual", "IP fixe"), ("shared", "Partager Internet")):
            rb = Gtk.RadioButton.new_with_label_from_widget(grp, txt)
            grp = grp or rb
            rb.set_mode(False)
            rb.set_can_focus(False)
            rb.connect("toggled", lambda *_: self.eth_fields())
            self.e_mode[key] = rb
            row.add(rb)
        g = Gtk.Grid(row_spacing=10, column_spacing=14)
        self.e_f = {}
        for i, (k, name, ph) in enumerate((("addr", "Adresse / masque", "192.168.1.50/24"), ("gw", "Passerelle", "192.168.1.1"),
                                           ("dns", "DNS", "1.1.1.1 9.9.9.9"), ("mac", "Adresse MAC", "vide = d'origine"),
                                           ("vlan", "VLAN", "vide = aucun"))):
            e = watch_entry(Gtk.Entry(placeholder_text=ph, hexpand=True))
            self.e_f[k] = e
            g.attach(label(name, "dim"), 0, i, 1, 1)
            g.attach(e, 1, i, 1, 1)
        return box(True, 14, label("Ethernet", "h1"), cls(box(True, 6, self.e_info), "card"), row, g,
                   box(False, 10, button("Appliquer", self.eth_apply, "primary"), button("Actualiser", self.eth_load, icon="reload"),
                       button("Couper le port", lambda: self.eth_updown("disconnect")), button("Rallumer", lambda: self.eth_updown("connect"))),
                   self.e_msg,
                   label("« Partager Internet » transforme le deck en routeur : ce qui est branché au câble passe par ton Wi-Fi.", "dim", wrap=True))

    def eth_fields(self):
        man = self.e_mode["manual"].get_active()
        for k in ("addr", "gw"):
            if k in getattr(self, "e_f", {}):
                self.e_f[k].set_sensitive(man)

    def eth_load(self):
        def work():
            devs = ports_eth()
            if not devs:
                return None
            dev = devs[0]
            i = {}
            for f in sysinfo.nm("-f", "GENERAL,IP4,WIRED-PROPERTIES", "device", "show", dev):
                i.setdefault(re.sub(r"\[\d+\]", "", f[0]), []).append(":".join(f[1:]))
            speed = sysinfo._read(f"/sys/class/net/{dev}/speed")
            carrier = sysinfo._read(f"/sys/class/net/{dev}/carrier") == "1"
            prof = next((f[0] for f in sysinfo.nm("-f", "NAME,DEVICE", "connection", "show", "--active") if f[1] == dev), None)
            conf = {f[0]: ":".join(f[1:]) for f in sysinfo.nm("-f", "ipv4,802-3-ethernet", "connection", "show", prof)} if prof else {}
            return dev, i, speed, carrier, conf

        def done(r):
            if r is None or isinstance(r, Exception):
                return self.e_info.set_text("Aucun port Ethernet détecté." if r is None else str(r))
            self.dev, i, speed, carrier, conf = r
            one = lambda k: ", ".join(x for x in i.get(k, []) if x) or "—"  # noqa: E731
            debit = f", {speed} Mbit/s" if (speed or "").isdigit() else ""
            self.e_info.set_text(
                ("Câble branché" + debit if carrier else "Pas de câble branché") +
                f"\nPort         {self.dev}   ({one('GENERAL.HWADDR')})"
                f"\nAdresse      {one('IP4.ADDRESS')}\nPasserelle   {one('IP4.GATEWAY')}\nDNS          {one('IP4.DNS')}")
            m = conf.get("ipv4.method", "auto")
            (self.e_mode.get(m) or self.e_mode["auto"]).set_active(True)
            self.e_f["addr"].set_text(conf.get("ipv4.addresses", "") if m == "manual" else "")
            self.e_f["gw"].set_text(conf.get("ipv4.gateway", "").strip("-") if m == "manual" else "")
            self.e_f["dns"].set_text(conf.get("ipv4.dns", "").replace(",", " "))
            self.e_f["mac"].set_text(conf.get("802-3-ethernet.cloned-mac-address", ""))
            return self.eth_fields()
        bg(work, done)

    def eth_apply(self):
        mode = next(k for k, b in self.e_mode.items() if b.get_active())
        v = {k: e.get_text().strip() for k, e in self.e_f.items()}
        dns = re.split(r"[\s,;]+", v["dns"]) if v["dns"] else []
        try:
            if mode == "manual":
                if "/" not in v["addr"]:
                    v["addr"] += "/24"
                net = ipaddress.ip_interface(v["addr"]).network
                if v["gw"] and ipaddress.ip_address(v["gw"]) not in net:
                    raise ValueError(f"La passerelle {v['gw']} n'est pas dans le réseau {net}.")
            for d in dns:
                ipaddress.ip_address(d)
            if v["mac"] and not re.fullmatch(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}|random|stable|permanent|preserve", v["mac"]):
                raise ValueError("Adresse MAC attendue : 02:11:22:33:44:55 (ou « random »).")
            if v["vlan"] and not (v["vlan"].isdigit() and 1 <= int(v["vlan"]) <= 4094):
                raise ValueError("Le VLAN est un nombre entre 1 et 4094.")
        except ValueError as e:
            return self.say(self.e_msg, False, str(e))
        dev = getattr(self, "dev", "eth0")
        self.say(self.e_msg, None, "Application…")

        def work():
            p = eth_profile(dev)
            base = ["ipv4.method", mode, "ipv4.addresses", v["addr"] if mode == "manual" else "",
                    "ipv4.gateway", v["gw"] if mode == "manual" else "",
                    "ipv4.dns", " ".join(dns) if mode != "shared" else "", "ipv4.ignore-auto-dns", "yes" if dns else "no"]
            if v["vlan"]:
                name = f"VLAN {v['vlan']}"
                nmcli("connection", "delete", name)
                ok, out = nmcli("connection", "add", "type", "vlan", "con-name", name, "dev", dev, "id", v["vlan"], *base)
                return nmcli("connection", "up", name) if ok else (ok, out)
            ok, out = nmcli("connection", "modify", p, *base, "802-3-ethernet.cloned-mac-address", v["mac"])
            return nmcli("connection", "up", p, "ifname", dev) if ok else (ok, out)

        def done(r):
            ok, out = r if isinstance(r, tuple) else (False, str(r))
            self.say(self.e_msg, ok, "Appliqué." if ok else out)
            self.eth_load()
        return bg(work, done)

    def eth_updown(self, act):
        dev = getattr(self, "dev", "eth0")

        def done(r):
            self.say(self.e_msg, r[0], "Fait." if r[0] else r[1])
            self.eth_load()
        bg(lambda: nmcli("device", act, dev), done)

    # --- Partage ------------------------------------------------------------------------
    def share_ui(self):
        self.s_ssid = watch_entry(Gtk.Entry(text="CYBERDECK"))
        self.s_pw = watch_entry(Gtk.Entry(text=secrets.token_hex(5)))
        self.s_msg = label("", "dim", wrap=True)
        self.s_band = Gtk.CheckButton(label="5 GHz (plus rapide, portée plus courte)")
        return box(True, 14, label("Hotspot Wi-Fi", "h1"),
                   label("Branche l'Ethernet : le deck devient une borne Wi-Fi et partage la connexion du câble. "
                         "Le Wi-Fi du deck sert alors à émettre, il ne peut plus se connecter à un autre réseau.", "dim", wrap=True),
                   label("Nom du réseau", "dim"), self.s_ssid, label("Mot de passe (8 caractères minimum)", "dim"), self.s_pw, self.s_band,
                   box(False, 10, button("Démarrer", self.share_on, "primary"), button("Arrêter", self.share_off)), self.s_msg)

    def share_load(self):
        def done(n):
            if isinstance(n, dict) and n["hotspot"]:
                self.say(self.s_msg, True, "Hotspot allumé.")
        bg(sysinfo.network, done)

    def share_on(self):
        ssid, pw = self.s_ssid.get_text().strip(), self.s_pw.get_text()
        if not ssid or not 8 <= len(pw) <= 63:
            return self.say(self.s_msg, False, "Il faut un nom, et un mot de passe de 8 à 63 caractères.")
        band = "a" if self.s_band.get_active() else "bg"
        self.say(self.s_msg, None, "Démarrage…")

        def work():
            dev = port_wifi()
            if not dev:
                return False, "Pas de Wi-Fi détecté."
            nmcli("connection", "delete", HOTSPOT)
            ok, out = nmcli("connection", "add", "type", "wifi", "ifname", dev, "con-name", HOTSPOT, "autoconnect", "no",
                            "ssid", ssid, "802-11-wireless.mode", "ap", "802-11-wireless.band", band, "ipv4.method", "shared",
                            "ipv6.method", "disabled", "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.proto", "rsn",
                            "wifi-sec.pairwise", "ccmp", "wifi-sec.psk", pw)
            return nmcli("connection", "up", HOTSPOT) if ok else (ok, out)

        def done(r):
            ok, out = r if isinstance(r, tuple) else (False, str(r))
            self.say(self.s_msg, ok, f"« {ssid} » est en ligne. Mot de passe : {pw}" if ok else out)
        return bg(work, done)

    def share_off(self):
        bg(lambda: nmcli("connection", "down", HOTSPOT), lambda r: self.say(self.s_msg, None, "Hotspot arrêté."))

    # --- Bluetooth ----------------------------------------------------------------------
    def bt_ui(self):
        self.b_msg = label("", "dim", wrap=True)
        self.b_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.b_scan = button("Chercher", self.bt_scan, "primary")
        head = box(False, 14, label("Bluetooth", "h1"))
        head.pack_end(self.b_scan, False, False, 0)
        return box(True, 14, head,
                   label("Mets l'appareil en mode appairage, puis touche Chercher. Avec un clavier Bluetooth, le clavier à l'écran ne sort plus tout seul.",
                         "dim", wrap=True), self.b_msg, self.b_list)

    def bt_load(self):
        from bt import Bluetooth
        if not hasattr(self, "bt"):
            try:
                self.bt = Bluetooth(self.bt_show, lambda ok, t: self.say(self.b_msg, ok, t))
            except GLib.Error:
                return self.say(self.b_msg, False, "Le service Bluetooth n'est pas démarré.")
        return self.bt.refresh()

    def bt_scan(self):
        self.bt_load()
        if hasattr(self, "bt") and self.bt.scan(20):
            self.b_scan.set_sensitive(False)
            GLib.timeout_add_seconds(20, lambda: (self.b_scan.set_sensitive(True), False)[1])

    def bt_show(self, devs):
        for c in self.b_list.get_children():
            c.destroy()
        for d in devs:
            row = box(False, 10)
            n = label(d["name"], *(["accent"] if d["connected"] else []))
            n.set_ellipsize(3)
            row.pack_start(n, True, True, 0)
            row.pack_start(label("connecté" if d["connected"] else "appairé" if d["paired"] else "nouveau", "dim"), False, False, 0)
            if d["connected"]:
                row.pack_start(button("Déconnecter", lambda p=d["path"]: self.bt.call(p, "Disconnect")), False, False, 0)
            else:
                row.pack_start(button("Connecter", lambda p=d["path"], k=d["paired"]: self.bt.connect(p, k), "primary"), False, False, 0)
            if d["paired"]:
                row.pack_start(button("Oublier", lambda p=d["path"]: self.bt.forget(p), "danger"), False, False, 0)
            self.b_list.add(row)
        self.b_list.show_all()

    # --- Outils -------------------------------------------------------------------------
    def tools_ui(self):
        self.t_gw = label("…", "dim")

        def cmd(name, ident):
            return button(name, lambda: spawn(["cyber-run", ident]))
        g = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, max_children_per_line=3, column_spacing=10, row_spacing=10)
        for w in (cmd("Appareils du réseau", "scan-lan"), cmd("Ports ouverts", "ports"), cmd("Test de débit", "speedtest"),
                  cmd("État du câble", "eth-lien"), cmd("Trafic en direct", "eth-direct"), cmd("Capturer en .pcap", "eth-capture"),
                  cmd("Wi-Fi autour", "wifi-canaux"), cmd("Quel switch ?", "eth-voisins"), cmd("Qui consomme ?", "bande")):
            w.set_size_request(-1, 60)
            g.add(w)
        return box(True, 14, label("Outils réseau", "h1"),
                   cls(box(True, 10, label("Box / routeur", "h2"), self.t_gw,
                           box(False, 10, button("Ouvrir ses réglages", self.router, "primary"),
                               button("Page de connexion (hôtel, train…)", lambda: spawn(["cyber-browser", "--portal"])))), "card"), g,
                   label("Scans et captures : seulement sur un réseau à toi, ou avec l'accord de son propriétaire.", "dim", wrap=True))

    def tools_load(self):
        def done(gw):
            self.gw = gw if isinstance(gw, str) else ""
            self.t_gw.set_text(f"Adresse : {self.gw}" if self.gw else "Pas de routeur détecté, connecte-toi d'abord.")
        bg(sysinfo.gateway, done)

    def router(self):
        if getattr(self, "gw", ""):
            spawn(["cyber-browser", f"http://{self.gw}"])


if __name__ == "__main__":
    Net().open(sys.argv[1] if len(sys.argv) > 1 else None)
