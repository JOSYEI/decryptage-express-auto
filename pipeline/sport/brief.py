#!/usr/bin/env python3
"""Veille + rédaction sans DeepSeek : le script lit des flux RSS de médias (Google Actualités, L'Équipe, RMC Sport, Le Monde, franceinfo...),
puis DeepSeek (via GitHub Models, gratuit, jeton GITHUB_TOKEN fourni par GitHub Actions, aucune clé à créer) rédige.
Règle absolue : on ne publie que si le sujet apparaît chez au moins 2 médias distincts ET si une seconde vérification passe,
uniquement à partir des extraits fournis (rien d'inventé). Sortie : brief.json."""
import json, os, re, sys, time, datetime as dt, urllib.request, urllib.error, urllib.parse, xml.etree.ElementTree as ET

KEY = os.environ.get("GITHUB_TOKEN", "")
MODELS = [os.environ.get("LLM_MODEL", "deepseek/DeepSeek-V3-0324"), "meta/Llama-3.3-70B-Instruct"]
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
    "https://news.google.com/rss/search?q=rugby+Ramos+OR+Dupont+OR+Marchand+OR+Etzebeth+OR+Bielle-Biarrey+when:1d&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=World+Rugby+OR+Six+Nations+OR+Springboks+polémique+when:1d&hl=fr&gl=FR&ceid=FR:fr",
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


STOP = set("pour dans avec cette sont plus tout mais être avoir leur leurs entre après avant contre sans sous très ligue france français française football match saison joueur joueurs équipe club selon alors comme aussi encore".split())


def mots(t):
    return {w for w in re.findall(r"[a-zàâçéèêëîïôûùüÿ0-9]{4,}", t.lower()) if w not in STOP}


POOL = []


def veille():
    items = []
    for u in FEEDS:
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
    try:
        for it in lire(TENDANCES).iter("item"):
            tend |= mots(it.findtext("title") or "")
    except Exception as e:
        print("tendances ignorées", e)
    for x in items:
        x["_m"] = mots(x["titre"])
    unique, vus = [], set()
    for x in items:
        k = (x["media"], x["titre"].lower())
        if k not in vus:
            vus.add(k); unique.append(x)
    POL = ("polémique", "clash", "accus", "scandale", "colère", "sanction", "enquête", "tension", "révèle", "balance", "critique", "dénonce", "suspens", "affaire", "choc")
    for x in unique:
        autres = {y["media"] for y in unique if y["media"] != x["media"] and len(x["_m"] & y["_m"]) >= 3}
        x["_n"] = len(autres)
        x["_s"] = 3 * len(autres) + 2 * any(p in x["titre"].lower() for p in POL) + 2 * bool(x["_m"] & tend)
    FR = ("psg", "paris", "marseille", "om ", "lyon", "monaco", "lens", "rennes", "lille", "nice", "bleus", "deschamps", "mbappé", "dupont", "riner",
          "ligue 1", "top 14", "ffr", "fff", "lfp", "france", "français", "française", "tricolore", "tour de france", "roland-garros", "marseillais", "parisien", "nantes", "bordeaux", "strasbourg", "toulouse", "montpellier", "toulon", "racing")
    for x in unique:
        if any(f in (x["titre"] + " ").lower() for f in FR):
            x["_s"] += 6
    # Analyse des vues (déc. 2026) : XV de France + stars en conflit + citation choc = le meilleur format
    RUG = ("xv de france", "rugby", "top 14", "world rugby", "dupont", "ramos", "etzebeth", "bielle-biarrey", "lartot", "marchand", "alldritt", "jalibert", "ntamack", "galthié", "springboks", "all blacks", "six nations", "barrett", "mauvaka", "penaud")
    CONF = ("clash", "accroch", "dénonce", "vaste blague", "scandale", "réplique", "tacle", "attaque", "critique", "colère", "injust", "polémique", "tension")
    for x in unique:
        tl = (x["titre"] + " " + x["extrait"]).lower()
        if any(r in tl for r in RUG):
            x["_s"] += 20
            if any(c in tl for c in CONF):
                x["_s"] += 6
        if "«" in x["titre"] or "\"" in x["titre"]:
            x["_s"] += 2  # une citation dans le titre = matière à citation choc
    unique = [x for x in unique if x["_n"] >= 1]
    unique = [x for x in unique if any(r in (x["titre"] + " " + x["extrait"]).lower() for r in RUG)]  # niche : rugby uniquement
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


