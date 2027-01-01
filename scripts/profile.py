"""Publish public GitHub statistics and portfolio data."""
from lines import public_stats
from cards import activity_card, language_card
from datetime import date
from html.parser import HTMLParser
import json
from pathlib import Path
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


STEP_MS = 336


def pacman(columns):
    """Move one cell per bite, following the same zigzag as the calendar."""
    path = ["M30.5 64.5"]
    for row in range(7):
        end = columns - 1 if row % 2 == 0 else 0
        path.append(f"V{64.5 + row * 16} H{30.5 + end * 16}")
    duration = (columns * 7 - 1) * STEP_MS
    return f"""
<style>
#pacman {{display:none}}
@media (prefers-reduced-motion: no-preference) {{
  #pacman {{
    display:inline;
    offset-path:path('{" ".join(path)}');
    offset-rotate:auto;
    animation:travel {duration}ms linear infinite;
  }}
  #pacman .jaw {{animation:bite {STEP_MS}ms ease-in-out infinite}}
  #weeks rect {{
    transform-box:fill-box;
    transform-origin:center;
    animation:eat {duration}ms linear var(--hit) infinite;
  }}
  @keyframes travel {{
    0%,99.7% {{opacity:1}}
    100% {{offset-distance:100%;opacity:0}}
  }}
  @keyframes bite {{
    0%,100% {{transform:rotate(0deg)}}
    50% {{transform:rotate(-26.565deg)}}
  }}
  @keyframes eat {{
    0%,16%,100% {{transform:scale(1)}}
    .12%,14% {{transform:scale(0)}}
  }}
}}
</style>
<g id="pacman" fill="#ffcc00">
  <path d="M0 -12A12 12 0 0 0 0 12Z"/>
  <path class="jaw" d="M-12 0a12 12 0 0 1 24 0Z"/>
  <g transform="scale(1 -1)"><path class="jaw" d="M-12 0a12 12 0 0 1 24 0Z"/></g>
</g>"""


def graph(days):
    colors = ["#151b23", "#033a16", "#196c2e", "#2ea043", "#56d364"]
    cells = []
    offset = (date.fromisoformat(days[0][0]).weekday() + 1) % 7
    columns = (offset + len(days) + 6) // 7
    for i, (day, level, count) in enumerate(days, offset):
        col, row = divmod(i, 7)
        x, y = 24 + 16 * col, 58 + 16 * row
        step = row * columns + (col if row % 2 == 0 else columns - 1 - col)
        cells.append(f'<rect style="--hit:{step * STEP_MS}ms" x="{x}" y="{y}" width="13" height="13" rx="3" fill="{colors[level]}"><title>{day} · {count}</title></rect>')
    width = 48 + columns * 16
    total = sum(day[2] for day in days)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 194" role="img">
<title>{USER} · {total:,} contributions · {days[0][0]} – {days[-1][0]}</title>
<rect width="100%" height="100%" rx="12" fill="#0d1117"/>
<g font-family="Arial,sans-serif" font-size="16">
<text x="24" y="35" fill="#f0f6fc" font-weight="600">{total:,} contributions · @{USER}</text>
<text x="{width-24}" y="35" text-anchor="end" fill="#c6d6e5">{days[0][0]} – {days[-1][0]}</text>
</g>
<g id="weeks">{chr(10).join(cells)}</g>
{pacman(columns)}
</svg>
"""


if __name__ == "__main__":
    calendar = Calendar()
    request = Request(f"https://github.com/users/{USER}/contributions", headers={"Accept-Language": "en"})
    with urlopen(request, timeout=20) as response:
        calendar.feed(response.read().decode())
    days = calendar.days()
    stars, commits, prs, langs = public_stats(USER)
    profile = {"days": days, "code": langs}
    Path("assets/github-activity.svg").write_text(activity_card(stars, commits, prs, days))
    Path("assets/github-languages.svg").write_text(language_card(langs))
    Path("assets/contributions.svg").write_text(graph(days))
    Path("assets/profile.json").write_text(json.dumps(profile, separators=(",", ":")) + "\n")
