"""Draw activity.svg from the GitHub contribution calendar. Needs GITHUB_TOKEN and GITHUB_USER."""
import json
import os
import urllib.request
from datetime import date

QUERY = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount contributionLevel weekday}}}}}}"""
COLORS = {"NONE": "#1b2232", "FIRST_QUARTILE": "#1f4a5a", "SECOND_QUARTILE": "#2b7488",
          "THIRD_QUARTILE": "#45adc4", "FOURTH_QUARTILE": "#5ee0ff"}


def fetch(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": user}}).encode(),
        {"Authorization": f"bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if "errors" in body:
        raise SystemExit(body["errors"])
    return body["data"]["user"]["contributionsCollection"]["contributionCalendar"]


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


def text(x, y, body, size=12, fill="#8b949e", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{body}</text>'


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
           f'font-family="Segoe UI,Helvetica,Arial,sans-serif" role="img" aria-label="{sum(counts)} contributions by {user} in the last 90 days">',
           '<defs><linearGradient id="a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5ee0ff" stop-opacity=".45"/>'
           '<stop offset="1" stop-color="#5ee0ff" stop-opacity="0"/></linearGradient></defs>',
           '<rect x="1" y="1" width="858" height="558" rx="18" fill="#0f131c" stroke="#263044"/>',
           text(40, 42, f"CONTRIBUTION ACTIVITY · @{user.upper()}", 12, extra='letter-spacing="3" font-weight="700"')]

    stats = [(sum(counts), "contributions · last 90 days"), (sum(map(bool, counts)), "active days"),
             (counts[peak], f"best day · {label(recent[peak]['date'])}"), (f"{current}d", "current streak")]
    for i, (value, caption) in enumerate(stats):
        x = 40 + i * 205
        out += [text(x, 90, value, 28, "#5ee0ff" if i == 0 else "#e6edf3", 'font-weight="700"'),
                text(x, 112, caption)]

    for i in range(5):
        y = 360 - i * 45
        out += [f'<path d="M76 {y}H820" stroke="#263044" stroke-dasharray="3 5"/>',
                text(64, y + 4, f"{top * i / 4:g}", 11, extra='text-anchor="end"')]
    out += [text(f"{xs[i]:.1f}", 380, f"{date.fromisoformat(d['date']):%b}", 11, extra='text-anchor="middle"')
            for i, d in enumerate(recent) if d["date"].endswith("-01")]

    # Horizontal tangents keep the curve from dipping below zero.
    line = f"M{xs[0]:.1f} {ys[0]:.1f}"
    for x0, y0, x1, y1 in zip(xs, ys, xs[1:], ys[1:]):
        mid = (x0 + x1) / 2
        line += f"C{mid:.1f} {y0:.1f} {mid:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    out += [f'<path d="{line}L{xs[-1]:.1f} 360L{xs[0]:.1f} 360Z" fill="url(#a)"/>',
            f'<path d="{line}" fill="none" stroke="#3fc5f0" stroke-width="2.5"/>',
            f'<circle cx="{xs[peak]:.1f}" cy="{ys[peak]:.1f}" r="5" fill="#0f131c" stroke="#5ee0ff" stroke-width="2.5"/>']

    px, py = xs[peak], ys[peak]
    bx = px - 154 if px > 240 else px + 12
    out += [f'<rect x="{bx:.1f}" y="{py - 12:.1f}" width="142" height="24" rx="12" fill="#0f131c" stroke="#2b7488"/>',
            text(f"{bx + 71:.1f}", f"{py + 4:.1f}", f"Peak · {label(recent[peak]['date'])} · {counts[peak]}",
                 11, "#e6edf3", 'font-weight="700" text-anchor="middle"')]

    out.append(text(40, 418, f'<tspan fill="#e6edf3" font-weight="700">{cal["totalContributions"]:,} contributions in the last year</tspan>'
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
    name = os.environ["GITHUB_USER"]
    svg = render(name, fetch(name, os.environ["GITHUB_TOKEN"]))
    with open("activity.svg", "w", encoding="utf-8") as f:
        f.write(svg + "\n")
