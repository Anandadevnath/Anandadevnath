"""Draw activity.svg and about.svg from GitHub data. Needs GITHUB_TOKEN and GITHUB_USER."""
import json
import os
import textwrap
import urllib.request
from collections import Counter
from datetime import date
from html import escape

QUERY = """query($u:String!){user(login:$u){name bio createdAt followers{totalCount} following{totalCount}
repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,orderBy:{field:STARGAZERS,direction:DESC}){
totalCount nodes{stargazerCount primaryLanguage{name}}}
contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount contributionLevel weekday}}}}}}"""
# One theme for both cards: teal from the banner, no background so the page shows through.
ACCENT, STRONG, MUTED, GRID = "#56c2b0", "#e6edf3", "#8b949e", "#30363d"
COLORS = {"NONE": "#21262d", "FIRST_QUARTILE": "#173f3a", "SECOND_QUARTILE": "#22675d",
          "THIRD_QUARTILE": "#359588", "FOURTH_QUARTILE": "#6fdcc8"}
LIGHT = dict(zip((ACCENT, STRONG, MUTED, GRID, *COLORS.values()),
                 ("#0f766e", "#1f2328", "#59636e", "#d1d9e0", "#ebedf0", "#b7e4dc", "#6fcabd", "#2f9e90", "#0f6b62")))
