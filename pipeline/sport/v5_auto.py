# Rendu vidéo « modèle Ramos » : copie fidèle de pipeline/templates/v5.py (vidéo de référence du 01/12/2026,
# « XV de France : Thomas Ramos cash sur son accrochage avec Eben Etzebeth »). Ne pas changer l'habillage
# sans accord : bandeau centré, carte d'information, étiquettes, gros sous-titres au centre, bouton S'ABONNER.
import json, math, glob, os, subprocess as sp, numpy as np
from PIL import Image, ImageDraw, ImageFont
from multiprocessing import Pool
W, H, FPS = 1080, 1920, 24
SC = float(os.environ.get('SC', '1.5'))  # une image toutes les 1,5 s, comme la vidéo Ramos
words = json.load(open('vo_full.json'))
VOE = words[-1][2]; TOTAL = VOE + 2.6
NF = int(TOTAL * FPS)
CFG = json.load(open('cfg.json'))
FB = os.environ.get('FONT') or '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
def fo(s): return ImageFont.truetype(FB, s)
CY = (34, 211, 238); WH = (255, 255, 255); NAVY = (8, 16, 38); RD = (230, 45, 55); OR = (255, 170, 60)
order = sorted(glob.glob('imgs/*.jpg'))
NS = len(order)  # chaque image une seule fois, réparties sur toute la durée
SC = TOTAL / NS
_c = {}
def img(k):
    if k not in _c:
        im = Image.open(order[k]).convert('RGB'); r = max(2200 / im.height, 1250 / im.width)
        r = min(r, 1.0) if im.height > 2200 else r
        _c[k] = im.resize((int(im.width * r), int(im.height * r)), Image.BILINEAR)
    return _c[k]
def ease(x): x = max(0, min(1, x)); return 1 - (1 - x) ** 3
yy = np.linspace(0, 1, H)[:, None]
vig = (1 - 0.55 * np.abs(np.linspace(-1, 1, W))[None, :] ** 2 * 0.6 - 0.35 * (np.abs(yy * 2 - 1) ** 2))
vig = np.clip(vig, 0.35, 1)[:, :, None].astype(np.float32)
# Trajectoires du modèle ; pour une photo de personne, on reste dans le haut de l'image (le visage).
DIRS = [(0.2, 0.8), (0.8, 0.2), (0.5, 0.5), (0.3, 0.3), (0.7, 0.7)]
DIRS_P = [(0.35, 0.04), (0.65, 0.0), (0.5, 0.06), (0.4, 0.0), (0.6, 0.05)]
QUI = json.load(open('imgs/qui_plan.json')) if os.path.exists('imgs/qui_plan.json') else {}
def photo(T):
    k = min(int(T / SC), NS - 1); lt = T - k * SC; a = lt / SC
    im = img(k)
    zin = k % 2 == 0
    z = 1.0 + 0.16 * (a if zin else 1 - a) + 0.06 * ease(1 - lt / 0.12)  # petit coup de zoom à chaque coupe
    ch = min(im.height, im.width * H / W) / z; cw = ch * W / H
    fx, fy = (DIRS_P if QUI.get(os.path.basename(order[k])) else DIRS)[k % 5]
    fx = fx + (0.5 - fx) * 0.4 * a
    px = (im.width - cw) * fx; py = (im.height - ch) * fy
    c = im.crop((int(px), int(py), int(px + cw), int(py + ch))).resize((W, H), Image.BILINEAR)
    arr = np.asarray(c).astype(np.float32) * 0.72 * vig
    fl = ease(1 - lt / 0.1) * 0.35  # flash blanc à chaque coupe
    arr = arr + fl * 255
    return np.clip(arr, 0, 255).astype(np.uint8)
