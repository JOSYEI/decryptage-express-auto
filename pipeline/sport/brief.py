#!/usr/bin/env python3
"""Veille sport (tendances Google France + presse) et rédaction via modèles gratuits, avec secours local sur GitHub Actions.
Règle absolue : on ne publie que si le sujet apparaît chez au moins 2 médias distincts ET si une seconde vérification passe,
uniquement à partir des extraits fournis (rien d'inventé). Sortie : brief.json."""
import json, os, re, sys, time, datetime as dt, urllib.request, urllib.error, urllib.parse, xml.etree.ElementTree as ET

import difflib, functools, subprocess, unicodedata
from sujets import mots, mots_sujet, articles_du_sujet, sujet_de_repli
import images
FEN = os.environ.get("FENETRE", "des dernières 24 heures")
HERE = os.path.dirname(os.path.abspath(__file__))
HIST = os.path.join(HERE, "..", "..", "sport_history.json")
now = dt.datetime.now(dt.timezone(dt.timedelta(hours=2 if dt.datetime.now(dt.timezone.utc).month in range(4, 11) else 1)))
FEEDS = [
    "https://news.google.com/rss/search?q=polémique+sport+français+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=polémique+football+ligue+1+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=polémique+rugby+top+14+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=polémique+judo+OR+tennis+OR+cyclisme+OR+natation+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=polémique+arbitrage+VAR+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=clash+OR+tension+OR+accuse+joueur+français+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=sanction+OR+suspension+OR+enquête+sport+France+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=scandale+OR+affaire+football+français+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=déclaration+choc+entraîneur+OR+joueur+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=PSG+OR+OM+OR+OL+OR+Monaco+polémique+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=équipe+de+France+polémique+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=basket+OR+handball+OR+volley+France+polémique+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=Jeux+olympiques+OR+athlétisme+France+polémique+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=fédération+française+polémique+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://www.bing.com/news/search?q=polémique+sport+français&format=rss&setlang=fr",
    "https://www.bing.com/news/search?q=football+polémique+France&format=rss&setlang=fr",
    "https://www.bing.com/news/search?q=rugby+OR+judo+OR+tennis+polémique+France&format=rss&setlang=fr",
    "https://rmcsport.bfmtv.com/rss/fil-sport/",
    "https://www.lemonde.fr/sport/rss_full.xml",
    "https://www.francetvinfo.fr/sports.rss",
    "https://www.20minutes.fr/feeds/rss-sport.xml",
    "https://www.ouest-france.fr/rss/une",
    "https://www.lefigaro.fr/rss/figaro_sport.xml",
    "https://www.liberation.fr/arc/outboundfeeds/rss-all/category/sports/?outputType=xml",
    "https://rmcsport.bfmtv.com/rss/football/",
    "https://news.google.com/rss/search?q=XV+de+France+polémique+OR+clash+OR+dénonce+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=tennis+OR+Formule+1+OR+basket+polémique+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=F1+OR+tennis+OR+basket+OR+cyclisme+polémique+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://www.bing.com/news/search?q=XV+de+France+polémique&format=rss&setlang=fr",
]
TENDANCES = "https://trends.google.fr/trending/rss?geo=FR"


def skip(why):
    json.dump({"status": "skip", "why": why}, open("brief.json", "w"), ensure_ascii=False)
    print("SKIP:", why)
    sys.exit(0)


def recent(d, heures=40):
    """Écarte les articles anciens ou sans date fiable de plus de 40 h (évite les mélanges de dates)."""
    if not d:
        return True
    try:
        import email.utils
        t = email.utils.parsedate_to_datetime(d)
        if t.tzinfo is None:
            t = t.replace(tzinfo=dt.timezone.utc)
        return (dt.datetime.now(dt.timezone.utc) - t).total_seconds() <= heures * 3600
    except Exception:
        return True


def lire(u):
    req = urllib.request.Request(urllib.parse.quote(u, safe=":/?&=+%"), headers={"User-Agent": "Mozilla/5.0"})
    return ET.fromstring(urllib.request.urlopen(req, timeout=30).read())


