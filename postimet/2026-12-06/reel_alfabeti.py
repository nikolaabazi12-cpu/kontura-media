"""Reel 1080x1920, 30 fps: «Sa metra LED për gjithë alfabetin?»
Shkronjat, shiritat dhe totalet vijnë nga motori i Llogaritës LED (te-dhena/seria2.json -> alfabeti);
skripti vetëm i animon. Pa zë."""
import json, math, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter
import imageio_ffmpeg

R = Path("/work")
A = json.loads((R / "te-dhena/seria2.json").read_text(encoding="utf-8"))["alfabeti"]
T = A["totalet"]
TOTAL_M, ME_REZ, RROT, NSH = T["m"], T["withRes"], T["rolls"], T["strips"]
REZ = round((ME_REZ / TOTAL_M - 1) * 100)
OUT = R / "reel_alfabeti.mp4"
FR = R / "frames"; FR.mkdir(exist_ok=True)
W, H, FPS, KOHA = 1080, 1920, 30, 12.0
NAVY, FACE, EDGE, LED, DRITE, GRI = "#10161C", "#2B3742", "#8FA3B5", "#FFD23F", "#EEF0EA", "#8FA3B5"

F = R / "fonts"; _fc = {}
def font(n, s, w=None):
    k = (n, s, w)
    if k not in _fc:
        f = ImageFont.truetype(str(F / n), s)
        if w: f.set_variation_by_axes([w])
        _fc[k] = f
    return _fc[k]
BC8 = lambda s: font("BarlowCondensed-ExtraBold.ttf", s)
BC6 = lambda s: font("BarlowCondensed-SemiBold.ttf", s)
B6 = lambda s: font("Barlow-SemiBold.ttf", s)
JB = lambda s: font("JetBrainsMono.ttf", s, 700)
def nf(v, d=2): return ("%.*f" % (d, v)).replace(".", ",")
def hexa(c, a=255):
    c = c.lstrip("#"); return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a)

def parse(d, steps=14):
    tok = re.findall(r"[MLCZ]|-?\d*\.?\d+(?:e-?\d+)?", d)
    subs, cur, i, cmd, pos = [], [], 0, None, (0.0, 0.0)
    while i < len(tok):
        t = tok[i]
        if t in "MLCZ":
            cmd = t; i += 1
            if cmd == "Z":
                if cur: subs.append(cur); cur = []
                continue
        if cmd == "M":
            if cur: subs.append(cur)
            pos = (float(tok[i]), float(tok[i+1])); cur = [pos]; i += 2; cmd = "L"
        elif cmd == "L":
            pos = (float(tok[i]), float(tok[i+1])); cur.append(pos); i += 2
        elif cmd == "C":
            x1, y1, x2, y2, x, y = map(float, tok[i:i+6]); i += 6
            x0, y0 = pos
            for k in range(1, steps + 1):
                u = k / steps; b = 1 - u
                cur.append((b**3*x0 + 3*b*b*u*x1 + 3*b*u*u*x2 + u**3*x, b**3*y0 + 3*b*b*u*y1 + 3*b*u*u*y2 + u**3*y))
            pos = (x, y)
    if cur: subs.append(cur)
    return subs

# gjeometria
PJ = A["pjeset"]
allx = [x for p in PJ for s in parse(p["d"]) for x, y in s]
ally = [y for p in PJ for s in parse(p["d"]) for x, y in s]
MINX, MAXX, MINY, MAXY = min(allx), max(allx), min(ally), max(ally)
SS = 2
AW = 760
S = AW / (MAXX - MINX)
AH = round((MAXY - MINY) * S)
AX0, AY0 = (W - AW) // 2, 530
def tp(q): return ((q[0] - MINX) * S * SS + 6 * SS, (q[1] - MINY) * S * SS + 6 * SS)
CW, CH = (AW + 12) * SS, (AH + 12) * SS