def llm(prompt):
    """Chaîne gratuite : OpenRouter (DeepSeek / Qwen) si la clé OPENROUTER_API_KEY existe, puis Pollinations (sans clé)."""
    cibles = []
    ork = os.environ.get("OPENROUTER_API_KEY")
    if ork:
        for m in ("deepseek/deepseek-chat-v3-0324:free", "qwen/qwen-2.5-72b-instruct:free", "meta-llama/llama-3.3-70b-instruct:free"):
            cibles.append(("https://openrouter.ai/api/v1/chat/completions", m, {"Authorization": f"Bearer {ork}"}))
    for m in ("openai-fast", "openai"):
        cibles.append(("https://text.pollinations.ai/openai", m, {}))
    for url, m, hdr in cibles:
        body = {"model": m, "messages": [{"role": "user", "content": prompt}], "temperature": 0.4, "max_tokens": 3500}
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0", **hdr})
                with urllib.request.urlopen(req, timeout=240) as r:
                    raw = r.read()
                try:
                    out = json.loads(raw)["choices"][0]["message"]["content"]
                    if out and out.strip():
                        print("modèle :", url[8:28], m); return out
                except Exception:
                    pass
                print("réponse inattendue", m, raw[:200]); time.sleep(10)
            except urllib.error.HTTPError as e:
                print("LLM", m, e.code, e.read()[:200])
                time.sleep(20 * (attempt + 1))
            except Exception as e:
                print("LLM erreur", m, e); time.sleep(10)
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


