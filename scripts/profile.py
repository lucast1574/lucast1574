"""Publish only public GitHub calendar data and language totals."""
from collections import Counter
from datetime import date
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
from urllib.request import Request, urlopen

USER = "lucast1574"


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.tip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs:
            self.cells[attrs["id"]] = (attrs["data-date"], int(attrs["data-level"]))
        if tag == "tool-tip":
            self.tip = attrs.get("for")

    def handle_data(self, text):
        if self.tip in self.cells and "contribution" in text:
            number = text.split()[0].replace(",", "")
            self.counts[self.tip] = 0 if number == "No" else int(number)

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tip = None

    def days(self):
        if not 360 <= len(self.cells) <= 371 or self.cells.keys() != self.counts.keys():
            raise ValueError("Incomplete public contribution calendar")
        days = sorted((day, level, self.counts[key]) for key, (day, level) in self.cells.items())
        if (date.fromisoformat(days[-1][0]) - date.fromisoformat(days[0][0])).days != len(days) - 1:
            raise ValueError("Non-contiguous calendar")
        return days


def languages():
    query = """query($login: String!, $endCursor: String) {
      user(login: $login) {
        repositories(first: 100, after: $endCursor, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
          pageInfo { hasNextPage endCursor }
          nodes { primaryLanguage { name color } }
        }
      }
    }"""
    raw = subprocess.check_output(["gh", "api", "graphql", "--paginate", "--slurp",
                                   "-f", "query=" + query, "-f", "login=" + USER])
    counts = Counter()
    colors = {}
    for page in json.loads(raw):
        for repo in page["data"]["user"]["repositories"]["nodes"]:
            lang = repo["primaryLanguage"]
            if lang and lang["name"] not in {"HTML", "CSS", "Dockerfile"}:
                counts[lang["name"]] += 1
                colors[lang["name"]] = lang["color"] or "#8b949e"
    if not counts:
        raise ValueError("No language data")
    return [dict(name=name, count=count, color=colors[name])
            for name, count in sorted(counts.items(), key=lambda entry: (-entry[1], entry[0]))]


def graph(days):
    colors = ["#212830", "#0e4429", "#006d32", "#26a641", "#39d353"]
    cells, peaks = [], {}
    offset = (date.fromisoformat(days[0][0]).weekday() + 1) % 7
    for i, (day, level, count) in enumerate(days, offset):
        col, row = divmod(i, 7)
        x, y = 24 + 16 * col, 58 + 16 * row
        cells.append(f'<rect x="{x}" y="{y}" width="13" height="13" rx="3" fill="{colors[level]}"><title>{day} · {count}</title></rect>')
        if col not in peaks or count > peaks[col][0]:
            peaks[col] = (count, f'{x + 6} {y + 6}')
    route = [point for _, point in peaks.values()]
    width = 48 + len(route) * 16
    total = sum(day[2] for day in days)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 194" role="img">
<title>{USER} · {total:,} contributions · {days[0][0]} – {days[-1][0]}</title>
<style>
.trail {{stroke-dasharray:4 96; animation:travel 14s linear infinite}}
@keyframes travel {{from {{stroke-dashoffset:4}} to {{stroke-dashoffset:-100}}}}
@media(prefers-reduced-motion:reduce) {{.trail {{display:none}}}}
</style>
<rect width="100%" height="100%" rx="12" fill="#0d1117"/>
<g font-family="system-ui,sans-serif" font-size="16">
<text x="24" y="35" fill="#f0f6fc">{total:,} contributions · @{USER}</text>
<text x="{width-24}" y="35" text-anchor="end" fill="#b1bac4">{days[0][0]} – {days[-1][0]}</text>
</g>
{chr(10).join(cells)}
<path class="trail" pathLength="100" fill="none" stroke="#c7a4ff" stroke-width="10" stroke-linejoin="round" stroke-linecap="round" d="M{' L'.join(route)}"/>
</svg>
"""


if __name__ == "__main__":
    calendar = Calendar()
    request = Request(f"https://github.com/users/{USER}/contributions", headers={"Accept-Language": "en"})
    with urlopen(request, timeout=20) as response:
        calendar.feed(response.read().decode())
    days = calendar.days()
    profile = {"days": days, "languages": languages()}
    Path("assets/contributions.svg").write_text(graph(days))
    Path("assets/profile.json").write_text(json.dumps(profile, separators=(",", ":")) + "\n")
