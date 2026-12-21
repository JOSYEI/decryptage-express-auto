#!/usr/bin/env python3
"""Fabrique le Short à partir de brief.json (même recette que les Shorts publiés à la main).
Sortie : out/<horodatage>-short/{video.mp4,cover.jpg,meta.json}. Code 0 aussi si « skip »."""
import asyncio, glob, hashlib, json, math, os, re, shutil, subprocess as sp, sys, time, urllib.parse, urllib.request, datetime as dt
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
UA = "DecryptageExpress/1.0 (https://decryptageexpress.com)"
FONT = os.environ.get("FONT") or "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
os.environ["FONT"] = FONT
if not os.path.exists(FONT):
    FONT = os.environ["FONT"] = os.path.join(os.getcwd(), "Poppins-Bold.ttf")
    urllib.request.urlretrieve("https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf", FONT)

b = json.load(open("brief.json"))
if b.get("status") != "ok":
    print("rien à produire"); sys.exit(0)

# 1) voix
async def tts():
    import edge_tts
    c = edge_tts.Communicate(b["voix"], "fr-FR-DeniseNeural", rate="+8%", boundary="WordBoundary",
                             proxy=os.environ.get("HTTPS_PROXY"))
    w = []
    with open("vo_full.mp3", "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio": f.write(ch["data"])
            elif ch["type"] == "WordBoundary": w.append([ch["text"], ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7])
    json.dump(w, open("vo_full.json", "w"), ensure_ascii=False)
    return w
words = asyncio.run(tts())

def resserrer(words, pause=0.20):
    """Supprime les silences de la voix de synthèse (>0.3 s entre mots) : voix fluide, sans coupures."""
    import numpy as np
    SR = 44100
    raw = sp.check_output(["ffmpeg", "-v", "error", "-i", "vo_full.mp3", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"])
    a = np.frombuffer(raw, dtype=np.float32)
    groups, cur = [], [0]
    for i in range(1, len(words)):
        if words[i][1] - words[i - 1][2] > 0.3: groups.append(cur); cur = []
        cur.append(i)
    groups.append(cur)
    out, new, t = [], [None] * len(words), 0.0
    for gi, g in enumerate(groups):
        s0 = max(0.0, words[g[0]][1] - 0.04); e0 = words[g[-1]][2] + 0.06
        if gi == len(groups) - 1: e0 = len(a) / SR
        out.append(a[int(s0 * SR):int(e0 * SR)])
        for i in g:
            new[i] = [words[i][0], t + words[i][1] - s0, t + words[i][2] - s0]
        t += (e0 - s0)
        if gi < len(groups) - 1:
            out.append(np.zeros(int(pause * SR), dtype=np.float32)); t += pause
    y = np.concatenate(out)
    p = sp.Popen(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-b:a", "128k", "vo_full.mp3"], stdin=sp.PIPE)
    p.communicate(y.tobytes())
    json.dump(new, open("vo_full.json", "w"), ensure_ascii=False)
    return new

words = resserrer(words)
TOTAL = words[-1][2] + 1.4
if not 12 <= TOTAL <= 24:
    print(f"durée {TOTAL:.1f}s hors 12–24 s : abandon"); json.dump({"status": "skip"}, open("brief.json", "w")); sys.exit(0)
NS = int(math.ceil(TOTAL / 1.5))

# 2) images neuves (lieux/objets, jamais de personnes), dédoublonnées
used_p = os.path.join(ROOT, "used_images.json")
used = set(json.load(open(used_p))) if os.path.exists(used_p) else set()
FALLBACK = ["Stade_de_France", "Parc_des_Princes", "Stade_Vélodrome", "Roland-Garros_(stadium)", "Accor_Arena", "Paris", "Marseille", "Lyon",
            "Bordeaux", "Toulouse", "Lille", "Nice", "Palais_des_sports", "Football_pitch", "Rugby_union", "Olympic_Games", "Tour_de_France",
            "Stade_Pierre-Mauroy", "Allianz_Riviera", "Groupama_Stadium", "Stade_Geoffroy-Guichard", "Stade_de_la_Beaujoire", "Stade_Bollaert-Delelis"]
os.makedirs("imgs", exist_ok=True)

JUNK = re.compile(r"logo|map|diagram|flag|seal|coat[ _]of[ _]arms|chart|icon|signature|graph|table|banner"
                    r"|screenshot|montage|collage|plan|schema|drawing|poster|stamp", re.I)


MOTS = re.compile(r"stade|stadium|arena|football|rugby|tennis|basket|pitch|terrain|tribune|virage|support"
                  r"|match|coupe|cup|troph|goal|ballon|salle|hall|gymnase|circuit|piste|court|olympic|olympique"
                  r"|uefa|fifa|ligue|league|club|equipe|team|ville|city|finale|final|champion", re.I)


def get(url):
    for a in range(4):
        try:
            r = urllib.request.Request(url, headers={"User-Agent": UA})
            return urllib.request.urlopen(r, timeout=40).read()
        except Exception:
            time.sleep(5 + 5 * a)
    return None

def personne(lang, page):
    j = get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(page)}")
    if not j: return False
    t = (json.loads(j).get("extract") or "")[:240].lower()
    return bool(re.search(r"\b(né le|née le|born|footballeur|footballeuse|joueur|joueuse|rugbyman|judoka|athlète|tennisman|sportif|politician|homme politique|actor|acteur|chanteur)\b", t))

n = 0
for p in list(b.get("pages_wikipedia", [])) + FALLBACK:
    if n >= NS: break
    for lang in ("fr", "en"):
        j = get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(p)}")
        if not j: continue
        d = json.loads(j)
        if personne(lang, p): break
        th = (d.get("thumbnail") or {}).get("source") or ""
        u = (d.get("originalimage") or {}).get("source") or th
        if not u or re.search(r"logo|crest|ecusson|blason|montage|collage|map_|_map|plan_|schema", u, re.I): break
        data = None
        for cand in (u, th):
            if not cand: continue
            try:
                data = urllib.request.urlopen(urllib.request.Request(cand, headers={"User-Agent": UA}), timeout=20).read()
                break
            except Exception:
                continue
        if not data: break
        if not data or len(data) < 15000: break
        h = hashlib.md5(data).hexdigest()
        if h in used: break
        out = f"imgs/{n:02d}.jpg"; open(out, "wb").write(data)
        try:
            w, hh = Image.open(out).size
        except Exception:
            os.remove(out); break
        if w < 600 or hh < 400: os.remove(out); break
        used.add(h); n += 1
        break
if n == 0:
    print("aucune image exploitable"); json.dump({"status": "skip"}, open("brief.json", "w")); sys.exit(0)
for k in range(n, NS):  # pas assez de visuels : on réutilise ceux du sujet, jamais un autre club
    shutil.copyfile(f"imgs/{k % n:02d}.jpg", f"imgs/{k:02d}.jpg")

# 3) config : fins de phrases + chips calés sur la voix
tokens = b["voix"].split()
ends = []
if len(tokens) == len(words):
    ends = [i for i, t in enumerate(tokens) if re.search(r"[.!?…]$", t)]
else:
    ends = [i for i in range(len(words) - 1) if words[i + 1][1] - words[i][2] > 0.35]
brk = [e for e in ends if e < len(words) - 1]
starts = [0] + [e + 1 for e in ends if e + 1 < len(words)]
chips = []
for i, (s, label) in enumerate(zip(starts, b.get("chips", []))):
    t0 = words[s][1] + 0.1
    nxt = words[starts[i + 1]][1] if i + 1 < len(starts) else words[-1][1]
    if i == len(starts) - 1: continue  # la dernière phrase (appel à commenter) n'a pas d'étiquette
    chips.append([round(t0, 2), round(max(t0 + 1.8, nxt - 0.3), 2), label[:24]])
json.dump({"brk": brk, "chips": chips, "cta": round(words[starts[-1]][1], 2)}, open("cfg.json", "w"), ensure_ascii=False)

# 4) audio + vidéo
sp.check_call([sys.executable, os.path.join(HERE, "audio5.py")])
sp.check_call([sys.executable, os.path.join(HERE, "v5_auto.py")])

# 5) couverture 9:16, même traitement que la vidéo
import numpy as np
W, H = 1080, 1920
src = sorted(glob.glob("imgs/*.jpg"))[0]
im = Image.open(src).convert("RGB"); r = max(W / im.width, H / im.height)
im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1)); l = (im.width - W) // 2; t = (im.height - H) // 2
im = im.crop((l, t, l + W, t + H))
a = np.asarray(im).astype(np.float32); lum = a.mean(axis=2, keepdims=True)
a = a * 0.35 + lum * 0.65
a = a * np.array([0.72, 0.86, 1.06]) + np.array([6, 14, 30])
g = np.clip((np.linspace(0, 1, H)[:, None] - 0.30) / 0.70, 0, 1) ** 1.3 * 0.88
a = a * 0.78 * (1 - g[:, :, None])
im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
d = ImageDraw.Draw(im)
F = lambda s: ImageFont.truetype(FONT, s)
def fit(txt, size):
    while d.textlength(txt, font=F(size)) > 940 and size > 60: size -= 6
    return size
