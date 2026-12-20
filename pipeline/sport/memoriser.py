import json, os
pub = int(open("work/pub_count").read().strip() or 0) if os.path.exists("work/pub_count") else 0
e = json.load(open("sport_state.json")) if os.path.exists("sport_state.json") else {}
st = e.get(os.environ["CLE"], {"tries": 0})
st["tries"] = st.get("tries", 0) + 1
st["done"] = pub > 0 or st["tries"] >= 3
st["publiees"] = pub
e[os.environ["CLE"]] = st
e = dict(sorted(e.items())[-150:])
json.dump(e, open("sport_state.json", "w"), indent=1)
