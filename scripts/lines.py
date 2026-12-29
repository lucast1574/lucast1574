"""Count code on public default branches. Never execute or unpack repository paths."""
from collections import Counter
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


def public_stats(user):
    query = """query($login: String!, $prs: String!, $endCursor: String) {
      search(query: $prs, type: ISSUE, first: 1) { issueCount }
      user(login: $login) {
        contributionsCollection { totalCommitContributions }
        repositories(first: 100, after: $endCursor, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
          pageInfo { hasNextPage endCursor }
          nodes { stargazerCount nameWithOwner defaultBranchRef { target { oid } } languages(first: 50) { nodes { name color } } }
        }
      }
    }"""
    raw = subprocess.check_output(["gh", "api", "graphql", "--paginate", "--slurp",
                                   "-f", "query=" + query, "-f", "login=" + user, "-f", "prs=is:pr is:public author:" + user])
    pages = json.loads(raw)
    stars = 0
    branches, colors = [], {}
    for page in pages:
        for repo in page["data"]["user"]["repositories"]["nodes"]:
            stars += repo["stargazerCount"]
            if repo["nameWithOwner"] == f"{user}/nexode-desktop":  # Retired Orbit prototype
                continue
            if repo["defaultBranchRef"]:
                branches.append((repo["nameWithOwner"], repo["defaultBranchRef"]["target"]["oid"]))
            for lang in repo["languages"]["nodes"]:
                colors[lang["name"]] = lang["color"] or "#8b949e"
    data = pages[0]["data"]
    commits = data["user"]["contributionsCollection"]["totalCommitContributions"]
    return stars, commits, data["search"]["issueCount"], languages(branches, colors)


def languages(branches, colors):
    CACHE.mkdir(exist_ok=True)
    counts = Counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(count_branch, branches):
            counts.update(result)
    if not counts:
        raise ValueError("No code counted")
    return [dict(name=name, lines=lines, color=colors.get(name, "#8b949e"))
            for name, lines in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
