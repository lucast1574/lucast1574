"""Render the two profile cards from public statistics."""
from html import escape


def card(title, body):
    content = "\n".join(body)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="416" height="236" viewBox="-8 -8 416 236" font-family="system-ui,sans-serif" fill="#f0f4fa">
<title>{title}</title>
<rect x=".5" y=".5" width="399" height="219" rx="16" fill="#0c1724" stroke="#213145"/>
<text x="22" y="34" font-size="18" font-weight="650">{title}</text>
{content}
</svg>
"""


def activity_card(stars, commits, prs, days):
    metrics = [
        (stars, "Stars", "#ffca66", "M0 -9 2.7 -3 9 -2 4.5 2.5 5.6 9 0 6 -5.6 9 -4.5 2.5 -9 -2 -2.7 -3Z"),
        (commits, "Commits · 1y", "#c8fa73", "M-10 0H-5M5 0H10M5 0a5 5 0 1 1-10 0a5 5 0 1 1 10 0"),
        (prs, "Pull requests", "#b9abff", "M-6 -4V4M6 4V-2Q6 -6 2 -6H0M3 -9L0 -6 3 -3M-4 -6a2 2 0 1 1-4 0a2 2 0 1 1 4 0M-4 6a2 2 0 1 1-4 0a2 2 0 1 1 4 0M8 6a2 2 0 1 1-4 0a2 2 0 1 1 4 0"),
    ]
    body = ["""<style>
@media (prefers-reduced-motion: no-preference) {
  .bar {transform-origin:0 200px;animation:rise 12s ease-in-out infinite both}
  @keyframes rise {0%,100% {transform:scaleY(.08)} 10%,95% {transform:scaleY(1)}}
}
</style>""", '<path d="M140 61v51M260 61v51" stroke="#213145"/>']
    for i, (value, label, color, icon) in enumerate(metrics):
        x = 80 + 120 * i
        body.append(f"""<g transform="translate({x} 78)" text-anchor="middle">
<path transform="translate(0 -24) scale(.8)" d="{icon}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
<text y="15" font-size="30" font-weight="700">{value:,}</text>
<text y="35" font-size="13" fill="#b4bfce">{label}</text></g>""")
    counts = [count for _, _, count in days[-364:]]
    weeks = [sum(counts[i:i+7]) for i in range(0, len(counts), 7)]
    peak = max(weeks) or 1
    body.append('<text x="22" y="146" font-size="12" fill="#b4bfce">Weekly contributions</text>')
    body.append(f'<text x="378" y="146" text-anchor="end" font-size="12" fill="#c8fa73">{sum(weeks):,} total</text>')
    for i, count in enumerate(weeks):
        height = max(2, round(42 * count / peak))
        color = "#c8fa73" if count else "#213145"
        body.append(f'<rect class="bar" style="animation-delay:{i*24}ms" x="{22+i*6.9:.1f}" y="{200-height}" width="5" height="{height}" rx="2" fill="{color}"/>')
    return card("GitHub activity", body)


def language_card(langs):
    total = sum(lang["lines"] for lang in langs)
    body = ["""<style>
@media (prefers-reduced-motion: no-preference) {
  .slice {animation:draw 12s ease-in-out infinite both}
  @keyframes draw {0%,100% {stroke-dasharray:0 100} 12%,95% {stroke-dasharray:var(--arc) 100}}
}
</style>""", f"""<g text-anchor="middle">
<text x="100" y="126" font-size="22" font-weight="700">{total:,}</text>
<text x="100" y="146" font-size="12" fill="#b4bfce">lines of code</text></g>
<circle cx="100" cy="126" r="66" fill="none" stroke="#303b4b" stroke-width="15"/>"""]
    visible = langs[:6]
    if len(langs) > 6:
        remaining = sum(lang["lines"] for lang in langs[6:])
        visible.append(dict(name="Other", lines=remaining, color="#78869a"))
    offset = 0
    for i, lang in enumerate(visible):
        color = lang["color"]
        share = 100 * lang["lines"] / total
        y = 62 + 23 * i
        body.append(f"""<circle class="slice" style="--arc:{share:.4f};animation-delay:{i*160}ms" cx="100" cy="126" r="66" fill="none" stroke="{color}" stroke-width="15" pathLength="100" stroke-dasharray="{share:.4f} 100" stroke-dashoffset="{-offset:.4f}" transform="rotate(-90 100 126)"/>
<circle cx="203" cy="{y-5}" r="4.5" fill="{color}"/>
<text x="216" y="{y}" font-size="14">{escape(lang['name'])}</text>
<text x="378" y="{y}" font-size="14" text-anchor="end" fill="#c6cfdb">{share:.1f}%</text>""")
        offset += share
    return card("Top languages", body)
