#!/usr/bin/env python3
"""Images d'actualité pour les Shorts sport : d'abord les PERSONNES et ÉQUIPES du sujet, puis les lieux.

Sources : Wikidata (photo officielle P18, catégorie Commons P373) et Wikimedia Commons
(photos et vidéos sous licence libre, utilisables sur une chaîne monétisée avec crédit).
Les vidéos (ex. une interview publiée sous CC BY) sont découpées en images fixes.
Les homonymes sont écartés : un fichier dont la description parle d'un autre sport est refusé.
"""
import hashlib, json, os, re, subprocess as sp, time, urllib.error, urllib.parse, urllib.request

UA = "DecryptageExpress/1.0 (https://decryptageexpress.com)"
SPORTS = {
    "football": r"football|footballeur|soccer|ligue 1|premier league",
    "rugby": r"rugby|rugbyman|top 14|xv de france",
    "tennis": r"tennis",
    "basket": r"basket|nba",
    "handball": r"handball",
    "cyclisme": r"cycliste|cyclisme|tour de france",
}
IMG = re.compile(r"\.(jpe?g)$", re.I)
VID = re.compile(r"\.(webm|ogv)$", re.I)
JUNK = re.compile(r"logo|crest|ecusson|blason|map|diagram|flag|seal|chart|icon|signature|graph|table|"
                  r"screenshot|montage|collage|schema|drawing|poster|stamp|progress|platzierung|ticket|shop|store|boutique|graffiti|museum|musée", re.I)