# faqja e shkronjave (statike)
base = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
for p in PJ:
    m = Image.new("1", (CW, CH), 0)
    subs = [[tp(q) for q in s] for s in parse(p["d"])]
    for s in subs:
        t = Image.new("1", (CW, CH), 0); ImageDraw.Draw(t).polygon(s, fill=1); m = ImageChops.logical_xor(m, t)
    base.paste(hexa(FACE), (0, 0), m)
    d = ImageDraw.Draw(base)
    for s in subs: d.line(s + [s[0]], fill=hexa(EDGE), width=2 * SS, joint="curve")

# radha e vizatimit: A..Z, Ç, Ë (me pikat bashkë me Ë)
order = list(range(0, 21)) + list(range(23, 28)) + [28, 29, 21, 22]
strips = []
for idx in order:
    for s in PJ[idx]["strips"]:
        pts = [tp(q) for q in s]
        Ls = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
        Lmm = sum(math.dist(a, b) for a, b in zip(s, s[1:]))
        strips.append((pts, Ls, Lmm, idx))
SUM_MM = sum(s[2] for s in strips)
print("strips", len(strips), "sum mm", round(SUM_MM, 1), "total", TOTAL_M)

T0, T1 = 0.35, 6.4
cum, acc = [], 0.0
for s in strips:
    cum.append((acc, acc + s[2])); acc += s[2]

def partial(pts, Ls, f):
    if f >= 1: return pts
    tgt = f * sum(Ls); out = [pts[0]]; run = 0.0
    for (a, b), l in zip(zip(pts, pts[1:]), Ls):
        if run + l >= tgt:
            u = (tgt - run) / l if l else 0
            out.append((a[0] + (b[0]-a[0])*u, a[1] + (b[1]-a[1])*u)); return out
        out.append(b); run += l
    return out

def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def hy(t, a, b): return ease((t - a) / (b - a))
def fade(lay, al):
    if al < 1: lay.putalpha(lay.getchannel("A").point(lambda v: int(v * al)))
    return lay
def text(img, xy, s, f, fill, al=1.0, anchor="ls", spacing=0.0):
    if al <= 0: return
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if spacing:
        x, y = xy
        for c in s:
            d.text((x, y), c, font=f, fill=fill, anchor="l" + anchor[1]); x += f.getlength(c) + spacing
    else:
        d.text(xy, s, font=f, fill=fill, anchor=anchor)
    img.alpha_composite(fade(lay, al))
def pill(img, box, bg, label, f, fg, al=1.0):
    if al <= 0: return
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=(y1 - y0) / 2, fill=bg)
    d.text(((x0 + x1) / 2, (y0 + y1) / 2 + 1), label, font=f, fill=fg, anchor="mm")
    img.alpha_composite(fade(lay, al))

