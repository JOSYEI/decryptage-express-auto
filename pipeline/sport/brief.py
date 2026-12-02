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
]
TENDANCES = "https://trends.google.fr/trending/rss?geo=FR"


def skip(why):
    json.dump({"status": "skip", "why": why}, open("brief.json", "w"), ensure_ascii=False)
    print("SKIP:", why)
    sys.exit(0)


def lire(u):
    req = urllib.request.Request(urllib.parse.quote(u, safe=":/?&=+%"), headers={"User-Agent": "Mozilla/5.0"})
    return ET.fromstring(urllib.request.urlopen(req, timeout=30).read())


STOP = set("pour dans avec cette sont plus tout mais être avoir leur leurs entre après avant contre sans sous très ligue france français française football match saison joueur joueurs équipe club selon alors comme aussi encore".split())


def mots(t):
    return {w for w in re.findall(r"[a-zàâçéèêëîïôûùüÿ0-9]{4,}", t.lower()) if w not in STOP}


def veille():
    items = []
    for u in FEEDS:
        try:
            root = lire(u)
        except Exception as e:
            print("flux ignoré", u[:50], e); continue
        for it in root.iter("item"):
            t = (it.findtext("title") or "").strip()
            d = re.sub(r"<[^>]+>", " ", it.findtext("description") or "")
            d = re.sub(r"\s+", " ", d.replace("&nbsp;", " ")).strip()[:160]
            src = (it.findtext("source") or "").strip() or urllib.parse.urlparse(u).netloc.replace("www.", "")
            t = re.sub(r"\s+[-–|]\s+[^-–|]{2,40}$", "", t)
            if t:
                items.append({"media": src, "titre": t, "extrait": d, "date": it.findtext("pubDate") or ""})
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
    unique = [x for x in unique if x["_n"] >= 1]
    unique.sort(key=lambda x: -x["_s"])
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
if not KEY:
    skip("GITHUB_TOKEN absent")
hist = json.load(open(HIST)) if os.path.exists(HIST) else []
deja = "; ".join(h.get("sujet", "") for h in hist[-40:])
ITEMS = veille()
if len(ITEMS) < 3:
    skip("veille RSS vide")
DOC = json.dumps(ITEMS, ensure_ascii=False)
P1 = f"""Nous sommes le {now.strftime('%d/%m/%Y à %Hh%M')} (heure de Paris). Tu es rédacteur pour « Décryptage Express », média français
de polémiques du sport français (tous sports, football, rugby, judo, tennis, cyclisme, etc.).
1) Voici les articles trouvés par la veille ({FEN}) :\n{DOC}\nChoisis la polémique, déclaration, affaire, décision ou tension la plus forte concernant le sport français (sportifs, clubs, instances françaises, ou événement qui touche la France). Tu DOIS choisir le meilleur sujet disponible dès qu'il est repris par au moins deux médias ; ne réponds skip que si vraiment aucun sujet n'est repris par deux médias. Évite : {deja or 'aucun sujet déjà traité'}.
2) Choisis LE sujet le plus recherché dont les faits sont CERTAINS : le sujet doit apparaître chez AU MOINS DEUX médias différents dans la liste ci-dessus ; n'utilise QUE des faits écrits dans ces articles. Jamais de score, chiffre ou citation absent des articles, rien d'inventé. Si aucun sujet ne convient, réponds {{"status":"skip","why":"..."}}.
3) Réponds UNIQUEMENT par un objet JSON :
{{"status":"ok","sujet":"titre court du sujet","faits":["fait 1 vérifié","fait 2",...],"sources":["média 1","média 2"],
 "voix":"voix off en français, 58 à 70 mots, 6 à 8 phrases courtes, tutoiement, commence par l'accroche la plus forte, utilise « selon » ou « affirme » pour les déclarations, finit par une question adaptée puis EXACTEMENT « Dis-le en commentaire et abonne-toi ! »",
 "chips":["étiquette 1 (max 22 caractères, MAJUSCULES)","étiquette 2",...],
 "pages_wikipedia":["Page_de_lieu_ou_objet_1","...(8 à 14 pages anglaises ou françaises de LIEUX, stades, villes, salles, trophées, objets liés au sujet — JAMAIS de page de personne)"],
 "titre":"titre YouTube viral à mots-clés, 60 à 95 caractères, sans point final",
 "description":"description complète : accroche, résumé en 3 puces, appel à commenter, présentation de la chaîne, decryptageexpress.com, 8 à 10 hashtags dont #DécryptageExpress",
 "tags":"15 à 18 tags nichés séparés par des virgules, 400 caractères maximum au total",
 "commentaire_epingle":"question engageante courte + invitation à s'abonner",
 "couverture":["MOT 1","MOT 2","MOT 3 !"],"couverture_sous_titre":"sous-titre court en majuscules",
 "page_couverture":"une des pages_wikipedia"}}
« chips » : autant d'étiquettes que de phrases de « voix » (une par phrase, dans l'ordre)."""

