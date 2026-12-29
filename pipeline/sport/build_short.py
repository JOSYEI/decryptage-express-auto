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
TOTAL = words[-1][2] + 2.6  # modèle Ramos : fin de voix + 2,6 s (bouton S'ABONNER et cloche)
DMIN, DMAX = float(os.environ.get("DUREE_MIN", "20")), float(os.environ.get("DUREE_MAX", "48"))
if not DMIN <= TOTAL <= DMAX:
    print(f"durée {TOTAL:.1f}s hors {DMIN:.0f}–{DMAX:.0f} s : abandon"); json.dump({"status": "skip"}, open("brief.json", "w")); sys.exit(0)
sys.path.insert(0, HERE)
import images
SC = float(os.environ.setdefault("SC", "1.5"))  # durée d'affichage d'une image (s), lue aussi par v5_auto.py
NS = int(math.ceil(TOTAL / SC))

# 2) images neuves, dédoublonnées : d'abord les PERSONNES et ÉQUIPES du sujet (photos et vidéos
#    sous licence libre de Wikimedia Commons, recadrées sur les visages), puis les lieux en complément.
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

sport = "football" if re.search(r"foot|ligue|premier league|liga|serie a|bundesliga", json.dumps(b, ensure_ascii=False), re.I) else None
n, CREDITS = images.collecter(b, NS, used, "imgs", sport)
print(f"images : {n} du sujet (personnes et équipes)")
lieux = list(b.get("pages_wikipedia", [])) + (FALLBACK if n < 4 else [])
for p in lieux:
    if n >= NS: break
    for lang in ("fr", "en"):
        j = get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(p)}")
        if not j: continue
        d = json.loads(j)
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
        CREDITS.append(f"Wikipédia : {p}")
        break
if n == 0:
    print("aucune image exploitable"); json.dump({"status": "skip"}, open("brief.json", "w")); sys.exit(0)
# Montage calé sur la voix : à chaque instant, on montre la personne ou l'équipe dont on parle.
qui = json.load(open("imgs/qui.json")) if os.path.exists("imgs/qui.json") else {}
noms = list(b.get("personnes") or []) + list(b.get("equipes") or [])
pools = {nm: [f for f in sorted(qui) if qui[f] == nm] for nm in noms}
autres = [f"{k:02d}.jpg" for k in range(n) if f"{k:02d}.jpg" not in qui]
if noms and any(pools.values()):
    defaut = next(nm for nm in noms if pools[nm])
    def cle(nm):  # mots qui désignent l'entité dans la voix (nom de famille, nom du club)
        return {w.lower() for w in re.findall(r"[\wÀ-ÿ]{4,}", nm) if w.lower() not in ("football", "club")}
    cles = {nm: cle(nm) for nm in noms}
    pos = {nm: 0 for nm in noms}; plan = []
    for k in range(NS):
        t = (k + 0.6) * SC
        actuel, vu = defaut, -99.0  # la personne principale, sauf si une autre vient d'être citée (< 4 s)
        for w in words:
            if w[1] > t: break
            for nm in noms:
                if pools[nm] and re.sub(r"\W", "", w[0]).lower() in cles[nm]: actuel, vu = nm, w[1]
        if t - vu > 4.0: actuel = defaut
        pool = pools[actuel] or autres or pools[defaut]
        if actuel != defaut and autres and k % 4 == 3: pool = autres  # respiration : stade, compétition
        if len(set(pool)) < 4:  # trop peu de photos : une image sur deux montre le club ou le lieu, jamais la même en boucle
            reste = [x for x in sorted(qui) if x not in pool] + [x for x in autres if x not in qui]
            if reste and k % 2: pool = reste
        f = pool[pos.get(actuel, 0) % len(pool)]; pos[actuel] = pos.get(actuel, 0) + 1
        if plan and plan[-1] == f and len(pool) > 1:
            f = pool[pos[actuel] % len(pool)]; pos[actuel] += 1
        plan.append(f)
    os.makedirs("imgs_plan", exist_ok=True)
    for k, f in enumerate(plan):
        shutil.copyfile(f"imgs/{f}", f"imgs_plan/{k:02d}.jpg")
    json.dump({f"{k:02d}.jpg": qui.get(f, "") for k, f in enumerate(plan)}, open("imgs_plan/qui_plan.json", "w"), ensure_ascii=False)
    shutil.rmtree("imgs"); os.rename("imgs_plan", "imgs")
    print("montage :", [qui.get(f, "lieu") for f in plan])
else:
    for k in range(n, NS):  # pas assez de visuels : on réutilise ceux du sujet, jamais un autre club
        shutil.copyfile(f"imgs/{k % n:02d}.jpg", f"imgs/{k:02d}.jpg")

# 3) config : fins de phrases + chips calés sur la voix
tokens = [t for t in re.sub(r"\s+([:;!?»])", r"\1", b["voix"].replace("« ", "«")).split() if re.search(r"\w", t)]
norm = lambda x: re.sub(r"\W", "", x.lower())
ends, pauses, j, ok, cit = [], [], 0, True, False
for i, w in enumerate(words):  # la voix regroupe parfois plusieurs mots (« 26 ans ») : alignement progressif
    cible, acc, last = norm(w[0]), "", None
    while j < len(tokens) and len(acc) < len(cible):
        acc += norm(tokens[j]); last = tokens[j]; j += 1
        cit = (cit or "«" in last) and "»" not in last  # dans une citation, « ! » ne termine pas la phrase
    if acc != cible or last is None:
        ok = False; break
    if re.search(r"[.!?…]»?$", last) and not cit: ends.append(i)
    elif re.search(r"[.!?…]$", last): pauses.append(i)
    elif re.search(r"[:,;»]$", last) or (j < len(tokens) and tokens[j].startswith("«")): pauses.append(i)
