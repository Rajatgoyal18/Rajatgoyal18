"""Generate on-brand GitHub stats SVGs for the profile README.

Writes assets/stats.svg and assets/activity.svg. Needs no third-party server:
it reads the GitHub GraphQL API with the workflow token.

Usage:  GITHUB_TOKEN=... python .github/scripts/stats.py <username>
        python .github/scripts/stats.py <username> --mock   (sample data, for previewing)
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.request
from xml.sax.saxutils import escape

BG, TEXT, MUTED, DIM, ACCENT = "#0B0B0C", "#FAFAFA", "#8A8A93", "#6B6B75", "#D4FF3F"
SANS = "'Inter','Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif"
MONO = "'JetBrains Mono','SFMono-Regular','Cascadia Code',Consolas,'Liberation Mono',monospace"
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "assets")

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100,
                 orderBy: {field: STARGAZERS, direction: DESC}) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]["user"]


def mock():
    today = dt.date.today()
    start = today - dt.timedelta(days=364 + (today.weekday() + 1) % 7)
    days = [{"date": (start + dt.timedelta(d)).isoformat(),
             "contributionCount": random.choice([0, 0, 0, 1, 2, 3, 5, 8, 12])}
            for d in range((today - start).days + 1)]
    weeks = [{"contributionDays": days[i:i + 7]} for i in range(0, len(days), 7)]
    langs = [("JavaScript", 52000), ("TypeScript", 30000), ("Python", 18000),
             ("HTML", 12000), ("CSS", 9000), ("Java", 5000)]
    return {
        "followers": {"totalCount": 42},
        "repositories": {"totalCount": 18, "nodes": [{"stargazerCount": 3, "languages": {
            "edges": [{"size": s, "node": {"name": n}} for n, s in langs]}}]},
        "contributionsCollection": {
            "totalCommitContributions": 612, "totalPullRequestContributions": 37,
            "totalIssueContributions": 12, "restrictedContributionsCount": 0,
            "contributionCalendar": {"totalContributions": sum(d["contributionCount"] for d in days),
                                     "weeks": weeks}},
    }


def streaks(days):
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    i = len(counts) - 1
    if counts and counts[-1] == 0:  # today not counted yet: don't break the streak
        i -= 1
    while i >= 0 and counts[i]:
        current += 1
        i -= 1
    return current, longest


def fmt(n):
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 10000 else f"{n:,}"


STYLE = f"""<style>
.sans{{font-family:{SANS}}} .mono{{font-family:{MONO}}}
@keyframes rise{{from{{opacity:0;transform:translateY(12px)}}to{{opacity:1;transform:translateY(0)}}}}
@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}}
.a{{animation:rise .8s cubic-bezier(.2,.7,.2,1) both}}
.f{{animation:fade .6s ease both}}
</style>"""


def card(w, h, body, label_l, label_r):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">
<defs><clipPath id="c"><rect width="{w}" height="{h}" rx="24"/></clipPath>{STYLE}</defs>
<g clip-path="url(#c)">
<rect width="{w}" height="{h}" fill="{BG}"/>
<g class="mono" font-size="13" letter-spacing="3">
<text x="56" y="52" fill="{ACCENT}">{escape(label_l)}</text>
<text x="{w - 56}" y="52" text-anchor="end" fill="{DIM}">{escape(label_r)}</text>
</g>
<line x1="56" y1="78" x2="{w - 56}" y2="78" stroke="#FFFFFF" stroke-opacity="0.09"/>
{body}
</g>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="23.5" stroke="#FFFFFF" stroke-opacity="0.08"/>
</svg>
"""


