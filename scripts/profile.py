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


STEP_MS = 168


def arcade(columns):
    """Follow the cells in alternating directions, then fade out for the reset."""
    route = ["M30.5 64.5"]
    for row in range(7):
        end = columns - 1 if row % 2 == 0 else 0
        route.append(f"V{64.5 + row * 16} H{30.5 + end * 16}")
    duration = (columns * 7 - 1) * STEP_MS
    return f"""
<style>
.runner {{display:none}}
@media (prefers-reduced-motion: no-preference) {{
  .runner {{
    display:inline;
    offset-path:path('{" ".join(route)}');
    offset-rotate:auto;
    animation:travel {duration}ms linear infinite;
  }}
  #weeks rect {{
    transform-box:fill-box;
    transform-origin:center;
    animation:eat {duration}ms linear var(--hit) infinite;
  }}
  #jaw {{animation:bite {STEP_MS}ms ease-in-out infinite}}
  @keyframes travel {{
    0%,99% {{opacity:1}}
    100% {{offset-distance:100%;opacity:0}}
  }}
  @keyframes eat {{
    0%,16%,100% {{transform:scale(1)}}
    .24%,14% {{transform:scale(0)}}
  }}
  @keyframes bite {{50% {{transform:translateY(-5px)}}}}
}}
</style>
<g class="runner">
  <g stroke="#080c12" stroke-width="1.5" stroke-linejoin="round">
    <path fill="#c8fa73" d="M-10 7V-8H-6V-11H7V-8H11V0H-3V7Z"/>
    <path fill="#080c12" d="M-5-7H8V-3H-5Z"/>
    <path stroke="#fff" stroke-width="3" d="M3-5H6"/>
    <path stroke="#c8fa73" d="M-7-8V-14H-3"/>
    <path fill="#ffc477" d="M-12-5H-16V2H-12Z"/>
    <path id="jaw" fill="#c8fa73" d="M-7 6H4V3H8V6H11V10H-7Z"/>
  </g>
</g>"""


def graph(days):
    colors = ["#192937", "#164440", "#197b70", "#32b89e", "#77f3ce"]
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
<rect width="100%" height="100%" rx="12" fill="#081422"/>
<g font-family="Arial,sans-serif" font-size="16">
<text x="24" y="35" fill="#77f3ce" font-weight="600">{total:,} contributions · @{USER}</text>
<text x="{width-24}" y="35" text-anchor="end" fill="#c6d6e5">{days[0][0]} – {days[-1][0]}</text>
</g>
<g id="weeks">{chr(10).join(cells)}</g>
{arcade(columns)}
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