def c(t, y, s, fill, st=6):
    s = fit(t, s); d.text((W // 2, y), t, font=F(s), fill=fill, anchor="mm", stroke_width=st, stroke_fill=(0, 0, 0))
d.rounded_rectangle((76, 95, 87, 113), radius=3, fill=(34, 211, 238))
d.text((102, 96), "DÉCRYPTAGE", font=F(34), fill=(255, 255, 255, 240), anchor="lm")
w1 = d.textlength("DÉCRYPTAGE", font=F(34))
d.text((114 + w1, 96), "EXPRESS", font=F(34), fill=(34, 211, 238), anchor="lm")
d.text((102, 134), "L'ACTU SPORT SANS BLABLA", font=F(17), fill=(255, 255, 255, 125), anchor="lm")
cv = (b.get("couverture") or ["À LA UNE", "", ""]) + ["", "", ""]
for txt, y, col in zip(cv[:3], (820, 1000, 1180), ((255, 255, 255), (34, 211, 238), (230, 45, 55))):
    if txt: c(txt.upper(), y, 170, col)
c((b.get("couverture_sous_titre") or "").upper(), 1330, 48, (255, 255, 255), 4)
d.text((W // 2, 1812), "Images : Wikimedia Commons (licences libres)", font=F(21), fill=(255, 255, 255, 110), anchor="mm")

# 6) dossier de sortie compatible publish.py
od = os.path.join("out", dt.datetime.utcnow().strftime("%Y%m%d-%H%M") + "-short"); os.makedirs(od, exist_ok=True)
shutil.copy("out.mp4", os.path.join(od, "video.mp4")); im.convert("RGB").save(os.path.join(od, "cover.jpg"), quality=92)
json.dump({"title": b["titre"][:100], "description": b["description"], "tags": b["tags"][:490], "pinned_comment": b["commentaire_epingle"]},
          open(os.path.join(od, "meta.json"), "w"), ensure_ascii=False)
json.dump(sorted(used), open(used_p, "w"))
hp = os.path.join(ROOT, "sport_history.json"); hist = json.load(open(hp)) if os.path.exists(hp) else []
hist.append({"date": dt.datetime.utcnow().isoformat(), "sujet": b["sujet"], "titre": b["titre"]}); json.dump(hist, open(hp, "w"), ensure_ascii=False, indent=1)
print("VIDEO PRETE", od, f"{TOTAL:.1f}s")