def stats_svg(u):
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    cur, longest = streaks(days)
    stars = sum(r["stargazerCount"] for r in u["repositories"]["nodes"])
    total = cc["contributionCalendar"]["totalContributions"]

    metrics = [
        ("CONTRIBUTIONS", fmt(total), "LAST 12 MONTHS"),
        ("COMMITS", fmt(cc["totalCommitContributions"]), "THIS YEAR"),
        ("PULL REQUESTS", fmt(cc["totalPullRequestContributions"]), "THIS YEAR"),
        ("CURRENT STREAK", f"{cur}d", "DAYS IN A ROW"),
        ("LONGEST STREAK", f"{longest}d", "LAST 12 MONTHS"),
        ("STARS EARNED", fmt(stars), f"ACROSS {u['repositories']['totalCount']} REPOS"),
    ]
    parts = []
    for i, (label, value, sub) in enumerate(metrics):
        col, row = i % 3, i // 3
        x, y = 56 + col * 210, 118 + row * 150
        color = ACCENT if i == 3 else TEXT
        parts.append(f"""<g class="a" style="animation-delay:{0.08 * i + 0.1:.2f}s">
<line x1="{x}" y1="{y}" x2="{x + 180}" y2="{y}" stroke="#FFFFFF" stroke-opacity="0.12"/>
<text x="{x}" y="{y + 28}" class="mono" font-size="11" letter-spacing="2.5" fill="{DIM}">{label}</text>
<text x="{x - 2}" y="{y + 88}" class="sans" font-size="52" font-weight="800" letter-spacing="-2" fill="{color}">{value}</text>
<text x="{x}" y="{y + 114}" class="mono" font-size="10" letter-spacing="2" fill="{MUTED}" fill-opacity="0.7">{escape(sub)}</text>
</g>""")

    # languages
    sizes = {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    top = sorted(sizes.items(), key=lambda kv: -kv[1])[:6]
    tot = sum(s for _, s in top) or 1
    lx, lw = 740, 404
    parts.append(f'<line x1="700" y1="118" x2="700" y2="382" stroke="#FFFFFF" stroke-opacity="0.08"/>')
    parts.append(f'<text x="{lx}" y="146" class="mono f" font-size="11" letter-spacing="2.5" fill="{DIM}">TOP LANGUAGES</text>')
    shades = [1.0, 0.62, 0.42, 0.28, 0.18, 0.11]
    bx = lx
    for i, (name, s) in enumerate(top):
        w = max(lw * s / tot - 3, 2)
        fill = ACCENT if i == 0 else TEXT
        op = 1 if i == 0 else shades[i]
        parts.append(f'<rect x="{bx:.1f}" y="168" width="{w:.1f}" height="10" rx="3" fill="{fill}" fill-opacity="{op}" class="f" style="animation-delay:{0.3 + 0.08 * i:.2f}s"/>')
        bx += w + 3
    for i, (name, s) in enumerate(top):
        y = 218 + i * 30
        fill = ACCENT if i == 0 else TEXT
        op = 1 if i == 0 else max(shades[i], 0.35)
        parts.append(f"""<g class="a" style="animation-delay:{0.4 + 0.07 * i:.2f}s">
<rect x="{lx}" y="{y - 10}" width="8" height="8" rx="2" fill="{fill}" fill-opacity="{op}"/>
<text x="{lx + 22}" y="{y}" class="sans" font-size="18" fill="{TEXT}">{escape(name)}</text>
<text x="{lx + lw}" y="{y}" text-anchor="end" class="mono" font-size="13" fill="{MUTED}">{100 * s / tot:.1f}%</text>
</g>""")
    if not top:
        parts.append(f'<text x="{lx}" y="218" class="sans" font-size="18" fill="{MUTED}">No public code yet</text>')

    stamp = dt.date.today().strftime("%d %b %Y").upper()
    return card(1200, 420, "\n".join(parts), "OVERVIEW", f"UPDATED {stamp}")


def activity_svg(u):
    weeks = u["contributionsCollection"]["contributionCalendar"]["weeks"][-53:]
    flat = [d["contributionCount"] for w in weeks for d in w["contributionDays"]]
    peak = max(flat + [1])
    cell, gap = 16, 4.5
    x0, y0 = 56, 136
    step = cell + gap
    cells, months, last_month = [], [], None
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            date = dt.date.fromisoformat(d["date"])
            di = (date.weekday() + 1) % 7  # Sunday first, like GitHub
            c = d["contributionCount"]
            x, y = x0 + wi * step, y0 + di * step
            if c == 0:
                fill, op = "#FFFFFF", 0.05
            else:
                fill, op = ACCENT, 0.25 + 0.75 * min(c / (peak * 0.6), 1)
            cells.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="4" fill="{fill}" fill-opacity="{op:.2f}"/>')
        first = dt.date.fromisoformat(w["contributionDays"][0]["date"])
        if first.month != last_month and wi < len(weeks) - 2:
            months.append(f'<text x="{x0 + wi * step:.1f}" y="{y0 - 18}" class="mono" font-size="11" letter-spacing="2" fill="{DIM}">{first.strftime("%b").upper()}</text>')
            last_month = first.month
    total = u["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    legend_x = 1144 - 5 * step - 60
    legend = [f'<text x="{legend_x - 12}" y="{y0 + 7 * step + 34}" text-anchor="end" class="mono" font-size="11" letter-spacing="2" fill="{DIM}">LESS</text>']
    for i, op in enumerate([0.05, 0.3, 0.55, 0.8, 1.0]):
        fill = "#FFFFFF" if i == 0 else ACCENT
        legend.append(f'<rect x="{legend_x + i * step:.1f}" y="{y0 + 7 * step + 22}" width="{cell}" height="{cell}" rx="4" fill="{fill}" fill-opacity="{op}"/>')
    legend.append(f'<text x="{legend_x + 5 * step + 8:.1f}" y="{y0 + 7 * step + 34}" class="mono" font-size="11" letter-spacing="2" fill="{DIM}">MORE</text>')
    summary = f'<text x="56" y="{y0 + 7 * step + 34}" class="mono" font-size="11" letter-spacing="2" fill="{MUTED}"><tspan fill="{ACCENT}">{total:,}</tspan> CONTRIBUTIONS IN THE LAST YEAR</text>'
    body = (f'<g class="f" style="animation-delay:.15s">{"".join(months)}{"".join(cells)}</g>'
            + summary + "".join(legend))
    return card(1200, int(y0 + 7 * step + 76), body, "ACTIVITY", "LAST 12 MONTHS")


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: stats.py <username> [--mock]")
    login = sys.argv[1]
    if "--mock" in sys.argv:
        u = mock()
    else:
        token = os.environ.get("GH_STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("Set GITHUB_TOKEN (or GH_STATS_TOKEN)")
        u = fetch(login, token)
    os.makedirs(OUT, exist_ok=True)
    for name, svg in (("stats.svg", stats_svg(u)), ("activity.svg", activity_svg(u))):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(svg)
        print("wrote", name)


if __name__ == "__main__":
    main()
