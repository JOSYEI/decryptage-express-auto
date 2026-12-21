import json, os

cle = os.environ["CLE"]
pub = int(open("work/pub_count").read().strip() or 0) if os.path.exists("work/pub_count") else 0
e = json.load(open("sport_state.json")) if os.path.exists("sport_state.json") else {}
st = e.get(cle, {"tries": 0})
st["tries"] = st.get("tries", 0) + 1

if cle.endswith("-plan"):
    # Le plan n'est fait que s'il existe vraiment pour aujourd'hui : sinon on retente plus tard
    # (une tentative ratée ne doit pas condamner la journée).
    jour = cle[: -len("-plan")]
    try:
        ok = json.load(open("plan_jour.json")).get("jour") == jour
    except (OSError, ValueError, AttributeError):
        ok = False
    st["done"] = ok or st["tries"] >= 8
else:
    st["done"] = pub > 0 or st["tries"] >= 5

st["publiees"] = pub
e[cle] = st
e = dict(sorted(e.items())[-150:])
json.dump(e, open("sport_state.json", "w"), indent=1)
