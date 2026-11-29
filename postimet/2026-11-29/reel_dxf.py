"""Reel 1080x1920, 30 fps: «Ju erdhi një DXF nga klienti?»
Pjesët dhe pozicionet vijnë nga motori i Optimizim Kompozimesh (te-dhena/nest_KONTURA_mix_2440.json);
skripti vetëm i animon. Pa zë."""
import json, math, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter
import imageio_ffmpeg

R = Path("/tmp/km")
D = json.loads((R / "te-dhena/nest_KONTURA_mix_2440.json").read_text(encoding="utf-8"))
P = D["permbledhja"]
PJESET = D["fletet"][0]
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/km/reel_dxf.mp4")
FR = R / "frames"; FR.mkdir(exist_ok=True)

W, H, FPS, KOHA = 1080, 1920, 30, 10.5
G1, G2, KREM, VERD, ERR = "#1B5847", "#144335", "#F6F3E7", "#FFC400", "#0C1411"
OK = "#17754E"

F = R / "fonts"
_fc = {}
def font(n, s, w=None):
    key = (n, s, w)
    if key not in _fc:
        f = ImageFont.truetype(str(F / n), s)
        if w: f.set_variation_by_axes([w])
        _fc[key] = f
    return _fc[key]
BC8 = lambda s: font("BarlowCondensed-ExtraBold.ttf", s)
BC6 = lambda s: font("BarlowCondensed-SemiBold.ttf", s)
B5 = lambda s: font("Barlow-Medium.ttf", s)
B6 = lambda s: font("Barlow-SemiBold.ttf", s)
JB = lambda s: font("JetBrainsMono[wght].ttf", s, 700)

def nf(v, d):
    return ("%.*f" % (d, v)).replace(".", ",")

def parse(d, steps=14):
    tok = re.findall(r"[MLCZ]|-?\d*\.?\d+(?:e-?\d+)?", d)
    subs, cur, i, cmd = [], [], 0, None
    pos = (0.0, 0.0)
    while i < len(tok):
        t = tok[i]
        if t in "MLCZ":
            cmd = t; i += 1
            if cmd == "Z":
                if cur: subs.append(cur); cur = []
                continue
        if cmd == "M":
            if cur: subs.append(cur)
            pos = (float(tok[i]), float(tok[i + 1])); cur = [pos]; i += 2; cmd = "L"
        elif cmd == "L":
            pos = (float(tok[i]), float(tok[i + 1])); cur.append(pos); i += 2
        elif cmd == "C":
            x1, y1, x2, y2, x, y = map(float, tok[i:i + 6]); i += 6
            x0, y0 = pos
            for k in range(1, steps + 1):
                u = k / steps; a = 1 - u
                cur.append((a**3*x0 + 3*a*a*u*x1 + 3*a*u*u*x2 + u**3*x,
                            a**3*y0 + 3*a*a*u*y1 + 3*a*u*u*y2 + u**3*y))
            pos = (x, y)
    if cur: subs.append(cur)
    return subs

SS = 2
SX0, SY0, SWpx = 84, 772, 912
S = SWpx / P["L"]
SHpx = round(P["W"] * S)
def tp(pt): return (pt[0] * S * SS, pt[1] * S * SS)

pjeset = []
for p in PJESET:
    subs = [[tp(q) for q in s] for s in parse(p["d"])]
    pjeset.append({"subs": subs})

fill_mask = Image.new("1", (SWpx * SS, SHpx * SS), 0)
for p in pjeset:
    m = Image.new("1", fill_mask.size, 0)
    for s in p["subs"]:
        t = Image.new("1", fill_mask.size, 0)
        ImageDraw.Draw(t).polygon(s, fill=1)
        m = ImageChops.logical_xor(m, t)
    fill_mask = ImageChops.logical_or(fill_mask, m)
fill_L = fill_mask.convert("L")

def partial(s, frac):
    loop = s + [s[0]]
    L = sum(math.dist(a, b) for a, b in zip(loop, loop[1:]))
    target, acc, out = L * frac, 0.0, [loop[0]]
    for a, b in zip(loop, loop[1:]):
        d = math.dist(a, b)
        if acc + d >= target:
            u = (target - acc) / d if d else 0
            out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)); break
        out.append(b); acc += d
    return out

