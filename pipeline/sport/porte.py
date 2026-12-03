import datetime as dt, json, os, zoneinfo
p = zoneinfo.ZoneInfo("Europe/Paris"); n = dt.datetime.now(p)
m = n.hour * 60 + n.minute
jour = n.strftime("%Y-%m-%d")
etat = json.load(open("sport_state.json")) if os.path.exists("sport_state.json") else {}
# nom, minute de départ, fenêtre de veille, heures de publication, retard maximum toléré (minutes après le dernier créneau)
blocs = [("6h", 330, "des dernières 24 heures", [(6, 0)], 120),
         ("10h", 570, "de 22h hier à 9h30", [(10, 0)], 120),
         ("14h", 810, "de 6h à 13h30", [(14, 0)], 120),
         ("18h", 1050, "de 10h à 17h30", [(18, 0)], 120),
         ("22h", 1290, "de 14h à 21h30", [(22, 0)], 120)]
forcer = os.environ.get("FORCER") == "true"
go, fen, slots, cle = False, "", [], ""
if forcer:
    go, fen, slots, cle = True, "de 16h hier à maintenant", [n + dt.timedelta(minutes=20)], "forcer"
else:
    for nom, dep, f, hs, tol in blocs:
        k = f"{jour}-{nom}"
        st = etat.get(k, {})
        dernier = hs[-1][0] * 60 + hs[-1][1]
        if st.get("done") or m < dep or m > dernier + tol:
            continue
        t, prec = [], None
        for h_, mi_ in hs:
            c = n.replace(hour=h_, minute=mi_, second=0, microsecond=0)
            c = max(c, n + dt.timedelta(minutes=10)) if prec is None else max(c, prec + dt.timedelta(minutes=15))
            t.append(c); prec = c
        go, fen, slots, cle = True, f, t, k
        break
print("go=" + ("true" if go else "false"))
print("fenetre=" + fen)
print("cle=" + cle)
print("slots=" + ",".join(str(int(x.timestamp())) for x in slots))