KEY = "x"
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
exclus = []
last = "aucun sujet"
for tentative in range(6):
    DOC = json.dumps(ITEMS, ensure_ascii=False)
    P1 = f"""Nous sommes le {now.strftime('%d/%m/%Y à %Hh%M')} (heure de Paris). Tu es rédacteur pour « Décryptage Express », média français de polémiques du sport français.
Articles trouvés par la veille ({FEN}) :\n{DOC}
Choisis la polémique, déclaration, affaire ou décision la plus forte concernant le rugby (joueurs, clubs, instances), reprise par AU MOINS DEUX médias différents. NICHE UNIQUE : le RUGBY, surtout le XV de France (stars en conflit, citation choc, injustice, polémique, décision). Choisis uniquement un sujet de rugby ; si plusieurs, le plus fort. Aucun autre sport, aucun artiste, rappeur, influenceur ni people. S'il n'y a vraiment aucun sujet de rugby exploitable, réponds skip.
Évite ces sujets déjà traités ou déjà écartés : {DEJA_LABEL}; {'; '.join(exclus) or 'aucun'}.
Réponds UNIQUEMENT en JSON : {{"status":"ok","sujet":"titre court du sujet","mots_cles":["4 à 6 mots distinctifs du sujet (noms propres, club) tels qu'ils apparaissent dans les titres"]}} ou {{"status":"skip","why":"..."}}."""
    b0 = None
    for _ in range(3):
        b0 = jparse(llm(P1))
        if b0:
            break
    if not b0 or b0.get("status") != "ok":
        last = (b0 or {}).get("why") or "pas de sujet exploitable"; break
    sujet = b0["sujet"]
    ref = mots(sujet + " " + " ".join(b0.get("mots_cles") or []))
    lies = [x for x in POOL if len(x["_m"] & ref) >= 2]
    medias = sorted({x["media"] for x in lies})
    print(f"sujet : {sujet} | médias : {medias}")
    if len(medias) < 2:
        exclus.append(sujet); last = f"moins de 2 médias ({len(medias)})"; continue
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
        exclus.append(sujet); last = f"moins de 2 articles lisibles ({len(textes)})"; print("écarté :", last); continue
    print("articles lus :", [(t["media"], len(t["texte"])) for t in textes])
    SRC = json.dumps(textes, ensure_ascii=False)
    P2 = f"""Tu es journaliste vérificateur et rédacteur pour « Décryptage Express » (Short de 20 secondes). Sujet : {sujet}.
Voici le contenu réel des articles : {SRC}
Étape 1 : liste les FAITS PRÉCIS (qui, quoi, quand, chiffres, citations attribuées, décisions, enjeux) écrits dans AU MOINS DEUX articles de médias différents. Il en faut au moins 4 qui apportent une vraie information. Si les articles sont trop vagues pour cela, réponds {{"status":"skip","why":"trop vague"}}.
Étape 2 : écris la voix off de 50 à 58 mots (jamais plus de 60), tutoiement, phrases courtes, avec CETTE structure :
 1) accroche forte avec l'information centrale ; 2) deux ou trois faits précis (noms, chiffres, dates) dont, quand les articles en contiennent une, UNE CITATION CHOC entre guillemets attribuée à son auteur (« selon », « affirme », « dénonce ») ; 3) LE DÉCRYPTAGE : une ou deux phrases qui expliquent l'enjeu, ce que ça change ou ce qui peut se passer ensuite, uniquement déduit des articles ; 4) une question courte qui OPPOSE DEUX CAMPS, de préférence sous une de ces formes : « Scandale ou choix justifié ? », « Qui a raison ? », « Injustice ou mérité ? » (adapte les deux termes au sujet) ; 5) EXACTEMENT « Dis-le en commentaire et abonne-toi ! ».
LOGIQUE OBLIGATOIRE : le texte se lit comme une mini-histoire en 3 temps (ce qui s'est passé → pourquoi ça fait polémique → ce qui est en jeu), chaque phrase découle de la précédente. Interdit : empiler des mots-clés ou des fragments (« altercation, chambrages, déclarations »), citer sans dire QUI parle et À PROPOS DE QUOI, sauter d'une idée à l'autre. Une citation s'introduit toujours par une phrase complète (« X répond à Y : « … » ») et se comprend sans autre contexte. Relis-toi : un auditeur qui entend le Short une seule fois doit tout comprendre.
Aucun fait, chiffre ou nom absent des articles. Pas de phrase creuse ni de remplissage.
Étape 3 : métadonnées. Réponds UNIQUEMENT en JSON :
{{"status":"ok","sujet":"{sujet}","faits":["..."],"voix":"...","chips":["une étiquette MAJUSCULES de 22 caractères max par phrase de la voix, dans l'ordre"],
 "pages_wikipedia":["8 à 14 pages de LIEUX, stades, villes, salles, trophées, objets liés au sujet — JAMAIS de page de personne"],
 "titre":"titre YouTube viral à mots-clés, 60 à 95 caractères, sans point final",
 "description":"description complète : accroche, résumé en 3 puces, appel à commenter, présentation de la chaîne, decryptageexpress.com, 8 à 10 hashtags dont #DécryptageExpress",
 "tags":"15 à 18 tags nichés séparés par des virgules, 400 caractères maximum",
 "commentaire_epingle":"la même question à deux camps + invitation à s'abonner",
 "couverture":["MOT 1","MOT 2","MOT 3 !"],"couverture_sous_titre":"sous-titre court en majuscules","page_couverture":"une des pages_wikipedia"}}"""
    b = None
    for _ in range(3):
        b = jparse(llm(P2))
        if b:
            break
    if not b or b.get("status") != "ok":
        exclus.append(sujet); last = (b or {}).get("why") or "réponse invalide"; print("écarté :", last); continue
    v = (b.get("voix") or "").strip()
    nb = len(v.split())
    for _ in range(2):  # trop long pour un Short de 26 s : le modèle condense en gardant l'essentiel
        if nb <= 60:
            break
        P4 = f"""Condense cette voix off de Short à 50-58 mots MAXIMUM (elle en compte {nb}). Garde : l'accroche, les 2 faits les plus forts avec leurs chiffres et noms, UNE phrase de décryptage (enjeu), la question, et finis EXACTEMENT par « Dis-le en commentaire et abonne-toi ! ». N'ajoute aucun fait nouveau.
Voix : {v}
Réponds UNIQUEMENT en JSON : {{"voix":"...","chips":["une étiquette MAJUSCULES de 22 caractères max par phrase, dans l'ordre"]}}"""
        r2 = jparse(llm(P4)) or {}
        if r2.get("voix"):
            v = r2["voix"].strip(); nb = len(v.split())
            b["voix"] = v
            if r2.get("chips"):
                b["chips"] = r2["chips"]
    P5 = f"""Relis cette voix off de Short comme un auditeur qui l'entend une seule fois. Vérifie : 1) chaque phrase découle de la précédente (pas de saut d'idée) ; 2) aucune liste de mots ou de fragments sans verbe ; 3) toute citation est introduite par qui parle et à propos de quoi, et se comprend seule ; 4) l'enjeu est clair. Si un défaut existe, RÉÉCRIS la voix pour le corriger : 50 à 58 mots, mêmes faits (n'en ajoute aucun), la question à deux camps, et finis EXACTEMENT par « Dis-le en commentaire et abonne-toi ! ». Si tout est logique, renvoie-la telle quelle.
Faits vérifiés : {json.dumps(b.get("faits") or [], ensure_ascii=False)}
Voix : {v}
Réponds UNIQUEMENT en JSON : {{"voix":"...","chips":["une étiquette MAJUSCULES de 22 caractères max par phrase, dans l'ordre"]}}"""
    r5 = jparse(llm(P5)) or {}
    v5 = (r5.get("voix") or "").strip()
    if v5.endswith("abonne-toi !") and 50 <= len(v5.split()) <= 60 and r5.get("chips"):
        v, nb = v5, len(v5.split()); b["voix"] = v; b["chips"] = r5["chips"]
    if not 50 <= nb <= 68 or not v.endswith("abonne-toi !") or len(b.get("faits") or []) < 4:
        exclus.append(sujet); last = f"voix invalide ({nb} mots, {len(b.get('faits') or [])} faits)"; print("écarté :", last); continue
    corpus = re.sub(r"\s+", " ", (SRC + DOC).lower().replace("’", "'")) + " franceinfo rmc sport lequipe l'équipe le monde le parisien eurosport ouest-france yahoo"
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
    json.dump(b, open("brief.json", "w"), ensure_ascii=False, indent=1)
    print("OK:", b["sujet"], "|", nb, "mots |", len(b["faits"]), "faits")
    sys.exit(0)
skip(last)
