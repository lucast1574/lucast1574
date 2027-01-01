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


def arcade(width):
    """Run a Santillan owl across the calendar, returning along the middle row."""
    left, right = 30, width - 33
    route = [f"M{left} 64"]
    for index, row in enumerate([0, 1, 2, 3, 4, 5, 6, 3]):
        route.append(f"V{64 + row * 16} H{right if index % 2 == 0 else left}")
    return f"""
<style>
.runner {{display:none}}
@media (prefers-reduced-motion: no-preference) {{
  .runner {{
    display:inline;
    offset-path:path('{" ".join(route)} Z');
    offset-rotate:0deg;
    animation:travel 40s linear infinite;
  }}
  #star {{animation-delay:-.24s}}
  #wings {{animation:flap .32s ease-in-out infinite alternate}}
  @keyframes travel {{to {{offset-distance:100%}}}}
  @keyframes flap {{to {{transform:scaleY(-.75)}}}}
}}
</style>
<g class="runner" id="star">
  <path fill="#ffd66b" stroke="#101820" stroke-width="2"
    d="M0 -10L3 -3L10 0L3 3L0 10L-3 3L-10 0L-3 -3Z"/>
  <path fill="#fffbd2" d="M0 -4L2 0L0 4L-2 0Z"/>
</g>
<g class="runner">
  <path id="wings" d="M-8 4Q-18 5-21-9Q-10-8-8-3M8 4Q18 5 21-9Q10-8 8-3" fill="#77f3ce" stroke="#081422"/>
  <g transform="translate(-14 -14) scale(.28)" fill="#77f3ce">
  <path d="M4 10 30 20Q50 13 70 20L96 10 90 40Q98 78 50 96 2 78 10 40Z"/>
  <path fill="#080f18" d="M50 41C23 16 1 55 26 68Q42 75 50 57 58 75 74 68C99 55 77 16 50 41ZM43 72 50 68 57 72 50 81Z"/>
  <circle cx="33" cy="51" r="9"/><circle cx="67" cy="51" r="9"/>
  </g>
</g>"""


def graph(days):
    colors = ["#192937", "#164440", "#197b70", "#32b89e", "#77f3ce"]
    cells = []
    offset = (date.fromisoformat(days[0][0]).weekday() + 1) % 7
    for i, (day, level, count) in enumerate(days, offset):
        col, row = divmod(i, 7)
        x, y = 24 + 16 * col, 58 + 16 * row
        cells.append(f'<rect x="{x}" y="{y}" width="13" height="13" rx="3" fill="{colors[level]}"><title>{day} · {count}</title></rect>')
    width = 48 + ((offset + len(days) + 6) // 7) * 16
    total = sum(day[2] for day in days)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 194" role="img">
<title>{USER} · {total:,} contributions · {days[0][0]} – {days[-1][0]}</title>
<rect width="100%" height="100%" rx="12" fill="#081422"/>
<g font-family="Arial,sans-serif" font-size="16">
<text x="24" y="35" fill="#77f3ce" font-weight="600">{total:,} contributions · @{USER}</text>
<text x="{width-24}" y="35" text-anchor="end" fill="#c6d6e5">{days[0][0]} – {days[-1][0]}</text>
</g>
<g id="weeks">{chr(10).join(cells)}</g>
{arcade(width)}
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