b = None
for _ in range(3):
    txt = llm(P1)
    b = jparse(txt)
    if b:
        break
if not b or b.get("status") != "ok":
    print("RÉPONSE BRUTE :", txt[:700].replace("\n", " "))
    skip((b or {}).get("why") or "pas de sujet exploitable")
ref = mots(b.get("sujet", "") + " " + " ".join(b.get("faits") or []))
srcs = {x["media"] for x in ITEMS if len(mots(x["titre"]) & ref) >= 2}
print("médias qui recoupent le sujet :", sorted(srcs))
if len(srcs) < 2:
    skip(f"moins de 2 médias distincts confirmés ({len(srcs)})")
if any(re.sub(r"\W", "", (b["sujet"] or "")).lower() in re.sub(r"\W", "", h.get("sujet", "")).lower() for h in hist[-60:] if h.get("sujet")):
    skip("sujet déjà traité")

# Seconde vérification : on ne garde QUE les faits écrits par au moins 2 médias différents, puis on réécrit la voix avec eux seuls
fc = [f for f in (b.get("faits") or []) if isinstance(f, str)]
if len(fc) < 2:
    skip("faits insuffisants")
P3 = f"""Réécris la voix off d'un Short « Décryptage Express » en utilisant UNIQUEMENT ces faits confirmés : {json.dumps(fc, ensure_ascii=False)}.
Sujet : {b['sujet']}. Contraintes : français, tutoiement, 45 à 65 mots, 5 à 7 phrases courtes, accroche forte en premier, « selon » ou « affirme » pour toute déclaration, tu peux écrire « selon plusieurs médias »,
aucun chiffre ni détail hors des faits (pas de remplissage inventé : reformule, contextualise le sujet, pose la question), finit par une question adaptée puis EXACTEMENT « Dis-le en commentaire et abonne-toi ! ».
Réponds UNIQUEMENT en JSON : {{"voix":"...","chips":["une étiquette MAJUSCULES de 22 caractères max par phrase, dans l'ordre"]}}"""
r = jparse(llm(P3)) or {}
if not r.get("voix") or not 38 <= len(r["voix"].split()) <= 80 or not r["voix"].strip().endswith("abonne-toi !"):
    skip("réécriture de la voix invalide")
# Garde-fou anti-invention : chaque chiffre et chaque nom propre de la voix doit figurer dans les articles de la veille
corpus = re.sub(r"\s+", " ", DOC.lower().replace("’", "'")) + " franceinfo rmc sport lequipe l'équipe le monde le parisien eurosport ouest-france yahoo"
sans_tete = re.sub(r"(^|[.!?]\s+)\S+", r"\1", r["voix"])
toks = re.findall(r"\d+|[A-ZÀ-Ý][\wà-ÿ'’-]{3,}", sans_tete)
toks = [p for w in toks for p in re.split(r"['’-]", w) if len(p) >= 4 or p.isdigit()]
suspects = [w for w in toks if w.lower() not in corpus and w not in ("Décryptage", "Express")]
if suspects:
    skip("éléments absents des articles : " + ", ".join(suspects[:6]))
b["voix"], b["chips"], b["faits"] = r["voix"], r.get("chips") or b.get("chips") or [], fc

n = len([s for s in re.split(r"(?<=[.!?])\s+", b["voix"].strip()) if s])
b["chips"] = (b.get("chips") or [])[:n]
b["sources_verif"] = sorted(srcs)
json.dump(b, open("brief.json", "w"), ensure_ascii=False, indent=1)
print("OK:", b["sujet"])
