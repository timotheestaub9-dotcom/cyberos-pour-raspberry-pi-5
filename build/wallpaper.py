#!/usr/bin/python3
"""Fond d'écran CyberOS : soleil synthwave, grille en perspective, pluie de hexadécimal, circuit."""
import math, random, sys
import cairo
W, H, SS = 1920, 1200, 1
random.seed(2077)
s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s)
def rgba(h, a=1): return *[int(h[i:i+2], 16)/255 for i in (1, 3, 5)], a
HOR = 760
g = cairo.LinearGradient(0, 0, 0, HOR)
for o, col in ((0, "#04060c"), (.55, "#070d1d"), (1, "#16102e")): g.add_color_stop_rgba(o, *rgba(col))
c.set_source(g); c.paint()
# étoiles
for _ in range(260):
    x, y = random.random()*W, random.random()**1.4*HOR
    c.set_source_rgba(.75, .95, 1, random.uniform(.08, .6)); c.arc(x, y, random.choice((.7, .9, 1.4)), 0, 7); c.fill()
# colonnes de code
c.select_font_face("JetBrains Mono"); c.set_font_size(15)
for x in range(18, W, 30):
    n, y0 = random.randint(5, 22), random.randint(-200, 420)
    for i in range(n):
        c.set_source_rgba(0, .94, 1, .02 + .13*(i/n)**2); c.move_to(x, y0 + i*21); c.show_text(random.choice("0123456789ABCDEF<>/{}$#"))
# halo + soleil
cx, cy, R = 1290, 640, 245
g = cairo.RadialGradient(cx, cy, R*.6, cx, cy, R*2.6)
g.add_color_stop_rgba(0, *rgba("#ff2a6d", .34)); g.add_color_stop_rgba(1, *rgba("#ff2a6d", 0)); c.set_source(g); c.rectangle(0, 0, W, HOR); c.fill()
c.save(); c.rectangle(0, 0, W, HOR); y = cy + 6; hgt = 6
c.new_path(); prev = 0; bands = []
while y < cy + R: bands.append((prev, y)); prev = y + hgt; y += 30; hgt += 3.1
bands.append((prev, HOR)) if prev < HOR else None
for a, b in bands: c.rectangle(0, a, W, max(0, min(b, HOR) - a))
c.clip(); c.arc(cx, cy, R, 0, 7)
g = cairo.LinearGradient(0, cy-R, 0, cy+R*.6)
for o, col in ((0, "#ffd319"), (.45, "#ff6a5b"), (1, "#ff2a6d")): g.add_color_stop_rgba(o, *rgba(col))
c.set_source(g); c.fill(); c.restore()
# ville
def city(base, hmin, hmax, col, edge, lit):
    x = -20
    while x < W:
        w, h = random.randint(34, 96), random.randint(hmin, hmax) * (1.25 - .55*abs(x - cx)/W)
        c.rectangle(x, base-h, w, h + 2); c.set_source_rgba(*rgba(col)); c.fill()
        if random.random() < .3: c.set_source_rgba(*rgba(col)); c.rectangle(x+w/2-1.5, base-h-34, 3, 34); c.fill(); c.set_source_rgba(*rgba("#ff2a6d")); c.arc(x+w/2, base-h-35, 2.4, 0, 7); c.fill()
        c.set_source_rgba(*rgba("#00f0ff", edge)); c.set_line_width(1); c.move_to(x+.5, base); c.line_to(x+.5, base-h); c.line_to(x+w, base-h); c.stroke()
        for wy in range(int(base-h)+9, base-6, 11):
            for wx in range(x+7, x+w-7, 10):
                if random.random() < lit: c.set_source_rgba(*rgba(random.choice(("#00f0ff", "#00f0ff", "#ffd319", "#ff2a6d")), random.uniform(.25, .85))); c.rectangle(wx, wy, 4, 5); c.fill()
        x += w + random.choice((0, 0, 3, 9))
city(HOR, 90, 230, "#0a1024", .13, .05); city(HOR, 30, 135, "#050813", .4, .13)
# sol + grille
g = cairo.LinearGradient(0, HOR, 0, H); g.add_color_stop_rgba(0, *rgba("#1a0d33")); g.add_color_stop_rgba(.35, *rgba("#080a1a")); g.add_color_stop_rgba(1, *rgba("#04060c"))
c.set_source(g); c.rectangle(0, HOR, W, H-HOR); c.fill()
def line(x1, y1, x2, y2, a):
    for lw, k in ((5, .12), (1.4, 1)):
        c.set_line_width(lw); c.set_source_rgba(*rgba("#00f0ff", a*k)); c.move_to(x1, y1); c.line_to(x2, y2); c.stroke()
c.save(); c.rectangle(0, HOR, W, H-HOR); c.clip()
for i in range(-46, 47): line(cx + i*26, HOR, cx + i*250, H, .34)
z = 1.0
while True:
    y = HOR + 440/z
    if y < HOR + 2: break
    line(0, y, W, y, min(.6, .12 + .5/z)); z *= 1.17
c.restore()
c.set_source_rgba(*rgba("#00f0ff", .9)); c.rectangle(0, HOR-1, W, 2); c.fill()
g = cairo.LinearGradient(0, HOR-26, 0, HOR+26)
for o, a in ((0, 0), (.5, .35), (1, 0)): g.add_color_stop_rgba(o, *rgba("#00f0ff", a))
c.set_source(g); c.rectangle(0, HOR-26, W, 52); c.fill()
s.write_to_png(sys.argv[1])
