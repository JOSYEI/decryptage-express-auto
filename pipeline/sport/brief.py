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
now = dt.datetime.now(dt.timezone(dt.timedelta(hours=2 if dt.datetime.utcnow().month in range(4, 11) else 1)))
FEEDS = [
    "https://news.google.com/rss/search?q=polémique+sport+français&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=polémique+football+ligue+1&hl=fr&gl=FR&ceid=FR:fr",
    "https://news.google.com/rss/search?q=polémique+rugby+OR+judo+OR+tennis+OR+cyclisme+France&hl=fr&gl=FR&ceid=FR:fr",
    "https://rmcsport.bfmtv.com/rss/fil-sport/",
    "https://www.lemonde.fr/sport/rss_full.xml",
    "https://www.francetvinfo.fr/sports.rss",
]


def skip(why):
    json.dump({"status": "skip", "why": why}, open("brief.json", "w"), ensure_ascii=False)
    print("SKIP:", why)
    sys.exit(0)


def veille():
    items = []
    for u in FEEDS:
        try:
            req = urllib.request.Request(urllib.parse.quote(u, safe=":/?&=+%"), headers={"User-Agent": "Mozilla/5.0"})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
        except Exception as e:
            print("flux ignoré", u[:45], e); continue
        for it in root.iter("item"):
            t = (it.findtext("title") or "").strip()
            d = re.sub(r"<[^>]+>", " ", it.findtext("description") or "")
            d = re.sub(r"\s+", " ", d).strip()[:300]
            src = (it.findtext("source") or "").strip() or urllib.parse.urlparse(u).netloc.replace("www.", "")
            if t:
                items.append({"media": src, "titre": t, "extrait": d, "date": it.findtext("pubDate") or ""})
    return items[:150]


def llm(prompt):
    body = {"messages": [{"role": "user", "content": prompt}], "temperature": 0.4, "max_tokens": 3500}
    for m in MODELS:
        body["model"] = m
        for attempt in range(3):
            try:
                req = urllib.request.Request("https://models.github.ai/inference/chat/completions", json.dumps(body).encode(),
                                             {"Content-Type": "application/json", "Authorization": f"Bearer {KEY}",
                                              "Accept": "application/vnd.github+json"})
                with urllib.request.urlopen(req, timeout=180) as r:
                    return json.loads(r.read())["choices"][0]["message"]["content"]
            except urllib.error.HTTPError as e:
                print("LLM", m, e.code)
                if e.code == 429 and attempt < 2:
                    time.sleep(30 * (attempt + 1)); continue
                break
    skip("modèle indisponible")


def jparse(t):
    m = re.search(r"\{.*\}", t, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


if not KEY:
    skip("GITHUB_TOKEN absent")
hist = json.load(open(HIST)) if os.path.exists(HIST) else []
deja = "; ".join(h.get("sujet", "") for h in hist[-40:])
ITEMS = veille()
if len(ITEMS) < 5:
    skip("veille RSS vide")
DOC = json.dumps(ITEMS, ensure_ascii=False)
P1 = f"""Nous sommes le {now.strftime('%d/%m/%Y à %Hh%M')} (heure de Paris). Tu es rédacteur pour « Décryptage Express », média français
de polémiques du sport français (tous sports, football, rugby, judo, tennis, cyclisme, etc.).
1) Voici les articles trouvés par la veille ({FEN}) :\n{DOC}\nChoisis une polémique, déclaration, affaire, décision ou tension concernant le sport français (sportifs, clubs ou instances françaises). Évite : {deja or 'aucun sujet déjà traité'}.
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

txt = llm(P1)
b = jparse(txt)
if not b or b.get("status") != "ok":
    skip((b or {}).get("why") or "pas de sujet exploitable")
srcs = {x for x in (b.get("sources") or []) if x}
medias = {i["media"].lower() for i in ITEMS}
srcs = {x for x in srcs if any(x.lower() in m or m in x.lower() for m in medias)}
if len(srcs) < 2:
    skip(f"moins de 2 médias distincts confirmés ({len(srcs)})")
if any(re.sub(r"\W", "", (b["sujet"] or "")).lower() in re.sub(r"\W", "", h.get("sujet", "")).lower() for h in hist[-60:] if h.get("sujet")):
    skip("sujet déjà traité")

# Seconde vérification indépendante
P2 = f"""Tu es vérificateur. Articles de référence : {DOC}
Vérifie chaque affirmation ci-dessous UNIQUEMENT d'après ces articles. Sujet : {b['sujet']}. Faits : {json.dumps(b['faits'], ensure_ascii=False)}.
Voix off : {b['voix']}
Réponds UNIQUEMENT en JSON : {{"tous_confirmes":true|false,"problemes":["..."]}}. Mets false si UN SEUL fait, chiffre, score ou citation n'est pas confirmé par au moins deux articles de médias différents, ou si la voix off dit plus que les faits."""
t2 = llm(P2)
v = jparse(t2) or {}
if v.get("tous_confirmes") is not True:
    skip("vérification non concluante : " + "; ".join(v.get("problemes", [])[:3]))

n = len([s for s in re.split(r"(?<=[.!?])\s+", b["voix"].strip()) if s])
b["chips"] = (b.get("chips") or [])[:n]
b["sources_verif"] = sorted(srcs)
json.dump(b, open("brief.json", "w"), ensure_ascii=False, indent=1)
print("OK:", b["sujet"])