def shenja(h):
    svg = (R / "marka/shenja_K.svg").read_text()
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    k = 4; sc = h * k / vb[3]
    size = (round(vb[2] * sc), round(vb[3] * sc))
    f = lambda q: ((q[0] - vb[0]) * sc, (q[1] - vb[1]) * sc)
    base = Image.new("RGBA", size, (0, 0, 0, 0))
    d = re.search(r'<path d="([^"]+)"', svg).group(1)
    poly = [f(q) for q in parse(d)[0]]
    ImageDraw.Draw(base).polygon(poly, fill="#2B3742")
    ImageDraw.Draw(base).line(poly + [poly[0]], fill="#8FA3B5", width=round(3.2 * sc), joint="curve")
    lines = Image.new("RGBA", size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lines)
    for pts in re.findall(r'<polyline points="([^"]+)"', svg):
        q = [f(tuple(map(float, xy.split(",")))) for xy in pts.split()]
        dl.line(q, fill="#FFD23F", width=round(11 * sc), joint="curve")
    glow = lines.filter(ImageFilter.GaussianBlur(7 * sc))
    base = Image.alpha_composite(base, glow); base = Image.alpha_composite(base, lines)
    return base.resize((size[0] // k, size[1] // k), Image.LANCZOS)
K = shenja(60)

def ease(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def hy(t, a, b): return ease((t - a) / (b - a))

def fade(lay, alpha):
    if alpha < 1:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
    return lay

def text(img, xy, s, f, fill, alpha=1.0, anchor="ls", spacing=0.0):
    if alpha <= 0: return
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if spacing:
        x, y = xy
        if anchor[0] == "r":
            x -= sum(f.getlength(c) + spacing for c in s) - spacing
        for c in s:
            d.text((x, y), c, font=f, fill=fill, anchor="l" + anchor[1]); x += f.getlength(c) + spacing
    else:
        d.text(xy, s, font=f, fill=fill, anchor=anchor)
    img.alpha_composite(fade(lay, alpha))

def pill(img, box, bg, label, f, fg, alpha=1.0, outline=None):
    if alpha <= 0: return
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=(y1 - y0) / 2, fill=bg, outline=outline, width=2 if outline else 0)
    d.text(((x0 + x1) / 2, (y0 + y1) / 2 + 1), label, font=f, fill=fg, anchor="mm")
    img.alpha_composite(fade(lay, alpha))

def hexa(c, a=255):
    c = c.lstrip("#"); return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a)

CHIPS = ["VIJA", "HARQE", "RRATHË", "ELIPSA", "POLILINJA", "SPLINE", "BLLOQE"]
fchip = BC6(32)
chip_boxes, x, y = [], 84, 612
for c in CHIPS:
    w = fchip.getlength(c) + 44
    if x + w > 996: x, y = 84, y + 60
    chip_boxes.append((x, y, x + w, y + 48)); x += w + 12

N_PJESE = P["cope"]; SHFR = P["shfrytezimi_%"]; DMIN = P["minGap"]
TR0, TRD, STAG = 1.2, 1.7, 0.055

def kuadri(i):
    t = i / FPS
    img = Image.new("RGBA", (W, H), hexa(G1))
    a_k = hy(t, 0.0, 0.35)
    if a_k > 0:
        img.alpha_composite(fade(K.copy(), a_k), (84, 246))
    text(img, (84 + K.width + 16, 290), "KONTURA", BC8(40), KREM, a_k, "ls", 0.08 * 40)
    pill(img, (700, 250, 996, 296), VERD, "OPTIMIZIM KOMPOZIMESH", BC8(24), ERR, a_k)
    dy = 24 * (1 - a_k)
    text(img, (84, 440 + dy), "Ju erdhi një", BC8(112), KREM, a_k)
    text(img, (84, 556 + dy), "DXF", BC8(112), VERD, a_k)
    text(img, (84 + BC8(112).getlength("DXF "), 556 + dy), "nga klienti?", BC8(112), KREM, a_k)
    for j, (c, b) in enumerate(zip(CHIPS, chip_boxes)):
        a = hy(t, 0.8 + j * 0.22, 1.1 + j * 0.22)
        pill(img, b, hexa(G2), c, fchip, KREM, a, outline=hexa(KREM, 110))
    a_sh = hy(t, 0.6, 1.0)
    if a_sh > 0:
        sh = Image.new("RGBA", (SWpx * SS, SHpx * SS), hexa(G2))
        a_fill = hy(t, 4.0, 4.8)
        if a_fill > 0:
            col = Image.new("RGBA", sh.size, hexa(KREM))
            sh.paste(col, (0, 0), fill_L.point(lambda v: int(v * a_fill)))
        a_line = 1 - hy(t, 4.6, 5.2)
        if a_line > 0:
            d = ImageDraw.Draw(sh)
            for n, p in enumerate(pjeset):
                fr = max(0.0, min(1.0, (t - TR0 - n * STAG) / TRD))
                if fr <= 0: continue
                for s in p["subs"]:
                    pts = s + [s[0]] if fr >= 1 else partial(s, fr)
                    if len(pts) > 1:
                        d.line(pts, fill=hexa(VERD, int(255 * a_line)), width=3 * SS, joint="curve")
        sh = sh.resize((SWpx, SHpx), Image.LANCZOS)
        img.alpha_composite(fade(sh, a_sh), (SX0, SY0))
        ImageDraw.Draw(img).rectangle((SX0 - 1, SY0 - 1, SX0 + SWpx, SY0 + SHpx), outline=hexa(KREM, int(90 * a_sh)), width=2)
    y_c = SY0 + SHpx + 46
    a1 = hy(t, 1.6, 2.0) * (1 - hy(t, 4.0, 4.3))
    text(img, (84, y_c), "Segmentet bashkohen vetë në konture të mbyllura", B5(30), KREM, a1)
    a2 = hy(t, 4.4, 4.8)
    text(img, (84, y_c), "Fletë 244 × 122 cm · distanca 1 cm", B5(30), KREM, a2)
    a_ok = hy(t, 7.0, 7.3)
    pill(img, (806, y_c - 33, 996, y_c + 9), OK, "NË RREGULL", BC8(26), "#FFFFFF", a_ok)
    u = hy(t, 5.0, 6.8)
    cols = [(84, "PJESË", "%d" % round(N_PJESE * u)),
            (360, "SHFRYTËZIMI", nf(SHFR * u, 1) + " %"),
            (668, "DISTANCA REALE MIN.", nf(DMIN * u, 2) + " mm")]
    a_n = hy(t, 4.9, 5.2)
    for x0, lab, val in cols:
        text(img, (x0, 1318), lab, BC6(26), KREM, a_n * 0.8, "ls", 1.5)
        text(img, (x0, 1384), val, JB(52), VERD, a_n)
    a_c = hy(t, 7.8, 8.3)
    dyc = 16 * (1 - a_c)
    pill(img, (84, 1416 + dyc, 540, 1476 + dyc), VERD, "Shkruani DXF në DM", BC8(38), ERR, a_c)
    text(img, (996, 1456 + dyc), "@kontura.al", B6(28), KREM, a_c * 0.85, "rs")
    return img.convert("RGB")

if __name__ == "__main__":
    only = sys.argv[2] if len(sys.argv) > 2 else None
    if only == "preview":
        for tt in (0.6, 3.0, 4.6, 9.5):
            kuadri(int(tt * FPS)).save(R / ("prev_%04.1f.png" % tt))
        sys.exit()
    N = int(KOHA * FPS)
    for i in range(N):
        kuadri(i).save(FR / ("f%04d.png" % i))
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(FR / "f%04d.png"),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
                    "-movflags", "+faststart", str(OUT)], check=True)
    kuadri(int(9.5 * FPS)).save(R / "reel_dxf_kopertina.png")
    print("ok", N, "kuadro |", N_PJESE, "pjesë |", nf(SHFR, 1), "% |", nf(DMIN, 2), "mm")
