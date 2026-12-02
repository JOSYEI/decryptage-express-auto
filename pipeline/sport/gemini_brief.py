#!/usr/bin/env python3
"""Veille + rédaction avec Gemini (gratuit, recherche Google intégrée).
Entrée : variables GEMINI_API_KEY, FENETRE (ex. « de 16h hier à 7h »). Lit sport_history.json (sujets déjà traités).
Sortie : brief.json {status:"ok"|"skip", ...}. Règle absolue : on ne publie que si les faits sont confirmés
par au moins 2 sources distinctes (métadonnées de recherche) ET par une seconde vérification indépendante."""
import json, os, re, sys, datetime as dt, urllib.request, urllib.error

KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
FEN = os.environ.get("FENETRE", "des dernières 24 heures")
HERE = os.path.dirname(os.path.abspath(__file__))
HIST = os.path.join(HERE, "..", "..", "sport_history.json")
now = dt.datetime.now(dt.timezone(dt.timedelta(hours=1)))  # heure de Paris (hiver)
if now.month in range(4, 11):
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=2)))


def skip(why):
    json.dump({"status": "skip", "why": why}, open("brief.json", "w"), ensure_ascii=False)
    print("SKIP:", why)
    sys.exit(0)


def gem(prompt, search=True):
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.4}}
    if search:
        body["tools"] = [{"google_search": {}}]
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={KEY}",
        json.dumps(body).encode(), {"Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                j = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < 2:
                import time; time.sleep(20 * (attempt + 1)); continue
            raise
    c = j["candidates"][0]
    text = "".join(p.get("text", "") for p in c["content"]["parts"])
    srcs = {(g.get("web") or {}).get("title", "") for g in c.get("groundingMetadata", {}).get("groundingChunks", [])}
    return text, {s for s in srcs if s}


def jparse(t):
    m = re.search(r"\{.*\}", t, re.S)
    return json.loads(m.group(0)) if m else None


if not KEY:
    skip("GEMINI_API_KEY absente")
hist = json.load(open(HIST)) if os.path.exists(HIST) else []
deja = "; ".join(h.get("sujet", "") for h in hist[-40:])

P1 = f"""Nous sommes le {now.strftime('%d/%m/%Y à %Hh%M')} (heure de Paris). Tu es rédacteur pour « Décryptage Express », média français
de polémiques du sport français (tous sports, football, rugby, judo, tennis, cyclisme, etc.).
1) Cherche sur le web l'actualité {FEN} : polémiques, déclarations, affaires, décisions d'arbitrage, tensions concernant le sport français
(sportifs, clubs ou instances françaises). Évite : {deja or 'aucun sujet déjà traité'}.
2) Choisis LE sujet le plus recherché dont les faits sont CERTAINS : chaque affirmation doit être confirmée par au moins deux sources
d'information sérieuses. Jamais de score, de chiffre ou de citation non confirmé. Si aucun sujet ne convient, réponds {{"status":"skip","why":"..."}}.
3) Réponds UNIQUEMENT par un objet JSON :
{{"status":"ok","sujet":"titre court du sujet","faits":["fait 1 vérifié","fait 2",...],"sources":["média 1","média 2"],
 "voix":"voix off en français, 45 à 58 mots, 5 à 7 phrases courtes, tutoiement, commence par l'accroche la plus forte, utilise « selon » ou « affirme » pour les déclarations, finit EXACTEMENT par « Qui a raison ? Dis-le en commentaire ! » (ou une question adaptée suivie de « Dis-le en commentaire ! »)",
 "chips":["étiquette 1 (max 22 caractères, MAJUSCULES)","étiquette 2",...],
 "pages_wikipedia":["Page_de_lieu_ou_objet_1","...(8 à 14 pages anglaises ou françaises de LIEUX, stades, villes, salles, trophées, objets liés au sujet — JAMAIS de page de personne)"],
 "titre":"titre YouTube viral à mots-clés, 60 à 95 caractères, sans point final",
 "description":"description complète : accroche, résumé en 3 puces, appel à commenter, présentation de la chaîne, decryptageexpress.com, 8 à 10 hashtags dont #DécryptageExpress",
 "tags":"15 à 18 tags nichés séparés par des virgules, 400 caractères maximum au total",
 "commentaire_epingle":"question engageante courte + invitation à s'abonner",
 "couverture":["MOT 1","MOT 2","MOT 3 !"],"couverture_sous_titre":"sous-titre court en majuscules",
 "page_couverture":"une des pages_wikipedia"}}
« chips » : autant d'étiquettes que de phrases de « voix » (une par phrase, dans l'ordre)."""

txt, srcs = gem(P1)
b = jparse(txt)
if not b or b.get("status") != "ok":
    skip((b or {}).get("why") or "pas de sujet exploitable")
if len(srcs) < 2:
    skip(f"moins de 2 sources distinctes ({len(srcs)})")
if any(re.sub(r"\W", "", (b["sujet"] or "")).lower() in re.sub(r"\W", "", h.get("sujet", "")).lower() for h in hist[-60:] if h.get("sujet")):
    skip("sujet déjà traité")

# Seconde vérification indépendante
P2 = f"""Vérifie ces affirmations par une recherche web indépendante. Sujet : {b['sujet']}. Faits : {json.dumps(b['faits'], ensure_ascii=False)}.
Voix off : {b['voix']}
Réponds UNIQUEMENT en JSON : {{"tous_confirmes":true|false,"problemes":["..."]}}. Mets false si UN SEUL fait, chiffre, score ou citation n'est pas confirmé par au moins deux sources sérieuses, ou si la voix off dit plus que les faits."""
t2, s2 = gem(P2)
v = jparse(t2) or {}
if v.get("tous_confirmes") is not True:
    skip("vérification non concluante : " + "; ".join(v.get("problemes", [])[:3]))

n = len([s for s in re.split(r"(?<=[.!?])\s+", b["voix"].strip()) if s])
b["chips"] = (b.get("chips") or [])[:n]
b["sources_verif"] = sorted(srcs | s2)
json.dump(b, open("brief.json", "w"), ensure_ascii=False, indent=1)
print("OK:", b["sujet"])