def pill(d, cx, cy, w, h, fill, outline=None, r=None, wd=4):
    d.rounded_rectangle((cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2), radius=r or h // 2, fill=fill, outline=outline, width=wd if outline else 0)
def tx(d, t, xy, s, fill, stroke=0): d.text(xy, t, font=fo(s), fill=fill, anchor='mm', stroke_width=stroke, stroke_fill=(0, 0, 0))
def fit(d, t, s, mx):
    while d.textlength(t, font=fo(s)) > mx and s > 20: s -= 4
    return s
# Carte d'information du début (score, montant, date…) puis une étiquette par phrase.
COL = [RD, CY, OR]
WID = []
carte = CFG.get('carte') or {}
if carte.get('grand'):
    WID.append((0.3, CFG.get('carte_fin', 4.8), 'carte', (carte['grand'], carte.get('ligne', ''), carte.get('petite', ''))))
for i, (s, e, label) in enumerate(CFG.get('chips', [])):
    WID.append((s, e, 'chip', (label, COL[i % 3])))
def widget(d, T):
    for s, e, kind, a in WID:
        if s <= T < e + 0.25:
            lt = T - s; inn = ease(lt / 0.35); out = ease((e + 0.25 - T) / 0.25) if T > e else 1
            p = min(inn, out); off = int((1 - p) * -120); cx = W // 2; cy = 520 + off
            if kind == 'carte':
                pill(d, cx, cy + 60, 900, 330, (10, 24, 60, 235), CY, r=50)
                tx(d, a[0], (cx, cy + 30), fit(d, a[0], 170, 820), WH, 3)
                tx(d, a[1], (cx, cy + 135), fit(d, a[1], 40, 820), CY); tx(d, a[2], (cx, cy + 190), fit(d, a[2], 30, 820), (170, 190, 230))
            else:
                fs_ = 58
                while d.textlength(a[0], font=fo(fs_)) > 780: fs_ -= 4
                f = fo(fs_); w = int(d.textlength(a[0], font=f)) + 90
                pill(d, cx, cy + 60, w, 120, (10, 24, 60, 235), a[1], r=60)
                d.ellipse((cx - w // 2 + 28, cy + 48, cx - w // 2 + 52, cy + 72), fill=a[1])
                tx(d, a[0], (cx + 14, cy + 60), fs_, WH)
            return
# Sous-titres : groupes de 2-3 mots en majuscules, mot prononcé en cyan, fin de phrase = fin du sous-titre.
brk = set(CFG['brk'])
chunks = []; cur = []
for i, w in enumerate(words):
    cur.append(i)
    if i in brk or sum(len(words[j][0]) for j in cur) + len(cur) >= 15:
        chunks.append(cur); cur = []
if cur: chunks.append(cur)
def subtitle(d, T):
    for ci, c in enumerate(chunks):
        s = words[c[0]][1] - 0.05
        e = words[c[-1]][2] + 0.12
        if ci + 1 < len(chunks) and (c[-1] not in brk): e = max(e, words[chunks[ci + 1][0]][1] - 0.02)
        if s <= T < e:
            txt = ' '.join(words[j][0] for j in c).upper()
            fs = 122
            while d.textlength(txt, font=fo(fs)) > 960: fs -= 6
            pop = 1 + 0.12 * ease(1 - (T - s) / 0.15)
            f = fo(int(fs * pop)); cx, cy = W // 2, 1010
            tot = d.textlength(txt, font=f); x = cx - tot / 2
            sp_ = d.textlength(' ', font=f)
            for j in c:
                t = words[j][0].upper(); on = words[j][1] <= T < words[j][2] + 0.05
                d.text((x, cy), t, font=f, fill=CY if on else WH, anchor='lm', stroke_width=9, stroke_fill=(0, 0, 0))
                x += d.textlength(t, font=f) + sp_
            return
def cta(d, T):
    s = CFG.get('cta', VOE - 2.0)
    if T < s: return
    lt = T - s; cx = W // 2; y = 1330
    pill(d, cx, y, 720, 160, RD); tx(d, "S'ABONNER", (cx - 30, y), 70, WH)
    bx = cx + 300; d.ellipse((bx - 46, y - 46, bx + 46, y + 46), fill=WH)
    d.pieslice((bx - 20, y - 28, bx + 20, y + 12), 180, 360, fill=NAVY); d.polygon([(bx - 20, y - 8), (bx + 20, y - 8), (bx + 27, y + 14), (bx - 27, y + 14)], fill=NAVY); d.ellipse((bx - 6, y + 14, bx + 6, y + 26), fill=NAVY)
    k = ease((lt - 1.5) / 0.3)
    if 0 < k < 1: d.ellipse((cx - 70 - 70 * k, y - 70 * k, cx + 70 + 70 * k, y + 70 * k), outline=WH, width=5)
def header(d):
    tx(d, 'DÉCRYPTAGE EXPRESS', (W // 2, 150), 44, CY, 2); d.line((W // 2 - 250, 185, W // 2 + 250, 185), fill=CY, width=3)
    tx(d, "Images : Wikimedia Commons (licences libres)", (W // 2, 1780), 24, (200, 210, 230))
def frame(n):
    T = n / FPS
    im = Image.fromarray(photo(T)); d = ImageDraw.Draw(im, 'RGBA')
    header(d); widget(d, T); subtitle(d, T); cta(d, T)
    return np.asarray(im).tobytes()
if __name__ == '__main__':
    # Make (offre gratuite) refuse les fichiers de plus de 5 Mio : débit plafonné selon la durée (marge de 8 %).
    kb = int(min(1320, 5242880 * 8 * 0.92 / TOTAL / 1000 - 96))
    limit = [] if os.getenv('YT_REFRESH_TOKEN') else ['-maxrate', f'{kb}k', '-bufsize', f'{2 * kb}k']
    p = sp.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', 'audio5.wav',
                  '-c:v', 'libx264', '-preset', 'medium', '-crf', '21', *limit, '-pix_fmt', 'yuv420p',
                  '-c:a', 'aac', '-b:a', '96k' if limit else '192k', '-movflags', '+faststart', '-shortest', 'out.mp4'], stdin=sp.PIPE)
    with Pool(2) as pool:
        for b in pool.imap(frame, range(NF), chunksize=6): p.stdin.write(b)
    p.stdin.close()
    if p.wait(): raise RuntimeError("Échec du rendu ffmpeg")
    if limit and os.path.getsize('out.mp4') > 5242880: raise RuntimeError('Short trop volumineux pour Make')
    print('done', TOTAL, NS)