def get(url, binary=False):
    """Requête Wikimedia avec relances patientes : en cas de limite de débit (429), on attend plus longtemps."""
    for a in range(6):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40).read()
            return r if binary else json.loads(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep((15 if e.code == 429 else 4) * (a + 1))
        except Exception:
            time.sleep(4 * (a + 1))
    return None


def sport_de(txt):
    txt = (txt or "").lower()
    return {s for s, rx in SPORTS.items() if re.search(rx, txt)}


def entite(nom, sport_sujet=None):
    """Retrouve l'entité Wikidata d'une personne/équipe sportive (évite les homonymes)."""
    r = get("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "wbsearchentities", "format": "json", "language": "fr", "uselang": "fr", "search": nom, "limit": 8}))
    for c in (r or {}).get("search", []):
        desc = c.get("description", "")
        sp_ = sport_de(desc)
        if not sp_ and not re.search(r"entraîneur|sportif|joueur|joueuse|club|équipe|athlète|pilote|champion", desc, re.I):
            continue
        if sport_sujet and sp_ and sport_sujet not in sp_:
            continue
        e = get(f"https://www.wikidata.org/wiki/Special:EntityData/{c['id']}.json")
        if not e:
            continue
        cl = e["entities"][c["id"]]["claims"]
        wiki = ((e["entities"][c["id"]].get("sitelinks") or {}).get("frwiki") or {}).get("title")
        val = lambda p: [x["mainsnak"]["datavalue"]["value"] for x in cl.get(p, []) if "datavalue" in x["mainsnak"]]
        return {"id": c["id"], "nom": c.get("label", nom), "desc": desc, "sports": sp_,
                "p18": val("P18"), "cat": (val("P373") or [None])[0], "frwiki": wiki}
    return None


def fiche(nom, sport=None, n=1500):
    """Contexte encyclopédique (Wikipédia fr) d'une personnalité ou d'un club : parcours, club, chiffres."""
    ent = entite(nom, sport)
    if not ent or not ent.get("frwiki"):
        return None
    r = get("https://fr.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "prop": "extracts", "explaintext": 1, "titles": ent["frwiki"]}))
    for p in ((r or {}).get("query") or {}).get("pages", {}).values():
        t = re.sub(r"\s+", " ", p.get("extract") or "")
        # début (qui est-ce) + passages récents (saison en cours), là où sont les infos utiles au sujet
        recent = " ".join(x for x in re.split(r"(?<=[.!?]) ", t) if re.search(r"20(2[4-9]|3\d)", x))
        return {"media": "Wikipédia (fiche de contexte)", "titre": ent["frwiki"], "texte": (t[:n] + " … " + recent[-n:]).strip()}
    return None


def fichiers_categorie(cat):
    r = get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "categorymembers", "gcmtitle": "Category:" + cat,
        "gcmtype": "file", "gcmlimit": 80, "prop": "imageinfo", "iiprop": "url|size|extmetadata",
        "iiextmetadatafilter": "ImageDescription|LicenseShortName|Artist|DateTimeOriginal"}))
    out = []
    for p in ((r or {}).get("query") or {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        m = ii.get("extmetadata", {})
        v = lambda k: re.sub(r"<[^>]+>", "", (m.get(k) or {}).get("value", "")).strip()
        out.append({"titre": p["title"], "url": ii.get("url", "").split("?")[0], "w": ii.get("width", 0), "h": ii.get("height", 0),
                    "duree": ii.get("duration") or 0, "desc": v("ImageDescription"), "licence": v("LicenseShortName"),
                    "auteur": v("Artist")[:60], "date": v("DateTimeOriginal")[:10]})
    # les plus récents d'abord : l'actualité, pas les archives
    return sorted(out, key=lambda f: f["date"], reverse=True)


def info_fichier(nom):
    r = get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "titles": "File:" + nom, "prop": "imageinfo",
        "iiprop": "url|size|extmetadata", "iiextmetadatafilter": "LicenseShortName|Artist"}))
    for p in ((r or {}).get("query") or {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        m = ii.get("extmetadata", {})
        v = lambda k: re.sub(r"<[^>]+>", "", (m.get(k) or {}).get("value", "")).strip()
        return {"titre": p["title"], "url": ii.get("url", "").split("?")[0], "w": ii.get("width", 0), "h": ii.get("height", 0), "duree": 0,
                "desc": "", "licence": v("LicenseShortName"), "auteur": v("Artist")[:60], "date": ""}
    return None


def candidats(ent, personne, contexte=()):
    """Fichiers Commons d'une entité, filtrés (bon sport, bon nom, pas de logo/carte)."""
    nom = ent["nom"]
    fam = nom.split()[-1].lower()
    fs = [f for f in (info_fichier(x) for x in ent["p18"]) if f]
    cats = [ent["cat"]] if ent["cat"] else []
    if personne and nom != ent["cat"]:
        cats.append(nom)  # catégorie au nom exact (souvent partagée entre homonymes) : filtrée ci-dessous
    ctx = [c.lower() for c in contexte if len(c) >= 4 and c.lower() not in nom.lower()]
    for c in cats:
        partagee = c != ent["cat"]
        for f in fichiers_categorie(c):
            txt = (f["titre"] + " " + f["desc"]).lower()
            if partagee and not (sport_de(txt) & ent["sports"] or any(w in txt for w in ctx)):
                continue  # catégorie partagée entre homonymes : on exige le sport ou le club du sujet
            if JUNK.search(f["titre"]):
                continue
            if ent["sports"] and sport_de(txt) and not (sport_de(txt) & ent["sports"]):
                continue  # homonyme d'un autre sport (ex. Wesley Fofana rugbyman / footballeur)
            if personne and fam not in txt:
                continue
            fs.append(f)
    fs.sort(key=lambda f: 0 if VID.search(f["titre"]) else 1)
    vus, out = set(), []
    for f in fs:
        if f["url"] and f["url"] not in vus:
            vus.add(f["url"]); out.append(f)
    return out


def visages(chemin):
    """Visages détectés (x, y, l, h), du plus grand au plus petit. Liste vide si OpenCV absent."""
    try:
        import cv2
        cv2.CascadeClassifier
    except Exception:
        return None  # détection impossible : on ne juge pas l'image
    im = cv2.imread(chemin)
    if im is None:
        return []
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    cc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    fs = cc.detectMultiScale(g, 1.1, 6, minSize=(max(40, im.shape[0] // 14),) * 2)
    return sorted([tuple(map(int, f)) for f in fs], key=lambda f: -f[2] * f[3])


def recadrer(chemin, sorties):
    """Image large (16:9) → un plan vertical 9:16 par visage, centré sur la personne. Sinon image telle quelle."""
    from PIL import Image
    im = Image.open(chemin).convert("RGB")
    if im.width < im.height * 1.1:
        return [chemin]
    vs = (visages(chemin) or [])[:2]
    if not vs:
        return [chemin]
    out = []
    for i, (x, y, l, h) in enumerate(vs):
        ch = im.height; cw = int(ch * 9 / 16)
        if cw >= im.width:
            return [chemin]
        cx = x + l // 2
        g = max(0, min(im.width - cw, cx - cw // 2))
        o = sorties(i)
        im.crop((g, 0, g + cw, ch)).save(o, quality=92)
        out.append(o)
    return out


def images_video(f, n, dossier, prefixe):
    """Images fixes réparties dans une vidéo Commons (lecture à distance, sans tout télécharger)."""
    d = float(f.get("duree") or 0)
    if d < 20:
        return []
    out = []
    for i in range(n):
        t = d * (0.04 + 0.9 * i / max(1, n - 1))
        o = os.path.join(dossier, f"{prefixe}_{i:02d}.jpg")
        for essai in range(4):  # Wikimedia limite le débit (erreur 429) : on patiente puis on relance
            r = sp.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.1f}", "-user_agent", UA, "-i", f["url"],
                        "-frames:v", "1", "-q:v", "2", o], timeout=120, capture_output=True, text=True)
            if r.returncode == 0 or "429" not in r.stderr:
                break
            time.sleep(8 * (essai + 1))
        if r.returncode == 0 and os.path.exists(o) and os.path.getsize(o) > 20000:
            out += recadrer(o, lambda k, o=o: o.replace(".jpg", f"_p{k}.jpg"))
    return out


def telecharger(f, o):
    u = f["url"]
    if f["w"] > 2400:  # vignette de 2000 px : plus légère, largement suffisante en 1080x1920
        nom = u.rsplit("/", 1)[-1]
        u = u.replace("/commons/", "/commons/thumb/") + f"/2000px-{nom}"
    data = get(u, binary=True) or get(f["url"], binary=True)
    if not data or len(data) < 15000:
        return None
    open(o, "wb").write(data)
    return data


def empreinte(chemin):
    """Empreinte visuelle 64 bits : deux images qui se ressemblent ont des empreintes proches."""
    from PIL import Image
    p = list(Image.open(chemin).convert("L").resize((9, 8)).getdata())
    return sum((p[r * 9 + c] > p[r * 9 + c + 1]) << (r * 8 + c) for r in range(8) for c in range(8))


def collecter(brief, ns, used, dossier="imgs", sport=None):
    """Remplit imgs/00.jpg… : personnes d'abord, puis équipes, puis lieux. Retourne (n, crédits)."""
    from PIL import Image
    os.makedirs(dossier, exist_ok=True)
    groupes, credits = [], []
    for cle, personne in (("personnes", True), ("equipes", False)):
        for nom in brief.get(cle) or []:
            ent = entite(nom, sport)
            if not ent:
                print("images : entité introuvable :", nom); continue
            ctx = [w for e in brief.get("equipes") or [] for w in re.findall(r"\w+", e) if w.lower() not in ("football", "club", "fc")]
            fs = candidats(ent, personne, ctx + list(brief.get("mots_cles") or []))
            print(f"images : {ent['nom']} ({ent['desc']}) → {len(fs)} fichiers")
            groupes.append((ent, fs, personne, nom))
    for cat in brief.get("categories") or []:  # lieux liés au sujet (stades) : catégories Commons
        fs = [f for f in fichiers_categorie(cat) if not JUNK.search(f["titre"])]
        print(f"images : catégorie {cat} → {len(fs)} fichiers")
        groupes.append(({"nom": cat}, fs, False, ""))
    exclus = [x.lower() for x in brief.get("exclure") or []]
    groupes = [(e, [f for f in fs if not any(x in f["titre"].lower() for x in exclus)], p, n_) for e, fs, p, n_ in groupes]
    files = []
    for gi, (ent, fs, personne, nom) in enumerate(groupes):
        lot = []
        for f in fs:
            if len(lot) >= ns:
                break
            if VID.search(f["titre"]):
                for o in images_video(f, 3, dossier, f"v{gi}_{len(lot)}")[:1]:  # un seul plan par vidéo : jamais de doublon
                    lot.append((o, f, False, nom))
            elif IMG.search(f["titre"]) and min(f["w"], f["h"]) >= 500:
                lot.append((None, f, personne, nom))
        files.append(lot)
    # alternance personne / équipe pour un montage vivant
    ordre = []
    while any(files):
        for lot in files:
            if lot:
                ordre.append(lot.pop(0))
    n = 0
    qui = {}
    vues, sources = [], set()
    for o, f, visage, nom in ordre:
        if n >= ns:
            break
        if f["url"] in sources:
            continue
        dst = os.path.join(dossier, f"{n:02d}.jpg")
        if o:
            if not os.path.exists(o):
                continue
            data = open(o, "rb").read(); os.replace(o, dst)
        else:
            data = telecharger(f, dst)
            if not data:
                continue
            if visage:  # photo d'une personne : on garde seulement si un visage est visible, cadré sur lui
                if visages(dst) == []:
                    os.remove(dst); continue
                r = recadrer(dst, lambda k: dst.replace(".jpg", f"_r{k}.jpg"))
                if r[0] != dst:
                    os.replace(r[0], dst)
                    for x in r[1:]:
                        os.remove(x)
        h = hashlib.md5(data).hexdigest()
        try:
            w, hh = Image.open(dst).size
            Image.open(dst).convert("RGB").save(dst, quality=92)
        except Exception:
            os.remove(dst); continue
        if h in used or min(w, hh) < 500:
            os.remove(dst); continue
        e = empreinte(dst)
        if any(bin(e ^ v).count("1") <= 12 for v in vues):  # trop ressemblante à une image déjà prise
            os.remove(dst); continue
        vues.append(e); sources.add(f["url"])
        used.add(h); n += 1
        if nom:
            qui[os.path.basename(dst)] = nom
        c = f"{f['titre'].replace('File:', '')} — {f['auteur'] or 'auteur Commons'} ({f['licence']})"
        if c not in credits:
            credits.append(c)
    for x in os.listdir(dossier):
        if x.startswith("v") or "_r" in x:
            os.remove(os.path.join(dossier, x))
    json.dump(qui, open(os.path.join(dossier, "qui.json"), "w"), ensure_ascii=False)
    return n, credits
