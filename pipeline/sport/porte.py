import datetime as dt, json, os, zoneinfo
p = zoneinfo.ZoneInfo("Europe/Paris"); n = dt.datetime.now(p)
m = n.hour * 60 + n.minute
jour = n.strftime("%Y-%m-%d")
etat = json.load(open("sport_state.json")) if os.path.exists("sport_state.json") else {}
plan = json.load(open("plan_jour.json")) if os.path.exists("plan_jour.json") else {}
forcer = os.environ.get("FORCER") == "true"
go, fen, slots, cle, sujet = False, "", [], "", ""
if forcer:
    go, fen, slots, cle = True, "de 16h hier à maintenant", [n + dt.timedelta(minutes=20)], "forcer"
elif plan.get("jour") != jour:
    # Veille de 24 h : une fois par jour dès 5h30, on repère toute la page des tendances sport.
    k = f"{jour}-plan"
    if m >= 330 and not etat.get(k, {}).get("done"):
        go, fen, cle = True, "plan", k
else:
    sujets = plan.get("sujets", [])
    pas = max(15, min(60, 1020 // max(len(sujets), 1)))  # autant de créneaux que de nouveautés, de 6h à ~23h
    for i, s in enumerate(sujets):
        t = 360 + i * pas
        k = f"{jour}-s{i:02d}"
        if t > 1425 or etat.get(k, {}).get("done") or m < t - 30 or m > t + 120:
            continue
        c = max(n.replace(hour=t // 60, minute=t % 60, second=0, microsecond=0), n + dt.timedelta(minutes=10))
        go, fen, slots, cle, sujet = True, "tendances du jour", [c], k, s
        break
print("go=" + ("true" if go else "false"))
print("fenetre=" + fen)
print("cle=" + cle)
print("sujet=" + sujet)
print("slots=" + ",".join(str(int(x.timestamp())) for x in slots))
