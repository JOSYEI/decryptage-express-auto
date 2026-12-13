"""Série Rugby 2026. Facebook uniquement, via le scénario Make de la boucle sport."""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request as http
from datetime import datetime, timedelta, timezone

# Paris reste à UTC+1 sur toute la période autorisée.
PARIS = timezone(timedelta(hours=1))
DAYS = [f"2026-12-{day}" for day in range(14, 26)]
ACTIVE = frozenset(DAYS[6:])
REPO = "JOSYEI/decryptage-express-auto"
API = f"repos/{REPO}"
DIGEST = "5b3565614dbe441cbd3fcde832e749507600c82d2a7c5d8ae262abe6fe48c210"
DRAFT = "de-quiz-fb-202612"
ASSET = "quiz-rugby-202612-fb.json"


def gh(endpoint, *args):
    return subprocess.run(
        ["gh", "api", f"{API}/{endpoint}", *args], capture_output=True,
        check=True, timeout=30
    ).stdout


def load_calendar():
    releases = json.loads(gh("releases?per_page=100"))
    draft, = [r for r in releases if r["draft"] and r["name"] == DRAFT]
    asset, = [a for a in draft["assets"] if a["name"] == ASSET and a["state"] == "uploaded"]
    data = gh(f"releases/assets/{asset['id']}", "-H", "Accept: application/octet-stream")
    return parse_calendar(data)


def parse_calendar(data):
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("calendrier modifié")
    items = json.loads(data.decode("utf-8-sig"))
    if [q["date"] for q in items] != DAYS or len(set(q["sha256"] for q in items)) != 12:
        raise ValueError("ordre ou nombre de vidéos")
    for ep, q in enumerate(items, 1):
        if not (q["title"].startswith(f"Quiz Rugby {ep:02d} - ") and q["description"]
                and re.fullmatch(r"https://static\.metricool\.com/planner/\d+/\d+-file-\d+\.mp4", q["video_url"])):
            raise ValueError("métadonnées")
    return {q["date"]: q for q in items}


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def verify(q):
    with http.build_opener(NoRedirect).open(q["video_url"], timeout=35) as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != q["sha256"].lower():
            raise ValueError("vidéo différente")


def payload(q):
    return dict(full=True, skip_youtube=True, ig_metricool=True, mode="short",
                title=q["title"], fb_text=q["description"], video_url=q["video_url"])


def send(q):
    req = http.Request(os.environ["HOOK"], data=json.dumps(payload(q)).encode(),
                       headers={"Content-Type": "application/json"}, method="POST")
    with http.build_opener(NoRedirect).open(req, timeout=60) as response:
        if not 200 <= response.status < 300:
            raise RuntimeError("Make")


def mark(day, status):
    # Création atomique sans SHA. GitHub refuse de remplacer un marqueur existant.
    # Le journal public ne contient ni adresse vidéo ni contenu inédit.
    content = base64.b64encode(f"{day} {status}\n".encode()).decode()
    gh(f"contents/journal/quiz-fb/{day}-{status}.txt", "--method", "PUT",
       "-f", "branch=main", "-f", f"message=Quiz Facebook {day} {status}",
       "-f", f"content={content}")


def now():
    return datetime.now(PARIS)


def run():
    t = now()
    day = t.date().isoformat()
    slot = t.replace(hour=11, minute=0, second=0, microsecond=0)
    if day not in ACTIVE or not -600 <= (slot - t).total_seconds() <= 180:
        return
    if (os.getenv("GITHUB_REPOSITORY") != REPO or os.getenv("GITHUB_REF") != "refs/heads/main"
            or os.getenv("FORCER") == "true" or not os.getenv("HOOK")
            or os.getenv("GITHUB_EVENT_NAME") not in {"schedule", "workflow_dispatch"}):
        return
    if os.path.exists(f"journal/quiz-fb/{day}-reserve.txt"):
        return
    q = load_calendar()[day]
    verify(q)
    time.sleep(max(0, (slot - now()).total_seconds() - 3))
    if not -3.1 <= (now() - slot).total_seconds() <= 600:
        return
    mark(day, "reserve")
    # Même après une coupure réseau, ne jamais renvoyer automatiquement.
    time.sleep(max(0, (slot - now()).total_seconds()))
    if 0 <= (now() - slot).total_seconds() <= 600:
        send(q)
        print(f"Quiz Facebook {day} accepté par Make")
        mark(day, "accepte")


def check():
    rows = load_calendar()
    for i, q in enumerate(rows.values(), 1):
        verify(q)
        print(f"Quiz {i:02} OK", flush=True)
    print("12 MP4 validés. Aucun envoi.")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--check"]:
            check()
        elif sys.argv[1:] == ["--live"]:
            run()
        else:
            sys.exit(2)
    except Exception as exc:
        # Les erreurs brutes peuvent contenir des URL privées.
        print(f"::warning::Quiz Facebook en échec ({type(exc).__name__})", file=sys.stderr)
        sys.exit(1)
