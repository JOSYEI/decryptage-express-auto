import json, math, glob, os, subprocess as sp
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from multiprocessing import Pool

W, H, FPS = 1080, 1920, 24
SC = float(os.environ.get('SC', '2.4'))  # une image toutes les 2,4 s : le temps de reconnaître la personne
words = json.load(open('vo_full.json'))
VOE = words[-1][2]
TOTAL = VOE + 1.4
NF = int(TOTAL * FPS)
CFG = json.load(open('cfg.json'))
FB = os.environ.get('FONT') or '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'

CY = (34, 211, 238)
WH = (255, 255, 255)
RD = (230, 45, 55)
INK = (6, 12, 26)
MARGIN = 76
MAXW = W - 2 * MARGIN
SUB_Y = 1385
CTA_Y = 1110

order = sorted(glob.glob('imgs/*.jpg'))
NS = int(math.ceil(TOTAL / SC))
order = order[:NS]
_c = {}


def img(k):
    if k not in _c:
        im = Image.open(order[k]).convert('RGB')
        r = max(2200 / im.height, 1250 / im.width)
        r = min(r, 1.0) if im.height > 2200 else r
        _c[k] = im.resize((int(im.width * r), int(im.height * r)), Image.BILINEAR)
    return _c[k]


def fo(s):
    return ImageFont.truetype(FB, s)


def ease(x):
    x = max(0, min(1, x))
    return 1 - (1 - x) ** 3


yy = np.linspace(0, 1, H)[:, None]
vig = 1 - 0.5 * np.abs(np.linspace(-1, 1, W))[None, :] ** 2 * 0.55 - 0.4 * (np.abs(yy * 2 - 1) ** 2)
vig = np.clip(vig, 0.4, 1)[:, :, None].astype(np.float32)
grad = (np.clip((yy[:, 0] - 0.42) / 0.58, 0, 1) ** 1.5 * 0.92)[:, None, None].astype(np.float32)
top = (np.clip((0.26 - yy[:, 0]) / 0.26, 0, 1) ** 1.4 * 0.55)[:, None, None].astype(np.float32)


def photo(T):
    """Photo d'actualité : couleurs naturelles, légèrement teintée, assombrie vers le bas pour que le texte tienne."""
    k = min(int(T / SC), NS - 1)
    lt = T - k * SC
    a = lt / SC
    im = img(k)
    zin = k % 2 == 0
    z = 1.0 + 0.14 * (a if zin else 1 - a) + 0.05 * ease(1 - lt / 0.12)
    ch = min(im.height, im.width * H / W) / z
    cw = ch * W / H
    dirs = [(0.45, 0.12), (0.55, 0.18), (0.5, 0.1), (0.45, 0.2), (0.55, 0.15)]  # cadrage centré, haut de l'image (visages)
    fx, fy = dirs[k % 5]
    fx = fx + (0.5 - fx) * 0.4 * a
    px = (im.width - cw) * fx
    py = (im.height - ch) * fy
    c = im.crop((int(px), int(py), int(px + cw), int(py + ch))).resize((W, H), Image.BILINEAR)
    arr = np.asarray(c).astype(np.float32)
    lum = arr.mean(axis=2, keepdims=True)
    arr = arr * 0.85 + lum * 0.15
    arr = arr * np.array([0.94, 0.97, 1.03]) + np.array([2, 4, 10])
    arr = arr * 0.9 * vig * (1 - grad * 0.95) * (1 - top)
    fl = ease(1 - lt / 0.1) * 0.18
    arr = arr + fl * 255
    return np.clip(arr, 0, 255).astype(np.uint8)


def pill(d, cx, cy, w, h, fill, outline=None, wd=4):
    d.rounded_rectangle((cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2), radius=h // 2,
                        fill=fill, outline=outline, width=wd if outline else 0)


def header(d, T):
    d.rectangle((0, 0, int(W * min(1, T / TOTAL)), 7), fill=CY)
    x, y = MARGIN, 104
    d.rounded_rectangle((x, y - 9, x + 11, y + 9), radius=3, fill=CY)
    f1, f2 = fo(34), fo(17)
    d.text((x + 26, y - 8), "DÉCRYPTAGE", font=f1, fill=(255, 255, 255, 240), anchor='lm')
    w1 = d.textlength("DÉCRYPTAGE", font=f1)
    d.text((x + 38 + w1, y - 8), "EXPRESS", font=f1, fill=CY, anchor='lm')
    d.text((x + 26, y + 30), "L'ACTU SPORT SANS BLABLA", font=f2, fill=(255, 255, 255, 125), anchor='lm')


COL = [(230, 45, 55), (34, 211, 238), (255, 170, 60)]
WID = [(a, b, t, COL[i % 3]) for i, (a, b, t) in enumerate(CFG['chips'])]


