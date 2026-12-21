import datetime as dt, json, os, zoneinfo
p = zoneinfo.ZoneInfo("Europe/Paris"); n = dt.datetime.now(p)
m = n.hour * 60 + n.minute
jour = n.strftime("%Y-%m-%d")
etat = json.load(open("sport_state.json")) if os.path.exists("sport_state.json") else {}
plan = json.load(open("plan_jour.json")) if os.path.exists("plan_jour.json") else {}
forcer = os.environ.get("FORCER") == "true"
go, fen, slots, cle, sujet = False, "", [], "", ""

FIN_JOUR = 1425  # 23h45


def minute_du_plan():
    """Heure de création du plan, en minutes depuis minuit (6h par défaut pour les anciens plans)."""
    try:
        h, mn = plan["heure"].split(":")
        return int(h) * 60 + int(mn)
    except (KeyError, ValueError, AttributeError, TypeError):
        return 360


if forcer:
    go, fen, slots, cle = True, "de 16h hier à maintenant", [n + dt.timedelta(minutes=20)], "forcer"
elif plan.get("jour") != jour:
    # Veille de 24 h : une fois par jour dès 5h30, on repère toute la page des tendances sport.
    # Passé midi, un plan ne sert plus à rien : les créneaux de la journée sont déjà derrière nous.
    k = f"{jour}-plan"
    if 330 <= m <= 720 and not etat.get(k, {}).get("done"):
        go, fen, cle = True, "plan", k
else:
    sujets = plan.get("sujets", [])
    # Les créneaux partent de l'heure de création du plan : un plan tardif publie quand même,
    # au lieu de laisser la journée vide.
    depart = max(360, minute_du_plan() + 10)
    pas = max(15, min(180, (FIN_JOUR - depart) // max(len(sujets), 1)))
    for i, s in enumerate(sujets):
        t = depart + i * pas
        k = f"{jour}-s{i:02d}"
        if t > FIN_JOUR or etat.get(k, {}).get("done") or m < t - 30 or m > t + 120:
            continue
        c = max(n.replace(hour=t // 60, minute=t % 60, second=0, microsecond=0), n + dt.timedelta(minutes=10))
        go, fen, slots, cle, sujet = True, "tendances du jour", [c], k, s
        break

print("go=" + ("true" if go else "false"))
print("fenetre=" + fen)
print("cle=" + cle)
print("sujet=" + sujet)
print("slots=" + ",".join(str(int(x.timestamp())) for x in slots))
