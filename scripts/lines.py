"""Count code on public default branches. Never execute or unpack repository paths."""
from collections import Counter
from html import escape
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import urlopen

# Keep the portfolio focused on source code, not build scripts or markup.
EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs",
              ".dart", ".kt", ".kts", ".java", ".cs", ".swift", ".cpp", ".cc",
              ".c", ".h", ".hpp", ".vue", ".svelte", ".rb", ".php", ".m", ".mm"}
IGNORE = {"node_modules", "vendor", "dist", "target", "build", "generated", "obj",
          "bin", "pods", "venv", "site-packages", "third_party", "coverage", "packages-cache"}
CACHE = Path(".counts")


def count_branch(item):
    repo, sha = item
    cache = CACHE / sha
    if cache.exists():
        return json.loads(cache.read_text())
    with TemporaryDirectory() as directory:
        url = f"https://codeload.github.com/{repo}/tar.gz/{sha}"
        with urlopen(url, timeout=120) as response, tarfile.open(fileobj=response, mode="r|gz") as archive:
            for index, entry in enumerate(archive):
                path = Path(entry.name.lower())
                if (not entry.isfile() or path.suffix not in EXTENSIONS or
                    any(part in IGNORE or part.startswith(".") for part in path.parts[1:-1]) or
                    path.name.endswith((".min.js", ".d.ts", ".g.dart", ".freezed.dart", ".pb.go", ".designer.cs"))):
                    continue
                with (Path(directory) / f"{index}{path.suffix}").open("wb") as dest:
                    shutil.copyfileobj(archive.extractfile(entry), dest)
        output = subprocess.check_output(["cloc", "--json", "--quiet", "--skip-uniqueness",
                                          "--timeout=60", directory], text=True)
        report = json.loads(output) if output.strip() else {}
        counts = {lang: data["code"] for lang, data in report.items()
                  if lang not in {"header", "SUM"} and data["code"]}
    cache.write_text(json.dumps(counts))
    return counts


def languages(user):
    query = """query($login: String!, $endCursor: String) {
      user(login: $login) {
        repositories(first: 100, after: $endCursor, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
          pageInfo { hasNextPage endCursor }
          nodes { nameWithOwner defaultBranchRef { target { oid } } languages(first: 50) { nodes { name color } } }
        }
      }
    }"""
    raw = subprocess.check_output(["gh", "api", "graphql", "--paginate", "--slurp",
                                   "-f", "query=" + query, "-f", "login=" + user])
    branches, colors = [], {}
    for page in json.loads(raw):
        for repo in page["data"]["user"]["repositories"]["nodes"]:
            if repo["nameWithOwner"] == f"{user}/nexode-desktop":  # Retired Orbit prototype
                continue
            if repo["defaultBranchRef"]:
                branches.append((repo["nameWithOwner"], repo["defaultBranchRef"]["target"]["oid"]))
            for lang in repo["languages"]["nodes"]:
                colors[lang["name"]] = lang["color"] or "#8b949e"
    CACHE.mkdir(exist_ok=True)
    counts = Counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(count_branch, branches):
            counts.update(result)
    if not counts:
        raise ValueError("No code counted")
    return [dict(name=name, lines=lines, color=colors.get(name, "#8b949e"))
            for name, lines in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]


def card(langs):
    total = sum(lang["lines"] for lang in langs)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 165" width="400" height="165" font-family="system-ui,sans-serif">',
             '<rect x=".5" y=".5" width="399" height="164" rx="12" fill="#11161e" stroke="#293342"/>',
             '<text x="24" y="33" font-size="18" font-weight="600" fill="#c8fa73">Top languages · lines of code</text>']
    for i, lang in enumerate(langs[:6]):
        x, y = 24 + 181 * (i % 2), 60 + 37 * (i // 2)
        width = 161 * lang["lines"] / total
        parts.append(f"""<g fill="#e2e8f0" font-size="12"><text x="{x}" y="{y}">{escape(lang['name'])}</text>
<text x="{x+161}" y="{y}" text-anchor="end">{lang['lines']/total:.1%}</text>
<rect x="{x}" y="{y+7}" width="161" height="5" rx="2" fill="#293342"/>
<rect x="{x}" y="{y+7}" width="{width:.2f}" height="5" rx="2" fill="{lang['color']}"/></g>""")
    return "\n".join(parts + ["</svg>\n"])
