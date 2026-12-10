#!/usr/bin/env python3
"""Generates assets/activity.svg from the GitHub GraphQL API (stdlib only).

Env:  GITHUB_TOKEN  token (PAT with read:user needed to count private activity)
      GH_LOGIN      GitHub username (default AT95BL)
      MOCK=1        render with fake data (no network) for local preview
Usage: python3 scripts/generate_activity.py [output.svg]
"""
import json, os, random, sys, urllib.request
from datetime import datetime, timedelta, timezone
from html import escape

LOGIN = os.environ.get("GH_LOGIN", "AT95BL")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = sys.argv[1] if len(sys.argv) > 1 else "assets/activity.svg"
MOCK = os.environ.get("MOCK") == "1"
API = "https://api.github.com/graphql"

Q_USER = "query($l:String!){user(login:$l){createdAt repositories(privacy:PUBLIC,ownerAffiliations:OWNER){totalCount}}}"
Q_RANGE = """query($l:String!,$f:DateTime!,$t:DateTime!){user(login:$l){contributionsCollection(from:$f,to:$t){
totalCommitContributions totalPullRequestContributions totalPullRequestReviewContributions
contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}}}"""

def gql(query, **vars):
    req = urllib.request.Request(API, json.dumps({"query": query, "variables": vars}).encode(),
        {"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": "activity-card"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]

iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
now = datetime.now(timezone.utc)

def mock_collection(start, end):
    days, d = [], start
    while d <= end:
        c = random.choice([0, 0, 0, 1, 2, 4, 7, 11]) if d.weekday() < 5 else random.choice([0, 0, 0, 1, 3])
        lvl = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"][0 if c == 0 else 1 if c < 3 else 2 if c < 6 else 3 if c < 9 else 4]
        days.append({"date": d.strftime("%Y-%m-%d"), "contributionCount": c, "contributionLevel": lvl})
        d += timedelta(days=1)
    weeks = [{"contributionDays": days[i:i + 7]} for i in range(0, len(days), 7)]
    return {"totalCommitContributions": sum(x["contributionCount"] for x in days) * 9 // 10,
            "totalPullRequestContributions": 7, "totalPullRequestReviewContributions": 0,
            "contributionCalendar": {"totalContributions": sum(x["contributionCount"] for x in days), "weeks": weeks}}

def fetch(f, t):
    return mock_collection(f, t) if MOCK else gql(Q_RANGE, l=LOGIN, f=iso(f), t=iso(t))["contributionsCollection"]

# ---- collect data ----
if MOCK:
    created, repos = datetime(2020, 10, 1, tzinfo=timezone.utc), 31
else:
    u = gql(Q_USER, l=LOGIN)
    created, repos = datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00")), u["repositories"]["totalCount"]

by_year = {}
for y in range(created.year, now.year + 1):
    f = max(created, datetime(y, 1, 1, tzinfo=timezone.utc))
    t = min(now, datetime(y, 12, 31, 23, 59, 59, tzinfo=timezone.utc))
    by_year[y] = fetch(f, t)["contributionCalendar"]["totalContributions"]

last = fetch(now - timedelta(days=364), now)
cal = last["contributionCalendar"]
days = [d for w in cal["weeks"] for d in w["contributionDays"]]
active = sum(1 for d in days if d["contributionCount"] > 0)
stats = [
    (f"{sum(by_year.values()):,}", "LIFETIME CONTRIBUTIONS"), (f"{cal['totalContributions']:,}", "CONTRIBUTIONS / 365 DAYS"),
    (f"{last['totalCommitContributions']:,}", "COMMIT CONTRIBUTIONS / 365D"), (f"{active}", "ACTIVE DAYS / 365D"),
    (f"{last['totalPullRequestContributions']}", "PULL REQUESTS / 365D"), (f"{last['totalPullRequestReviewContributions']}", "PR REVIEWS / 365D"),
    (f"{repos}", "PUBLIC REPOSITORIES"), (f"{created.year}", "GITHUB MEMBER SINCE"),
]

# ---- render ----
W, PAD = 880, 32
FONT = "'Segoe UI','Helvetica Neue',Arial,sans-serif"
LEVELS = {"NONE": "#161b22", "FIRST_QUARTILE": "#0c3b4a", "SECOND_QUARTILE": "#0e6577", "THIRD_QUARTILE": "#14a3b8", "FOURTH_QUARTILE": "#22d3ee"}
o = []
a = o.append
a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="560" viewBox="0 0 {W} 560" role="img" aria-label="GitHub engineering activity for {escape(LOGIN)}">')
a('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#3B82F6"/><stop offset="1" stop-color="#22D3EE"/></linearGradient></defs>')
a(f'<rect x="0.5" y="0.5" width="{W-1}" height="559" rx="8" fill="#0d1117" stroke="#30363d"/>')
a(f'<rect x="{PAD}" y="26" width="30" height="4" fill="url(#g)"/>')
a(f'<g font-family="{FONT}">')
a(f'<text x="{PAD}" y="58" font-size="22" font-weight="700" fill="#e6edf3">Engineering activity</text>')
a(f'<text x="{PAD}" y="76" font-size="11" fill="#8b949e">Public activity (+ private if enabled) available through GitHub</text>')

colw = (W - 2 * PAD) / 4
for i, (val, label) in enumerate(stats):
    x, y = PAD + (i % 4) * colw, 116 + (i // 4) * 62
    a(f'<text x="{x:.0f}" y="{y}" font-size="24" font-weight="700" fill="#e6edf3">{escape(val)}</text>')
    a(f'<text x="{x:.0f}" y="{y+16}" font-size="9.5" letter-spacing="0.8" fill="#8b949e">{label}</text>')

a(f'<line x1="{PAD}" y1="226" x2="{W-PAD}" y2="226" stroke="#21262d"/>')
a(f'<text x="{PAD}" y="248" font-size="11" font-weight="600" fill="#c9d1d9">Contribution calendar / last 365 days (UTC)</text>')
cs, gap = 11, 3
for wi, w in enumerate(cal["weeks"]):
    for di, d in enumerate(w["contributionDays"]):
        a(f'<rect x="{PAD + wi*(cs+gap)}" y="{260 + di*(cs+gap)}" width="{cs}" height="{cs}" rx="2" fill="{LEVELS.get(d["contributionLevel"], LEVELS["NONE"])}"><title>{d["date"]}: {d["contributionCount"]}</title></rect>')

a(f'<line x1="{PAD}" y1="370" x2="{W-PAD}" y2="370" stroke="#21262d"/>')
a(f'<text x="{PAD}" y="392" font-size="11" font-weight="600" fill="#c9d1d9">Contributions by calendar year</text>')
years = sorted(by_year)
peak = max(by_year.values()) or 1
slot = (W - 2 * PAD) / max(len(years), 1)
base, maxh = 490, 70
for i, y in enumerate(years):
    h = max(3, by_year[y] / peak * maxh)
    cx = PAD + slot * i + slot / 2
    a(f'<rect x="{cx-15:.0f}" y="{base-h:.0f}" width="30" height="{h:.0f}" rx="2" fill="url(#g)"/>')
    a(f'<text x="{cx:.0f}" y="{base-h-6:.0f}" font-size="10" font-weight="600" text-anchor="middle" fill="#c9d1d9">{by_year[y]:,}</text>')
    a(f'<text x="{cx:.0f}" y="{base+16}" font-size="10" text-anchor="middle" fill="#8b949e">{y}</text>')

a(f'<text x="{PAD}" y="534" font-size="9.5" fill="#6e7681">Totals follow GitHub contribution rules; inaccessible activity may be anonymized or excluded.</text>')
a(f'<text x="{PAD}" y="548" font-size="9.5" fill="#6e7681">Updated {now.strftime("%Y-%m-%d %H:%M")} UTC</text>')
a('</g></svg>')

os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
open(OUT, "w", encoding="utf-8").write("\n".join(o))
print(f"wrote {OUT}")
