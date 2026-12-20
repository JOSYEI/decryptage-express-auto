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
if not 16 <= TOTAL <= 26:
    print(f"durée {TOTAL:.1f}s hors 16–26 s : abandon"); json.dump({"status": "skip"}, open("brief.json", "w")); sys.exit(0)
NS = int(math.ceil(TOTAL / 1.5))

# 2) images neuves (lieux/objets, jamais de personnes), dédoublonnées
used_p = os.path.join(ROOT, "used_images.json")
used = set(json.load(open(used_p))) if os.path.exists(used_p) else set()
FALLBACK = ["Rugby_union", "Rugby_ball", "Rugby_union_scrum", "Terrain_de_rugby_à_XV", "Rugby_union_positions"]
os.makedirs("imgs", exist_ok=True)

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
pages = [b.get("page_couverture")] + list(b.get("pages_wikipedia", [])) + FALLBACK
for p in dict.fromkeys(x for x in pages if isinstance(x,str) and x.strip()):
    if n >= NS: break
    for lang in ("fr", "en"):
        j = get(f"https://{lang}.wikipedia.org/api/rest_v1/page/media-list/{urllib.parse.quote(p)}")
        if not j: continue
        if personne(lang, p): break
        for it in json.loads(j).get("items", []):
            if n >= NS: break
            ss = it.get("srcset") or []
            t = it.get("title", "")
            if it.get("type") != "image" or not ss or not t.lower().endswith((".jpg", ".jpeg")): continue
            u = ss[-1]["src"]; u = "https:" + u if u.startswith("//") else u
            d = get(u)
            if not d or len(d) < 40000: continue
            h = hashlib.md5(d).hexdigest()
            if h in used: continue
            out = f"imgs/{n:02d}.jpg"; open(out, "wb").write(d)
            try:
                w, hh = Image.open(out).size
            except Exception:
                os.remove(out); continue
            if w < 700 or hh < 700: os.remove(out); continue
            used.add(h); n += 1
        break
if 6 <= n < NS:
    # Réutiliser les plans rugby avec un mouvement différent plutôt que des photos hors sujet.
    for idx in range(n, NS):
        shutil.copyfile(f"imgs/{idx % n:02d}.jpg", f"imgs/{idx:02d}.jpg")
    n = NS
if n < NS:
    print(f"images insuffisantes ({n}/{NS})"); json.dump({"status": "skip"}, open("brief.json", "w")); sys.exit(0)

# 3) config : fins de phrases + chips calés sur la voix
tokens = b["voix"].split()
def _n(x): return re.sub(r"[^0-9a-zàâäçéèêëîïôöùûüÿœ]", "", x.lower())
_cum, tokend = 0, []
for t in tokens:
    _cum += len(_n(t)); tokend.append(_cum)
_c2, wcum = 0, []
for w_ in words:
    _c2 += len(_n(w_[0])); wcum.append(_c2)
ends = []
for i, t in enumerate(tokens):
    if re.search(r"[.!?…]$", t):  # fin de phrase alignée sur les lettres, indépendante du découpage des mots de la voix
        j = next((k for k, v in enumerate(wcum) if v >= tokend[i]), len(words) - 1)
        if j not in ends: ends.append(j)
brk = [e for e in ends if e < len(words) - 1]
starts = [0] + [e + 1 for e in ends if e + 1 < len(words)]
chips = []
for i, (s, label) in enumerate(zip(starts, b.get("chips", []))):
    t0 = words[s][1] + 0.1
    nxt = words[starts[i + 1]][1] if i + 1 < len(starts) else words[-1][1]
    if i == len(starts) - 1 or nxt-t0 < 0.55: continue  # la dernière phrase (appel à commenter) n'a pas d'étiquette
    chips.append([round(t0, 2), round(nxt - 0.08, 2), label[:24]])
ab = [i for i, w_ in enumerate(words) if _n(w_[0]).startswith("abonne")]
click = round(words[ab[-1]][1] + 0.15, 2) if ab else round(words[starts[-1]][1] + 1.2, 2)
cta_start = max(words[-1][2] - 3.2, min(words[starts[-1]][1], click - 0.95))
click = min(words[-1][2], max(cta_start + 0.7, click))
json.dump({"brk": brk, "chips": chips, "cta": round(cta_start, 2), "click": click}, open("cfg.json", "w"), ensure_ascii=False)

# 4) audio + vidéo
sp.check_call([sys.executable, os.path.join(HERE, "audio5.py")])
sp.check_call([sys.executable, os.path.join(HERE, "v5_auto.py")])