STYLE = ("<style>@media (prefers-color-scheme: light){"
         + "".join(f'[fill="{d}"]{{fill:{l}}}[stroke="{d}"]{{stroke:{l}}}[stop-color="{d}"]{{stop-color:{l}}}'
                   for d, l in LIGHT.items())
         + "}</style>")
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def fetch(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": user}}).encode(),
        {"Authorization": f"bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if "errors" in body:
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def streaks(counts):
    longest = run = 0
    for n in counts:
        run = run + 1 if n else 0
        longest = max(longest, run)
    current = 0
    # An empty today does not break the streak yet.
    for n in reversed(counts if counts[-1] else counts[:-1]):
        if not n:
            break
        current += 1
    return current, longest


def label(day):
    d = date.fromisoformat(day)
    return f"{d:%b} {d.day}"


def text(x, y, body, size=12, fill=MUTED, extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{body}</text>'


def uptime(created, today):
    months = (today.year - created.year) * 12 + today.month - created.month - (today.day < created.day)
    return f"{months // 12} years, {months % 12} months on GitHub"


def top_languages(repos):
    counts = Counter(r["primaryLanguage"]["name"] for r in repos if r["primaryLanguage"])
    return ", ".join(name for name, _ in counts.most_common(4))


def prompt(user, y, command):
    return text(40, y, f'<tspan fill="{ACCENT}" font-weight="700">{user.lower()}@github</tspan>:~$ {command}', 14)


def render_about(user, data):
    cal = data["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    counts = [d["contributionCount"] for d in days]
    current, longest = streaks(counts)
    repos = data["repositories"]
    since = date.fromisoformat(data["createdAt"][:10])
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="860" height="420" viewBox="0 0 860 420" '
           f'font-family="{FONT}" role="img" aria-label="About {user}">', STYLE,
           prompt(user, 24, "neofetch")]

    # textLength pins the columns, so any fallback monospace font lines up.
    def row(y, x, key, value, width):
        dots = "." * max(2, width - len(key) - len(str(value)) - 5)
        out.append(text(x, y, f'. <tspan fill="{ACCENT}">{key}:</tspan> {dots} <tspan fill="{STRONG}">{value}</tspan>',
                        14, extra=f'textLength="{width * 9}" lengthAdjust="spacingAndGlyphs"'))

    def heading(y, title):
        out.append(text(40, y, f'- <tspan fill="{ACCENT}" font-weight="700">{title}</tspan> {"─" * (83 - len(title))}',
                        14, extra='textLength="780" lengthAdjust="spacingAndGlyphs"'))

    heading(64, "About")
    out.append(text(58, 88, escape(textwrap.shorten(data["bio"] or "", 80, placeholder="...")), 14, STRONG))
    for y, key, value in ((116, "Name", escape(data["name"] or user)), (138, "Role", "Frontend or full-stack engineer"),
                          (160, "Uptime", uptime(since, date.today())),
                          (182, "Languages", escape(top_languages(repos["nodes"])))):
        row(y, 40, key, value, 86)
    heading(224, "Contact")
    row(248, 40, "GitHub", f"github.com/{user.lower()}", 86)
    heading(290, "GitHub Stats")
    stars = sum(r["stargazerCount"] for r in repos["nodes"])
    for i, (a, x, b, y) in enumerate((
            ("Repos", repos["totalCount"], "Stars", stars),
            ("Followers", data["followers"]["totalCount"], "Following", data["following"]["totalCount"]),
            ("Contributions", f'{cal["totalContributions"]:,}', "Active days", sum(map(bool, counts))),
            ("Streak", f"{current}d", "Best streak", f"{longest}d"))):
        row(314 + i * 22, 40, a, x, 41)
        out.append(text(424, 314 + i * 22, "|", 14))
        row(314 + i * 22, 451, b, y, 41)
    out.append("</svg>")
    return "\n".join(out)


def render(user, cal):
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    recent = days[-90:]
    counts = [d["contributionCount"] for d in recent]
    current, longest = streaks([d["contributionCount"] for d in days])
    peak = max(range(len(counts)), key=counts.__getitem__)
    top = max(10, -(-counts[peak] // 10) * 10)
    xs = [76 + i * 744 / max(1, len(counts) - 1) for i in range(len(counts))]
    ys = [360 - n * 180 / top for n in counts]

    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="860" height="560" viewBox="0 0 860 560" '
           f'font-family="{FONT}" role="img" aria-label="{sum(counts)} contributions by {user} in the last 90 days">',
           STYLE,
           f'<defs><linearGradient id="a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".45"/>'
           f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></linearGradient></defs>',
           prompt(user, 32, "git log --activity")]

    stats = [(sum(counts), "contributions · last 90 days"), (sum(map(bool, counts)), "active days"),
             (counts[peak], f"best day · {label(recent[peak]['date'])}"), (f"{current}d", "current streak")]
    for i, (value, caption) in enumerate(stats):
        x = (40, 300, 480, 660)[i]
        out += [text(x, 90, value, 28, ACCENT if i == 0 else STRONG, 'font-weight="700"'),
                text(x, 112, caption)]

    for i in range(5):
        y = 360 - i * 45
        out += [f'<path d="M76 {y}H820" stroke="{GRID}" stroke-dasharray="3 5"/>',
                text(64, y + 4, f"{top * i / 4:g}", 11, extra='text-anchor="end"')]
    out += [text(f"{xs[i]:.1f}", 380, f"{date.fromisoformat(d['date']):%b}", 11, extra='text-anchor="middle"')
            for i, d in enumerate(recent) if d["date"].endswith("-01")]

    # Horizontal tangents keep the curve from dipping below zero.
    line = f"M{xs[0]:.1f} {ys[0]:.1f}"
    for x0, y0, x1, y1 in zip(xs, ys, xs[1:], ys[1:]):
        mid = (x0 + x1) / 2
        line += f"C{mid:.1f} {y0:.1f} {mid:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    out += [f'<path d="{line}L{xs[-1]:.1f} 360L{xs[0]:.1f} 360Z" fill="url(#a)"/>',
            f'<path d="{line}" fill="none" stroke="{ACCENT}" stroke-width="2.5"/>',
            f'<circle cx="{xs[peak]:.1f}" cy="{ys[peak]:.1f}" r="5" fill="none" stroke="{ACCENT}" stroke-width="2.5"/>']

    px, py = xs[peak], ys[peak]
    bx = px - 154 if px > 240 else px + 12
    out += [f'<rect x="{bx:.1f}" y="{py - 12:.1f}" width="142" height="24" rx="12" fill="none" stroke="{ACCENT}"/>',
            text(f"{bx + 71:.1f}", f"{py + 4:.1f}", f"Peak · {label(recent[peak]['date'])} · {counts[peak]}",
                 11, STRONG, 'font-weight="700" text-anchor="middle"')]

    out.append(text(40, 418, f'<tspan fill="{STRONG}" font-weight="700">{cal["totalContributions"]:,} contributions in the last year</tspan>'
                             f" · longest streak {longest} days"))
    for col, week in enumerate(cal["weeks"]):
        out += [f'<rect x="{40 + col * 14.7:.1f}" y="{434 + d["weekday"] * 14}" width="11" height="11" rx="2.5" '
                f'fill="{COLORS[d["contributionLevel"]]}"/>' for d in week["contributionDays"]]
    out.append(text(714, 548, "Less", 11))
    out += [f'<rect x="{744 + i * 14}" y="539" width="11" height="11" rx="2.5" fill="{c}"/>'
            for i, c in enumerate(COLORS.values())]
    out += [text(816, 548, "More", 11), "</svg>"]
    return "\n".join(out)


if __name__ == "__main__":
    assert streaks([1, 1, 1, 0, 1, 1, 0]) == (2, 3)
    assert streaks([0]) == (0, 0)
    assert uptime(date(2024, 3, 20), date(2026, 12, 19)) == "2 years, 8 months on GitHub"
    name = os.environ["GITHUB_USER"]
    data = fetch(name, os.environ["GITHUB_TOKEN"])
    calendar = data["contributionsCollection"]["contributionCalendar"]
    with open("activity.svg", "w", encoding="utf-8") as f:
        f.write(render(name, calendar) + "\n")
    with open("about.svg", "w", encoding="utf-8") as f:
        f.write(render_about(name, data) + "\n")