if not ok:
    print("alignement voix/texte impossible : coupures sur les silences")
    ends = [i for i in range(len(words) - 1) if words[i + 1][1] - words[i][2] > 0.35]; pauses = []
brk = sorted({e for e in ends + pauses if e < len(words) - 1})
starts = [0] + [e + 1 for e in ends if e + 1 < len(words)]
# Carte d'information des premières secondes (score, montant, date…), comme « 40 - 34 » dans la vidéo Ramos.
carte = b.get("carte") if isinstance(b.get("carte"), dict) and (b.get("carte") or {}).get("grand") else None
carte_fin = min(6.0, max(3.5, words[min(len(words) - 1, 12)][1])) if carte else 0
chips = []
for i, (s, label) in enumerate(zip(starts, b.get("chips", []))):
    if i == len(starts) - 1: continue  # la dernière phrase (appel à s'abonner) n'a pas d'étiquette
    t0 = max(words[s][1] + 0.1, carte_fin + 0.35 if carte else 0)
    nxt = words[starts[i + 1]][1] if i + 1 < len(starts) else words[-1][1]
    if nxt - 0.3 - t0 < 1.5: continue
    chips.append([round(t0, 2), round(nxt - 0.3, 2), label[:24].upper()])
json.dump({"brk": brk, "chips": chips, "cta": round(words[starts[-1]][1], 2), "carte": carte, "carte_fin": round(carte_fin, 2)},
          open("cfg.json", "w"), ensure_ascii=False)

# 4) audio + vidéo
sp.check_call([sys.executable, os.path.join(HERE, "audio5.py")])
sp.check_call([sys.executable, os.path.join(HERE, "v5_auto.py")])

# 5) couverture 9:16 — modèle Ramos : photo assombrie, cadre cyan centré, surtitre, NOM / VS / NOM, sous-titre orange
W, H = 1080, 1920
plan_qui = json.load(open("imgs/qui_plan.json")) if os.path.exists("imgs/qui_plan.json") else {}
principal = (b.get("personnes") or [""])[0]
src = next((os.path.join("imgs", f) for f, nm in sorted(plan_qui.items()) if nm == principal), sorted(glob.glob("imgs/*.jpg"))[0])
im = Image.open(src).convert("RGB"); r = max(W / im.width, H / im.height)
im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1)); l = (im.width - W) // 2; t = int((im.height - H) * 0.3)
im = ImageEnhance.Brightness(im.crop((l, t, l + W, t + H))).enhance(0.45).convert("RGBA")
F = lambda s: ImageFont.truetype(FONT, s)
ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(ov).rectangle((90, 600, 990, 1380), fill=(4, 14, 36, 185))
im = Image.alpha_composite(im, ov); d = ImageDraw.Draw(im)
d.rectangle((90, 600, 990, 1380), outline=(34, 211, 238), width=6)
def c(t, y, s, fill, st=6, mx=800):
    while d.textlength(t, font=F(s)) > mx and s > 14: s -= 6
    d.text((W // 2, y), t, font=F(s), fill=fill, anchor="mm", stroke_width=st, stroke_fill=(0, 0, 0))
c("DÉCRYPTAGE EXPRESS", 195, 46, (34, 211, 238), 2)
c((b.get("surtitre") or b.get("competition") or "SPORT").upper(), 690, 70, (255, 255, 255), 3)
cv = (b.get("couverture") or ["À LA UNE", "", ""]) + ["", "", ""]
for txt, y, col in zip(cv[:3], (850, 1020, 1190), ((255, 255, 255), (230, 45, 55), (255, 255, 255))):
    if txt: c(txt.upper(), y, 90 if len(txt) <= 3 else 150, col)
c((b.get("couverture_sous_titre") or "").upper(), 1310, 46, (255, 190, 60), 3)

# 6) dossier de sortie compatible publish.py
od = os.path.join("out", dt.datetime.utcnow().strftime("%Y%m%d-%H%M") + "-short"); os.makedirs(od, exist_ok=True)
shutil.copy("out.mp4", os.path.join(od, "video.mp4")); im.convert("RGB").save(os.path.join(od, "cover.jpg"), quality=92)
desc = b["description"].rstrip() + "\n\nCrédits images (Wikimedia Commons, licences libres) :\n" + "\n".join("• " + c for c in CREDITS[:15])
json.dump({"title": b["titre"][:100], "description": desc[:4900], "tags": b["tags"][:490], "pinned_comment": b["commentaire_epingle"]},
          open(os.path.join(od, "meta.json"), "w"), ensure_ascii=False)
json.dump(sorted(used), open(used_p, "w"))
hp = os.path.join(ROOT, "sport_history.json"); hist = json.load(open(hp)) if os.path.exists(hp) else []
hist.append({"date": dt.datetime.utcnow().isoformat(), "sujet": b["sujet"], "titre": b["titre"]}); json.dump(hist, open(hp, "w"), ensure_ascii=False, indent=1)
print("VIDEO PRETE", od, f"{TOTAL:.1f}s")