# 5) couverture 9:16
W, H = 1080, 1920
src = sorted(glob.glob("imgs/*.jpg"))[0]
im = Image.open(src).convert("RGB"); r = max(W / im.width, H / im.height)
im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1)); l = (im.width - W) // 2; t = (im.height - H) // 2
im = ImageEnhance.Brightness(im.crop((l, t, l + W, t + H))).enhance(0.45).convert("RGBA"); d = ImageDraw.Draw(im)
F = lambda s: ImageFont.truetype(FONT, s)
def fit(txt, size, mx=800):
    while d.textlength(txt, font=F(size)) > mx and size > 14: size -= 6
    return size
def c(t, y, s, fill, st=6, mx=800):
    s = fit(t, s, mx); d.text((W // 2, y), t, font=F(s), fill=fill, anchor="mm", stroke_width=st, stroke_fill=(0, 0, 0))
# style validé : cadre cerclé de cyan sur fond sombre, surtitre, 3 lignes, sous-titre, nom de la chaîne
ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); od_ = ImageDraw.Draw(ov)
od_.rectangle((90, 600, 990, 1380), fill=(4, 14, 36, 185)); im = Image.alpha_composite(im, ov); d = ImageDraw.Draw(im)
d.rectangle((90, 600, 990, 1380), outline=(34, 211, 238), width=6)
tl = (" ".join(b.get("couverture") or []) + " " + (b.get("titre") or "")).lower()
kick = "XV DE FRANCE" if any(k in tl for k in ("xv de france", "bleus", "france", "français")) else "RUGBY"
c(b.get("competition") or kick, 690, 70, (255, 255, 255), 3)
cv = (b.get("couverture") or ["À LA UNE", "", ""]) + ["", "", ""]
for txt, y, col in zip(cv[:3], (850, 1020, 1190), ((255, 255, 255), (230, 45, 55), (255, 255, 255))):
    if txt: c(txt.upper(), y, 90 if txt.upper()=="VS" else 150, col)
c((b.get("couverture_sous_titre") or "").upper(), 1310, 46, (255, 190, 60), 3)
c("DÉCRYPTAGE EXPRESS", 195, 46, (34,211,238), 2)

# 6) dossier de sortie compatible publish.py
od = os.path.join("out", dt.datetime.utcnow().strftime("%Y%m%d-%H%M") + "-short"); os.makedirs(od, exist_ok=True)
import subprocess as sp
def finish(cover, source, output):
    # Une seconde de couverture. Ajustement modéré du rythme, sans modifier la hauteur de la voix.
    duration = float(sp.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=duration","-of","csv=p=0",source]))
    speed = min(1.05,max(0.92,duration/25))
    length = min(26,1+duration/speed)
    filters = (f"[0:v]scale=1080:1920,setsar=1,format=yuv420p,setpts=PTS-STARTPTS[cover];"
               f"[1:v]setpts=(PTS-STARTPTS)/{speed},fps=24,setsar=1,format=yuv420p[body];"
               f"[cover][body]concat=n=2:v=1:a=0,fps=24,tpad=stop_mode=clone:stop_duration=0.1[v];"
               f"[1:a]atempo={speed},adelay=1000:all=1,apad[a]")
    sp.run(["ffmpeg","-v","error","-y","-loop","1","-framerate","24","-t","1","-i",cover,"-i",source,
            "-filter_complex",filters,"-map","[v]","-map","[a]","-t",str(length),"-c:v","libx264","-preset","veryfast",
            "-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart",output],check=True)
im.convert("RGB").save("cover-final.jpg", quality=94)
finish("cover-final.jpg", "out.mp4", "short-final.mp4")
shutil.copy("cover-final.jpg", os.path.join(od, "cover.jpg"))
shutil.copy("short-final.mp4", os.path.join(od, "video.mp4"))
json.dump({"title": b["titre"][:100], "description": b["description"], "tags": b["tags"][:490], "pinned_comment": b["commentaire_epingle"]},
          open(os.path.join(od, "meta.json"), "w"), ensure_ascii=False)
json.dump(sorted(used), open(used_p, "w"))
hp = os.path.join(ROOT, "sport_history.json"); hist = json.load(open(hp)) if os.path.exists(hp) else []
hist.append({"date": dt.datetime.utcnow().isoformat(), "sujet": b["sujet"], "titre": b["titre"]}); json.dump(hist, open(hp, "w"), ensure_ascii=False, indent=1)
print("VIDEO PRETE", od, f"{TOTAL:.1f}s")
