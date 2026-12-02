import datetime as dt, json, os, zoneinfo
p = zoneinfo.ZoneInfo("Europe/Paris"); n = dt.datetime.now(p)
m = n.hour * 60 + n.minute
jour = n.strftime("%Y-%m-%d")
etat = json.load(open("sport_state.json")) if os.path.exists("sport_state.json") else {}
# nom, minute de départ, fenêtre de veille, heures de publication, retard maximum toléré (minutes après le dernier créneau)
blocs = [("matin", 330, "de 21h hier à 5h30", [(6, 0), (6, 15), (6, 30)], 60),
         ("8h", 450, "de 16h hier à 7h30", [(8, 0)], 120),
         ("12h", 690, "de 8h à 11h30", [(12, 0)], 120),
         ("16h", 930, "de 12h à 15h30", [(16, 0)], 120)]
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
