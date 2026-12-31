import glob, os, subprocess, sys, threading, time
sys.path.insert(0, "/usr/lib/cyberos"); os.environ["ZERO_DIR"] = "/tmp/zt"
from zero import hw, ir, radios
b = t = 0
def v(n, c):
    global b, t
    t += 1; b += bool(c); print("ok  " if c else "RATE", n, flush=True)
v("ir-ctl trouve le peripherique", ir.appareil("send") and ir.appareil("recv"))
dev = ir.appareil("send")
for s in [ir.Signal("a", "NEC", 4, 8), ir.Signal("a", "Samsung32", 7, 2), ir.Signal("a", "RC6", 0, 12), ir.Signal("a", "RC5", 5, 35), ir.Signal("a", "Kaseikyo", 0x41544950 & 0x3ffffff, 0x3d0), ir.Signal("a", "SIRC", 1, 21), ir.Signal("a", "Pioneer", 0xA5, 0x1C)]:
    r, stop = [], threading.Event()
    f = threading.Thread(target=lambda: r.append(ir.recois(stop, dev))); f.start(); time.sleep(.6)
    ir.envoie(s, dev=dev); f.join(4); stop.set(); f.join(2)
    g = r[0] if r else None
    v(f"infrarouge {s.proto} : envoye puis recu par le noyau", g and (g.proto, g.a, g.c) == (s.proto, s.a, s.c)) or print(g and (g.proto, g.a, g.c))
import lgpio
g = hw.Gpio()
S = glob.glob("/sys/devices/platform/gpio-sim*/gpiochip*")[0]
lit = lambda n: open(f"{S}/sim_gpio{n}/value").read().strip()
tire = lambda n, x: subprocess.run(["sudo", "tee", f"{S}/sim_gpio{n}/pull"], input=x, text=True, stdout=subprocess.DEVNULL)
g.sortie(17, 1); v("GPIO 17 allume", lit(17) == "1"); g.sortie(17, 0); v("GPIO 17 eteint", lit(17) == "0")
v("GPIO 22 lu a 0", g.lis(22) == 0); tire(22, "pull-up"); v("GPIO 22 lu a 1", g.lis(22) == 1)
g.sortie(27, 1); g.ferme(); v("tout s'eteint en quittant", lit(27) == "0")
class Spi:
    def xfer2(self, d): return [0, 60] if len(d) == 2 and d[0] == 0xF4 else [0] * len(d)
    def close(self): pass
hw.CC1101.__init__.__defaults__
r = hw.CC1101.__new__(hw.CC1101); r.s, r.f = Spi(), 0
e = hw.Ecoute(433.92, radio=r); time.sleep(.1); e.enr = True
for i in range(12): tire(25, "pull-down" if i % 2 else "pull-up"); time.sleep(.01)
time.sleep(.1); e.ferme()
v(f"radio : fronts vus par lgpio {e.d}", len(e.d) >= 8 and e.d[0] > 0 and all((x > 0) != (y > 0) for x, y in zip(e.d, e.d[1:])))
import smbus2
n = [int(x.rsplit("-", 1)[1]) for x in glob.glob("/dev/i2c-*") if "stub" in open(f"/sys/class/i2c-dev/{os.path.basename(x)}/name").read()][0]
v("scan I2C : 0x24 et 0x76", hw.i2c_scan(smbus2.SMBus(n)) == [0x24, 0x76])
from zero import outils
v("code QR", len(outils.qr("https://a.fr")) == 21)
p = outils.son.joue([(440, .2)]); v("son joue", p and p.wait(8) == 0)
print("RESULTAT", b, "/", t)