def plat(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    return re.sub(r"[^a-z0-9 ]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def meme_titre(a, b):
    """Un petit modèle recopie rarement un titre au caractère près : on tolère casse, accents et ponctuation."""
    a, b = plat(a).strip(), plat(b).strip()
    return bool(a and b) and (a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.75)


POOL = []


TOP = []


def veille():
    items = []
    feeds = list(FEEDS)
    sujet_plan = (os.environ.get("SUJET") or "").strip()
    if sujet_plan:
        # Le sujet du plan vient des tendances Google, pas forcément des flux éditoriaux :
        # on l'interroge directement pour garantir des articles rattachables.
        feeds.append("https://news.google.com/rss/search?q=" + urllib.parse.quote(sujet_plan)
                     + "&hl=fr&gl=FR&ceid=FR:fr")
    for u in feeds:
        try:
            time.sleep(0.8)
            root = lire(u)
        except Exception as e:
            print("flux ignoré", u[:50], e); continue
        for it in root.iter("item"):
            t = (it.findtext("title") or "").strip()
            d = re.sub(r"<[^>]+>", " ", it.findtext("description") or "")
            d = re.sub(r"\s+", " ", d.replace("&nbsp;", " ")).strip()[:160]
            src = (it.findtext("source") or "").strip() or urllib.parse.urlparse(u).netloc.replace("www.", "")
            t = re.sub(r"\s+[-–|]\s+[^-–|]{2,40}$", "", t)
            if t and recent(it.findtext("pubDate")):
                items.append({"media": src, "titre": t, "extrait": d, "date": it.findtext("pubDate") or "", "lien": (it.findtext("link") or "").strip()})
    tend = set()
    global TOP
    TOP = []
    try:
        for it in lire(TENDANCES).iter("item"):
            tend |= mots(it.findtext("title") or "")
            vol = 0
            for ch in it:
                if ch.tag.endswith("approx_traffic"):
                    vol = int(re.sub(r"\D", "", ch.text or "") or 0)
            TOP.append((vol, (it.findtext("title") or "").strip()))
        TOP.sort(reverse=True)
        print("tendances par volume :", TOP[:10])
    except Exception as e:
        print("tendances ignorées", e)
    for x in items:
        x["_m"] = mots(x["titre"])
        x["_ms"] = mots_sujet(x["titre"])
    unique, vus = [], set()
    for x in items:
        k = (x["media"], x["titre"].lower())
        if k not in vus:
            vus.add(k); unique.append(x)
    POL = ("polémique", "clash", "accus", "scandale", "colère", "sanction", "enquête", "tension", "révèle", "balance", "critique", "dénonce", "suspens", "affaire", "choc")
    for x in unique:
        autres = {y["media"] for y in unique if y["media"] != x["media"] and len(x["_m"] & y["_m"]) >= 3}
        x["_n"] = len(autres)
        x["_s"] = 3 * len(autres) + 2 * any(p in x["titre"].lower() for p in POL) + 8 * bool(x["_m"] & tend)
    FR = ("psg", "paris", "marseille", "om ", "lyon", "monaco", "lens", "rennes", "lille", "nice", "bleus", "deschamps", "mbappé", "dupont", "riner",
          "ligue 1", "top 14", "ffr", "fff", "lfp", "france", "français", "française", "tricolore", "tour de france", "roland-garros", "marseillais", "parisien", "nantes", "bordeaux", "strasbourg", "toulouse", "montpellier", "toulon", "racing")
    for x in unique:
        if any(f in (x["titre"] + " ").lower() for f in FR):
            x["_s"] += 6
    for x in unique:
        if "«" in x["titre"] or "\"" in x["titre"]:
            x["_s"] += 2  # une citation dans le titre = matière à citation choc
    unique = [x for x in unique if x["_n"] >= 1]
    unique.sort(key=lambda x: -x["_s"])
    global POOL
    POOL = unique
    out, garde = [], []
    for x in unique:
        if sum(len(x["_m"] & g) >= 3 for g in garde) >= 3:
            continue  # pas plus de 3 articles par sujet : on veut de la variété
        garde.append(x["_m"])
        if len(out) >= 40:
            break
        out.append({"media": x["media"], "titre": x["titre"][:140], "extrait": x["extrait"][:110], "confirme_par": x["_n"]})
    print(f"veille : {len(unique)} articles recoupés, {len(out)} retenus, {len(tend)} mots tendance")
    return out


LOCAL_MODEL = "qwen3:4b"
DEADLINE = None


def remaining(limit):
    seconds = DEADLINE - time.monotonic()
    if seconds < 1:
        raise TimeoutError("budget de rédaction épuisé")
    return min(limit, seconds)


def request_json(url, payload=None, headers=None, timeout=60):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data, {"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=remaining(timeout)) as response:
        return json.load(response)


@functools.lru_cache(maxsize=1)
def free_models():
    try:
        catalog = request_json("https://openrouter.ai/api/v1/models", timeout=10)
        ids = set()
        for row in catalog["data"]:
            model = row.get("id", "")
            prices = row.get("pricing") or {}
            if (model.endswith(":free") and model.startswith(("deepseek/", "qwen/", "prime-intellect/intellect-4:"))
                    and all(str(prices.get(k)) == "0" for k in ("prompt", "completion"))):
                ids.add(model)
        return [next(m for m in sorted(ids) if m.startswith(prefix))
                for prefix in ("deepseek/", "qwen/", "prime-intellect/")
                if any(m.startswith(prefix) for m in ids)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        print("Catalogue OpenRouter indisponible", type(err).__name__)
        return []


@functools.lru_cache(maxsize=1)
def local_endpoint():
    # Un seul conteneur par runner éphémère, sans volume ni secrets du workflow.
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted":
        return None
    name = "de-rugby-ollama"
    def docker(*args, timeout=15):
        return subprocess.check_output(["docker", *args], timeout=remaining(timeout),
                                       stderr=subprocess.DEVNULL, text=True).strip()

    if subprocess.run(["docker", "inspect", name], capture_output=True, timeout=remaining(10)).returncode:
        docker("run", "-d", "--name", name, "-p", "127.0.0.1::11434",
               "ollama/ollama@sha256:151985a4d3005beb98698707ed1b55f71b891cf339c8af3e8917e63e52694931", timeout=240)
    port = int(docker("port", name, "11434/tcp").split(":")[-1])
    url = f"http://127.0.0.1:{port}/api"
    for _ in range(20):
        try:
            tags = request_json(url + "/tags", timeout=3)
            break
        except OSError:
            time.sleep(1)
    else:
        raise TimeoutError("Ollama indisponible")
    if not any(item["name"] == LOCAL_MODEL for item in tags["models"]):
        docker("exec", name, "ollama", "pull", LOCAL_MODEL, timeout=360)
    return url + "/chat"


FAILED = {}   # modèle -> nombre d'échecs (un plantage isolé ne doit pas tout bloquer)


def llm(prompt):
    global DEADLINE
    if DEADLINE is None:
        DEADLINE = time.monotonic() + 1200
    messages = [{"role": "user", "content": prompt}]
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        print("OpenRouter : clé absente, seuls Pollinations et le modèle local sont tentés")
    targets = [("https://openrouter.ai/api/v1/chat/completions", m)
               for m in (free_models() if key else [])]
    targets.extend(("https://text.pollinations.ai/openai", m) for m in ("openai-fast", "openai"))
    targets.append((None, LOCAL_MODEL))
    for url, model in targets:
        if FAILED.get(model, 0) >= 3:
            continue
        try:
            if url is None:
                endpoint = local_endpoint()
                if not endpoint:
                    continue
                reply = request_json(endpoint, {
                    "model": model, "messages": messages, "stream": False, "think": False,
                    "format": "json", "options": {"temperature": 0.3, "num_ctx": 12288, "num_predict": 2000},
                }, timeout=600)
                out = reply["message"]["content"]
            else:
                auth = {"Authorization": f"Bearer {key}"} if model.endswith(":free") else {}
                reply = request_json(url, {"model": model, "messages": messages,
                                           "temperature": 0.4, "max_tokens": 3500}, auth)
                out = reply["choices"][0]["message"]["content"]
            obj = jparse(out)
            if prompt.startswith("Condense"):
                valid = obj and isinstance(obj.get("voix"), str)
            elif prompt.startswith("Tendances"):
                valid = obj and isinstance(obj.get("sport"), list)
            else:
                valid = obj and (obj.get("status") == "skip" or
                                 (obj.get("status") == "ok" and isinstance(obj.get("sujet"), str)
                                  and obj["sujet"].strip()))
            if valid:
                print("modèle :", model)
                return out
            print("Réponse JSON inutilisable", model)
        except (OSError, ValueError, LookupError, TypeError, AttributeError, subprocess.SubprocessError) as err:
            code = getattr(err, "code", "")
            print("LLM", model, type(err).__name__, code,
                  "— paiement requis" if code == 402 else "")
            if code in (402, 404):
                FAILED[model] = 3
                continue
        FAILED[model] = FAILED.get(model, 0) + 1
    print("::warning::Aucun modèle disponible pour la rédaction sport")
    skip("aucun modèle disponible")


def jparse(t):
    d = json.JSONDecoder(strict=False)
    for m in re.finditer(r"\{", t or ""):
        try:
            o, _ = d.raw_decode(t[m.start():])
            if isinstance(o, dict):
                return o
        except Exception:
            continue
    return None


hist = json.load(open(HIST)) if os.path.exists(HIST) else []
deja = [h.get("sujet", "") for h in hist[-60:] if h.get("sujet")]
ITEMS = veille()
if len(ITEMS) < 3:
    skip("veille RSS vide")


def vrai_lien(u):
    if "bing.com/news/apiclick" in u:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query).get("url")
        return q[0] if q else ""
    if "news.google.com" in u:
        return ""
    return u


def texte_article(u):
    """Texte réel de l'article : méta-description + premiers paragraphes."""
    try:  # identification honnête ; si un site refuse l'accès, on n'insiste pas
        req = urllib.request.Request(u, headers={"User-Agent": "DecryptageExpressBot/1.0 (+https://decryptageexpress.com)", "Accept-Language": "fr-FR,fr;q=0.9"})
        h = urllib.request.urlopen(req, timeout=25).read(900000).decode("utf-8", "ignore")
    except Exception:
        return ""
    import html as H
    meta = re.search(r'<meta[^>]+(?:property="og:description"|name="description")[^>]+content="([^"]+)"', h)
    ps = [re.sub(r"<[^>]+>", " ", p) for p in re.findall(r"<p[^>]*>(.*?)</p>", h, re.S)]
    ps = [re.sub(r"\s+", " ", H.unescape(p)).strip() for p in ps]
    ps = [p for p in ps if len(p) > 60 and not re.search(r"cookie|abonn|newsletter|connexion|publicité", p.lower())]
    return ((H.unescape(meta.group(1)) + " ") if meta else "") + " ".join(ps[:8])[:2200]


DEJA_LABEL = "; ".join(deja)
if os.environ.get("MODE") == "plan":
    # Veille de 24 h : on garde TOUTES les tendances sport de la page, dans l'ordre du volume de recherche, sans celles déjà traitées.
    cand = [t for _, t in TOP]
    rep = jparse(llm("Tendances Google France (par volume décroissant) : " + json.dumps(cand, ensure_ascii=False)
        + "\nGarde uniquement celles qui concernent le SPORT (matchs, joueurs, équipes, compétitions, sportifs). Réponds UNIQUEMENT en JSON : "
        + '{"sport":["titre exact de la tendance", "..."]} dans le même ordre.'))
    demandes = (rep or {}).get("sport") or []
    gardes = [t for t in cand if any(meme_titre(t, d) for d in demandes)]
    neufs = [t for t in gardes if not any(len(mots(t) & mots(d)) >= 2 for d in deja)]
    if not neufs:
        # Tendances inexploitables (page vide, modèle muet, tout déjà traité) : on planifie avec les
        # meilleurs sujets de la presse plutôt que de perdre la journée entière.
        for x in POOL:
            if any(len(x["_m"] & mots(d)) >= 2 for d in deja + neufs):
                continue
            neufs.append(x["titre"][:120])
            if len(neufs) >= 6:
                break
        print("repli presse pour le plan :", neufs)
    if not neufs:
        skip("aucune nouvelle tendance sport")
    neufs = neufs[:6]
    json.dump({"jour": now.strftime("%Y-%m-%d"), "heure": now.strftime("%H:%M"), "sujets": neufs},
              open("plan_jour.json", "w"), ensure_ascii=False, indent=1)
    print("plan du jour :", len(neufs), "sujets")
    sys.exit(0)
exclus = []
last = "aucun sujet"
for tentative in range(6):
    DOC = json.dumps(ITEMS, ensure_ascii=False)
    P1 = f"""Nous sommes le {now.strftime('%d/%m/%Y à %Hh%M')} (heure de Paris). Tu es rédacteur pour « Décryptage Express », média français de polémiques du sport français.
Tendances de recherche Google France, par volume décroissant (volume, requête) : {TOP[:25]}
Prends dans l'ordre la première tendance SPORT (la plus recherchée) qui n'a pas déjà été traitée et qui a des articles ci-dessous.
Articles trouvés par la veille ({FEN}) :\n{DOC}
Choisis la polémique, déclaration, affaire ou décision la plus forte concernant une PERSONNALITÉ POPULAIRE DU SPORT (star, champion, entraîneur, club majeur : football, rugby, tennis, cyclisme, basket, handball, judo, etc.), reprise par AU MOINS DEUX médias différents. Privilégie les sujets qui montent en ce moment (mots tendance) et les stars que le grand public connaît. Tous sports acceptés. Aucun artiste, rappeur, influenceur ni people hors sport. S'il n'y a vraiment aucun sujet exploitable, réponds skip.
Évite ces sujets déjà traités ou déjà écartés : {DEJA_LABEL}; {'; '.join(exclus) or 'aucun'}.
Réponds UNIQUEMENT en JSON : {{"status":"ok","sujet":"titre court du sujet","mots_cles":["4 à 6 mots distinctifs du sujet (noms propres, club) tels qu'ils apparaissent dans les titres"],"personnes":["noms complets des sportifs ou entraîneurs au cœur du sujet"],"equipes":["noms complets des clubs ou sélections concernés"]}} ou {{"status":"skip","why":"..."}}."""
    b0 = None
    if os.environ.get("SUJET"):
        b0 = {"status": "ok", "sujet": os.environ["SUJET"], "mots_cles": []}
    for _ in range(3):
        if b0:
            break
        b0 = jparse(llm(P1))
    if not b0 or b0.get("status") != "ok":
        last = (b0 or {}).get("why") or "pas de sujet exploitable"; break
    sujet = b0["sujet"]
    mots_cles = b0.get("mots_cles") or []
    lies = articles_du_sujet(POOL, sujet, mots_cles)
    if len({x["media"] for x in lies}) < 2 and not mots_cles:
        # Tendance sans article dans la veille : on prend le meilleur sujet déjà recoupé
        # par la presse plutôt que de perdre le créneau de la journée.
        repli = sujet_de_repli(POOL, deja)
        if repli:
            print(f"tendance « {sujet} » absente de la veille : repli sur « {repli[0]} »")
            sujet, lies = repli
    medias = sorted({x["media"] for x in lies})
    print(f"sujet : {sujet} | médias : {medias}")
    if len(medias) < 2:
        exclus.append(sujet); last = f"moins de 2 médias ({len(medias)})"
        if os.environ.get("SUJET"):
            break  # sujet imposé par le plan : le retenter à l'identique ne peut pas réussir
        continue
    textes, vus = [], set()
    for x in lies:
        if x["media"] in vus:
            continue
        u = vrai_lien(x.get("lien", ""))
        t = texte_article(u) if u else ""
        if len(t) > 200:
            vus.add(x["media"]); textes.append({"media": x["media"], "titre": x["titre"], "texte": t})
        if len(textes) >= 5:
            break
    if len(textes) < 2:
        # Les sites refusent souvent la lecture complète : repli sur les titres et extraits (RSS) d'au moins 2 médias différents.
        vus2, textes = set(), []
        for x in lies:
            if x["media"] not in vus2:
                vus2.add(x["media"]); textes.append({"media": x["media"], "titre": x["titre"], "texte": (x["titre"] + ". " + x.get("extrait", "")).strip()})
            if len(textes) >= 5:
                break
        print("repli sur titres et extraits :", [t["media"] for t in textes])
    if len(textes) < 2:
        exclus.append(sujet); last = f"moins de 2 articles lisibles ({len(textes)})"; print("écarté :", last); continue
    print("articles lus :", [(t["media"], len(t["texte"])) for t in textes])
    # Contexte : qui sont les personnes et clubs du sujet (parcours, chiffres), pour que le Short soit compréhensible
    noms = list(dict.fromkeys((b0.get("personnes") or []) + (b0.get("equipes") or [])
                              + re.findall(r"[A-ZÀ-Ý][a-zà-ÿ]+(?:[ -][A-ZÀ-Ý][a-zà-ÿ]+)+", sujet)))[:4]
    fiches = []
    for nom in noms:
        try:
            f = images.fiche(nom)
        except Exception:
            f = None
        if f and f["titre"] not in [x["titre"] for x in fiches]:
            fiches.append(f)
    print("fiches de contexte :", [f["titre"] for f in fiches])
    SRC = json.dumps(textes, ensure_ascii=False)
    CTX = json.dumps(fiches, ensure_ascii=False)
    P2 = f"""Tu es journaliste sportif pour « Décryptage Express », chaîne d'information sport. Tu écris un Short vertical d'environ 40 secondes sur le MODÈLE EXACT de notre vidéo de référence. Sujet : {sujet}.
Articles de presse sur l'affaire : {SRC}
Fiches de contexte (Wikipédia) sur les personnes et clubs : {CTX}
VIDÉO DE RÉFÉRENCE (à imiter pour le ton, la structure, le titre, la description et la couverture ; ne pas en reprendre les faits) :
 titre : « XV de France : Thomas Ramos cash sur son accrochage avec Eben Etzebeth »
 voix : « Après la victoire spectaculaire du XV de France face à l'Afrique du Sud, 40 à 34 en finale à Twickenham, la tension ne retombe pas. Visé par les critiques de la star sud-africaine Eben Etzebeth, Thomas Ramos est revenu avec franchise sur leur altercation survenue juste avant la dernière transformation du match. Récit d'un choc au sommet entaché de chambrages et de déclarations poivrées. Abonne-toi à Décryptage Express. »
 carte : {{"grand":"40 - 34","ligne":"FRANCE · AFRIQUE DU SUD","petite":"FINALE · TWICKENHAM"}}
 étiquettes : ["FINALE À TWICKENHAM","THOMAS RAMOS RÉPOND","CHOC AU SOMMET"]
 couverture : surtitre « XV DE FRANCE », lignes ["RAMOS","VS","ETZEBETH"], sous-titre « L'ACCROCHAGE QUI FÂCHE »
Étape 1 : liste les FAITS PRÉCIS (qui, quoi, quand, où, chiffres, citations attribuées) présents dans les articles, et 1 ou 2 faits de contexte tirés des fiches. Il en faut au moins 4. Si les articles sont trop vagues, réponds {{\"status\":\"skip\",\"why\":\"trop vague\"}}.
Étape 2 : écris la voix off de 110 à 125 mots, style dépêche de journaliste à la troisième personne (pas de tutoiement avant l'appel final), en 4 temps :
 1) LE CONTEXTE : une phrase qui pose l'événement d'origine avec le chiffre clé (score, montant, date, lieu), puis la tension (« Après …, la tension ne retombe pas. ») ;
 2) LE PERSONNAGE ET LE FAIT : qui est visé ou qui attaque, présenté par sa qualité (« la star sud-africaine », « le défenseur de Chelsea »), puis ce qu'il a dit ou fait, à quel moment précis, avec une citation courte entre guillemets si les articles en donnent une ;
 3) LA PHRASE DE RÉCIT : une phrase nominale qui résume l'affaire en mots forts (« Récit d'un choc au sommet entaché de chambrages et de déclarations poivrées. », « Retour sur un mea culpa qui ne calme pas les supporters. ») ;
 4) EXACTEMENT « Abonne-toi à Décryptage Express. »
Pas de question dans la voix. Nomme les personnes en entier la première fois. Chaque phrase découle de la précédente. Aucun fait, chiffre ou nom absent des sources ci-dessus.
Étape 3 : métadonnées. Réponds UNIQUEMENT en JSON :
{{"status":"ok","sujet":"{sujet}","faits":["..."],"voix":"...","chips":["une étiquette MAJUSCULES de 22 caractères max par phrase de la voix, dans l'ordre"],
 "carte":{{"grand":"le chiffre clé, 12 caractères max (score « 40 - 34 », montant « 81 M€ », date « 23 NOV. »)","ligne":"QUI · QUI ou QUI · QUOI en majuscules","petite":"CONTEXTE · LIEU en majuscules"}},
 "personnes":["noms complets des personnes à montrer à l'image, la plus importante d'abord"],
 "equipes":["noms complets des clubs ou sélections à montrer"],
 "pages_wikipedia":["4 à 8 pages Wikipédia complémentaires : stades, compétitions, villes du sujet"],
 "titre":"forme « Équipe ou compétition : Prénom Nom + qualificatif fort et familier (cash, sans filtre, recadré, en colère…) + sur + l'objet de l'affaire », 50 à 85 caractères, sans point final, sans emoji, sans hashtag",
 "description":"la voix off réécrite en un paragraphe (chiffres en chiffres, entre parenthèses), sans la phrase d'abonnement ; puis une ligne vide ; puis « Abonne-toi à Décryptage Express pour l'actu décryptée. » ; puis « Images d'illustration : Wikimedia Commons (licences libres). » ; puis une ligne vide ; puis 8 hashtags sans accents collés (#Equipe #PrenomNom …). Aucun emoji",
 "tags":"15 à 18 tags nichés séparés par des virgules, 400 caractères maximum",
 "commentaire_epingle":"une question courte qui oppose deux camps sur l'affaire + invitation à s'abonner",
 "surtitre":"équipe ou compétition en majuscules (« XV DE FRANCE », « CHELSEA », « LIGUE 1 »)",
 "couverture":["NOM DU PREMIER","VS (s'il y a deux camps) sinon un verbe court","NOM DU SECOND ou l'enjeu en un ou deux mots"],"couverture_sous_titre":"sous-titre court en majuscules, ton du modèle (« L'ACCROCHAGE QUI FÂCHE »)"}}"""
    b = None
    for _ in range(3):
        b = jparse(llm(P2))
        if b:
            break
    if not b or b.get("status") != "ok":
        exclus.append(sujet); last = (b or {}).get("why") or "réponse invalide"; print("écarté :", last); continue
    v = (b.get("voix") or "").strip()
    nb = len(v.split())
    for _ in range(2):  # trop long pour un Short d’environ 40 s : le modèle condense en gardant l'essentiel
        if nb <= 130:
            break
        P4 = f"""Condense cette voix off de Short à 115-125 mots MAXIMUM (elle en compte {nb}). Garde les 4 temps du modèle : le contexte avec le chiffre clé, le personnage et le fait (avec la citation), la phrase de récit, et finis EXACTEMENT par « Abonne-toi à Décryptage Express. ». N'ajoute aucun fait nouveau.
Voix : {v}
Réponds UNIQUEMENT en JSON : {{"voix":"...","chips":["une étiquette MAJUSCULES de 22 caractères max par phrase, dans l'ordre"]}}"""
        r2 = jparse(llm(P4)) or {}
        if r2.get("voix"):
            v = r2["voix"].strip(); nb = len(v.split())
            b["voix"] = v
            if r2.get("chips"):
                b["chips"] = r2["chips"]
    if not 100 <= nb <= 132 or not v.endswith("Abonne-toi à Décryptage Express.") or len(b.get("faits") or []) < 4:
        exclus.append(sujet); last = f"voix invalide ({nb} mots, {len(b.get('faits') or [])} faits)"; print("écarté :", last); continue
    corpus = re.sub(r"\s+", " ", (SRC + CTX + DOC).lower().replace("’", "'")) + " franceinfo rmc sport lequipe l'équipe le monde le parisien eurosport ouest-france yahoo"
    sans_tete = re.sub(r"(^|[.!?]\s+)\S+", r"\1", v)
    toks = re.findall(r"\d+|[A-ZÀ-Ý][\wà-ÿ'’-]{3,}", sans_tete)
    toks = [p for w in toks for p in re.split(r"['’-]", w) if len(p) >= 4 or p.isdigit()]
    suspects = [w for w in toks if w.lower() not in corpus and w not in ("Décryptage", "Express")]
    if suspects:
        exclus.append(sujet); last = "éléments absents des articles : " + ", ".join(suspects[:6]); print("écarté :", last); continue
    if any(re.sub(r"\W", "", sujet).lower() in re.sub(r"\W", "", d).lower() for d in deja):
        exclus.append(sujet); last = "déjà traité"; continue
    n = len([x for x in re.split(r"(?<=[.!?])\s+", v) if x])
    b["chips"] = (b.get("chips") or [])[:n]
    b["sources_verif"] = [t["media"] for t in textes]
    b["mots_cles"] = mots_cles
    for k in ("personnes", "equipes"):  # repli : noms repérés à la sélection du sujet
        if not b.get(k):
            b[k] = b0.get(k) or []
    json.dump(b, open("brief.json", "w"), ensure_ascii=False, indent=1)
    print("OK:", b["sujet"], "|", nb, "mots |", len(b["faits"]), "faits")
    sys.exit(0)
skip(last)