# shenja K (si te Reel-i i mëparshëm: nga marka/shenja_K.svg, e thjeshtuar)
svg = (R / "marka/shenja_K.svg").read_text(encoding="utf-8")
def shenja(h):
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    k = 4; sc = h * k / vb[3]
    size = (round(vb[2] * sc), round(vb[3] * sc))
    f = lambda q: ((q[0] - vb[0]) * sc, (q[1] - vb[1]) * sc)
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    dd = re.search(r'<path d="([^"]+)"', svg).group(1)
    poly = [f(q) for q in parse(dd)[0]]
    ImageDraw.Draw(im).polygon(poly, fill=FACE)
    ImageDraw.Draw(im).line(poly + [poly[0]], fill=EDGE, width=round(3.2 * sc), joint="curve")
    lines = Image.new("RGBA", size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lines)
    for pts in re.findall(r'<polyline points="([^"]+)"', svg):
        q = [f(tuple(map(float, xy.split(",")))) for xy in pts.split()]
        dl.line(q, fill=LED, width=round(11 * sc), joint="curve")
    im = Image.alpha_composite(im, lines.filter(ImageFilter.GaussianBlur(7 * sc)))
    im = Image.alpha_composite(im, lines)
    return im.resize((size[0] // k, size[1] // k), Image.LANCZOS)
K = shenja(60)

def kuadri(i):
    t = i / FPS
    img = Image.new("RGBA", (W, H), hexa(NAVY))
    # koka (e plotë që në kuadrin e parë: grepi në sekondën e parë)
    img.alpha_composite(K, (84, 236))
    text(img, (84 + K.width + 16, 283), "KONTURA", BC8(40), DRITE, 1, "ls", 0.08 * 40)
    pill(img, (760, 241, 996, 289), LED, "LLOGARITËS LED", BC8(24), NAVY)
    f1 = BC8(104)
    text(img, (84, 400), "Sa metra ", f1, DRITE)
    text(img, (84 + f1.getlength("Sa metra "), 400), "LED", f1, LED)
    text(img, (84 + f1.getlength("Sa metra LED "), 400), "për", f1, DRITE)
    text(img, (84, 494), "gjithë alfabetin?", f1, DRITE)
    # shkronjat + shiritat
    can = base.copy()
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    gl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); dg = ImageDraw.Draw(gl)
    pos_mm = (t - T0) / (T1 - T0) * SUM_MM
    led_mm = 0.0
    for (pts, Ls, Lmm, idx), (c0, c1) in zip(strips, cum):
        if pos_mm <= c0: continue
        f = min(1.0, (pos_mm - c0) / (c1 - c0)) if c1 > c0 else 1.0
        led_mm += Lmm * f
        q = partial(pts, Ls, f)
        if len(q) > 1:
            dl.line(q, fill=hexa(LED), width=round(6 * S * SS), joint="curve")
            dg.line(q, fill=hexa(LED), width=round(16 * S * SS), joint="curve")
    glow = fade(gl.filter(ImageFilter.GaussianBlur(6 * SS)), 0.9)
    can = Image.alpha_composite(can, glow)
    crisp = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); crisp.paste(hexa("#FFE58A"), (0, 0), lay.getchannel("A"))
    can = Image.alpha_composite(can, crisp)
    can = can.resize((CW // SS, CH // SS), Image.LANCZOS)
    img.alpha_composite(can, (AX0 - 6, AY0 - 6))
    led_m = TOTAL_M if t >= T1 else led_mm / 1000 * TOTAL_M / (SUM_MM / 1000)
    # nënshkrimi
    y_c = AY0 + AH + 46
    text(img, (84, y_c), "A–Z + Ç Ë · shkronja 20 cm · rregulli i paracaktuar", B6(30), GRI)
    # numëruesi
    text(img, (84, y_c + 50), "LED GJITHSEJ", BC6(32), GRI, 1, "ls", 3)
    fj = JB(100)
    s_num = nf(led_m)
    text(img, (84, y_c + 150), s_num, fj, LED)
    text(img, (84 + fj.getlength(s_num) + 12, y_c + 150), "m", BC8(80), LED)
    r1, r2 = hy(t, 6.7, 7.2), hy(t, 7.3, 7.8)
    text(img, (580, y_c + 92 + 16 * (1 - r1)), "me %d %% rezervë: %s m" % (REZ, nf(ME_REZ)), B6(34), DRITE, r1)
    text(img, (580, y_c + 144 + 16 * (1 - r2)), "%d rrotulla prej 5 m" % RROT, B6(34), DRITE, r2)
    a_c = hy(t, 8.3, 8.8); dyc = 16 * (1 - a_c)
    pill(img, (84, 1404 + dyc, 560, 1462 + dyc), LED, "Shkruani SHKRONJA në DM", BC8(36), NAVY, a_c)
    text(img, (996, 1444 + dyc), "@kontura.al", B6(28), DRITE, a_c * 0.85, "rs")
    return img.convert("RGB")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        for tt in (0.0, 3.0, 11.0):
            kuadri(int(tt * FPS)).save(R / ("prev_%04.1f.png" % tt))
        sys.exit()
    N = int(KOHA * FPS)
    for i in range(N):
        kuadri(i).save(FR / ("f%04d.png" % i))
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(FR / "f%04d.png"),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
                    "-movflags", "+faststart", str(OUT)], check=True)
    kuadri(int(11.0 * FPS)).save(R / "reel_alfabeti_kopertina.png")
    print("ok", N, "kuadro |", nf(TOTAL_M), "m |", nf(ME_REZ), "m |", RROT, "rrotulla |", NSH, "shirita")