def widget(d, T):
    for s, e, label, col in WID:
        if s <= T < e + 0.3:
            p = min(ease((T - s) / 0.3), ease((e + 0.3 - T) / 0.22) if T > e else 1)
            off = int((1 - p) * -70)
            fs = 40
            while d.textlength(label, font=fo(fs)) > MAXW - 120:
                fs -= 2
            f = fo(fs)
            w = int(d.textlength(label, font=f)) + 116
            cy = 320 + off
            pill(d, W // 2, cy, w, 82, (8, 16, 36, 215), col + (235,), 3)
            d.ellipse((W // 2 - w // 2 + 34, cy - 11, W // 2 - w // 2 + 56, cy + 11), fill=col)
            d.text((W // 2 + 14, cy), label, font=f, fill=(255, 255, 255, 245), anchor='mm')


brk = set(CFG['brk'])
chunks = []
cur = []
for i, w in enumerate(words):
    cur.append(i)
    if i in brk or sum(len(words[j][0]) for j in cur) + len(cur) >= 15:
        chunks.append(cur)
        cur = []
if cur:
    chunks.append(cur)


def wrap(c, f, d):
    lines, line = [], []
    sp_ = d.textlength(' ', font=f)
    x = 0
    for j in c:
        wd = d.textlength(words[j][0], font=f)
        if line and x + wd > MAXW:
            lines.append(line)
            line, x = [], 0
        line.append(j)
        x += wd + sp_
    if line:
        lines.append(line)
    return lines


def subtitle(d, T):
    for ci, c in enumerate(chunks):
        s = words[c[0]][1] - 0.05
        e = words[c[-1]][2] + 0.14
        if ci + 1 < len(chunks) and c[-1] not in brk:
            e = max(e, words[chunks[ci + 1][0]][1] - 0.02)
        if not (s <= T < e):
            continue
        pop = 1 + 0.08 * ease(1 - (T - s) / 0.13)
        fs = int(84 * pop)
        f = fo(fs)
        lines = wrap(c, f, d)
        while len(lines) > 3 and fs > 56:
            fs -= 4
            f = fo(fs)
            lines = wrap(c, f, d)
        lh = int(fs * 1.18)
        y0 = SUB_Y - (len(lines) - 1) * lh // 2
        sp_ = d.textlength(' ', font=f)
        for li, line in enumerate(lines):
            widths = [d.textlength(words[j][0], font=f) for j in line]
            total = sum(widths) + sp_ * (len(line) - 1)
            x = W // 2 - total / 2
            for j, wd in zip(line, widths):
                on = words[j][1] - 0.06 <= T <= words[j][2] + 0.10
                d.text((x, y0 + li * lh), words[j][0], font=f,
                       fill=CY if on else WH, anchor='lm',
                       stroke_width=7, stroke_fill=(0, 0, 0, 235))
                x += wd + sp_
        return


def cta(d, T):
    s = max(0.0, VOE - 2.6)
    if T < s:
        return
    lt = T - s
    p = ease(lt / 0.4)
    cy = CTA_Y
    w = int(660 * p)
    if w < 120:
        return
    pill(d, W // 2, cy, w, 140, (230, 45, 55, 250))
    d.text((W // 2 - 34, cy), "S'ABONNER", font=fo(62), fill=WH, anchor='mm')
    bx = W // 2 + 246
    d.ellipse((bx - 44, cy - 44, bx + 44, cy + 44), fill=WH)
    d.pieslice((bx - 19, cy - 26, bx + 19, cy + 11), 180, 360, fill=INK)
    d.polygon([(bx - 19, cy - 7), (bx + 19, cy - 7), (bx + 25, cy + 13), (bx - 25, cy + 13)], fill=INK)
    d.ellipse((bx - 6, cy + 13, bx + 6, cy + 25), fill=INK)
    k = ease((lt - 1.4) / 0.35)
    if 0 < k < 1:
        d.ellipse((W // 2 - 60 - 90 * k, cy - 60 - 90 * k, W // 2 + 60 + 90 * k, cy + 60 + 90 * k),
                  outline=(255, 255, 255, int(220 * (1 - k))), width=5)


def footer(d):
    d.text((W // 2, 1745), "Images : Wikimedia Commons (licences libres)", font=fo(21),
           fill=(255, 255, 255, 110), anchor='mm')


def frame(n):
    T = n / FPS
    im = Image.fromarray(photo(T))
    d = ImageDraw.Draw(im, 'RGBA')
    if T > VOE + 0.1:
        d.rectangle((0, 0, W, H), fill=(0, 0, 0, int(130 * ease((T - VOE - 0.1) / 0.4))))
    header(d, T)
    widget(d, T)
    subtitle(d, T)
    cta(d, T)
    if T > VOE + 0.15:
        d.text((W // 2, CTA_Y + 124), "Nouveau décryptage chaque jour", font=fo(30),
               fill=(255, 255, 255, int(210 * ease((T - VOE - 0.15) / 0.35))), anchor='mm')
    footer(d)
    return np.asarray(im).tobytes()


if __name__ == '__main__':
    # Make Free limite les fichiers à 5 Mio. Conserver le rendu HD pour l’API directe.
    # Débit calculé sur la durée : un Short de 50 s doit tenir lui aussi sous 5 Mio (marge de 8 %).
    kb = int(min(1320, 5242880 * 8 * 0.92 / TOTAL / 1000 - 96))
    limit = [] if os.getenv('YT_REFRESH_TOKEN') else ['-maxrate', f'{kb}k', '-bufsize', f'{2 * kb}k']
    p = sp.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                  '-r', str(FPS), '-i', '-', '-i', 'audio5.wav', '-c:v', 'libx264', '-preset', 'medium',
                  '-crf', '21', *limit, '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '96k' if limit else '192k',
                  '-movflags', '+faststart', '-shortest', 'out.mp4'], stdin=sp.PIPE)
    with Pool(2) as pool:
        for b in pool.imap(frame, range(NF), chunksize=6):
            p.stdin.write(b)
    p.stdin.close()
    if p.wait():
        raise RuntimeError('Encodage vidéo impossible')
    if limit and os.path.getsize('out.mp4') > 5242880:
        raise RuntimeError('Short trop volumineux pour Make')
    print('done', TOTAL, NS)
