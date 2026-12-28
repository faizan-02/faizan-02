"""Draws the stats cards for the profile README. Runs weekly in GitHub Actions, using only the standard library."""
import json
import os
import urllib.request
from html import escape
from pathlib import Path

USER = "faizan-02"
EXTRA_REPOS = ["TheHydraBytes/two-dots-one-person", "TheHydraBytes/missing-minutes"]
# Mostly code written by other people, so it would skew the languages.
SKIP_LANGUAGES_FROM = {"faizan-02/AI-Voice-Chat-Agent", "faizan-02/facial-recognition-2"}
# Notebook files are mostly saved output, not code.
SKIP_LANGUAGES = {"Jupyter Notebook"}
# GitHub's own blue for Python is hard to tell apart from TypeScript's.
COLORS = {"Python": "#2bb3a3"}
OUT = Path("assets")

QUERY = """
query($user: String!) {
  user(login: $user) {
    createdAt
    contributionsCollection {
      totalCommitContributions
      contributionCalendar { totalContributions }
    }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      nodes { ...repo }
    }
  }
  %s
}
fragment repo on Repository {
  nameWithOwner
  isPrivate
  languages(first: 20, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
}
"""


def fetch():
    extra = "\n  ".join(
        'r%d: repository(owner: "%s", name: "%s") { ...repo }' % (i, *name.split("/"))
        for i, name in enumerate(EXTRA_REPOS)
    )
    body = json.dumps({"query": QUERY % extra, "variables": {"user": USER}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": USER},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        answer = json.load(response)
    if not answer.get("data") or not answer["data"].get("user"):
        raise SystemExit("GitHub did not return the stats: %s" % answer.get("errors"))
    return answer["data"]


def summarise(data):
    user = data["user"]
    repos = user["repositories"]["nodes"] + [data.get("r%d" % i) for i in range(len(EXTRA_REPOS))]
    repos = [r for r in repos if r and not r["isPrivate"]]
    sizes = {}
    for repo in repos:
        if repo["nameWithOwner"] in SKIP_LANGUAGES_FROM:
            continue
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name not in SKIP_LANGUAGES:
                size, color = sizes.get(name, (0, COLORS.get(name) or edge["node"]["color"] or "#8b949e"))
                sizes[name] = (size + edge["size"], color)
    total = sum(size for size, _ in sizes.values()) or 1
    top = sorted(((n, s / total, c) for n, (s, c) in sizes.items()), key=lambda x: -x[1])[:6]
    contributions = user["contributionsCollection"]
    stats = [
        (contributions["contributionCalendar"]["totalContributions"], "contributions", "in the last year"),
        (contributions["totalCommitContributions"], "public commits", "in the last year"),
        (len(repos), "public repositories", ""),
        (user["createdAt"][:4], "joined GitHub", ""),
    ]
    return stats, top


THEMES = {
    "dark": {"bg": "#161b22", "line": "#30363d", "text": "#f0f6fc", "soft": "#9198a1", "track": "#30363d"},
    "light": {"bg": "#ffffff", "line": "#d1d9e0", "text": "#1f2328", "soft": "#59636e", "track": "#e6eaef"},
}


def card(theme, title, body):
    t = THEMES[theme]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="440" height="210" viewBox="0 0 440 210" role="img" aria-label="%s">'
        "<style>text{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif}</style>"
        '<rect x=".5" y=".5" width="439" height="209" rx="12" fill="%s" stroke="%s"/>'
        '<text x="24" y="37" font-size="16" font-weight="600" fill="%s">%s</text>%s</svg>\n'
    ) % (escape(title), t["bg"], t["line"], t["text"], escape(title), body)


def activity(theme, stats):
    t = THEMES[theme]
    parts = []
    for i, (value, label, note) in enumerate(stats):
        x, y = 24 + (i % 2) * 206, 86 + (i // 2) * 74
        parts.append(
            '<text x="%d" y="%d" font-size="30" font-weight="700" fill="%s">%s</text>'
            '<text x="%d" y="%d" font-size="13" fill="%s">%s</text>'
            % (x, y, t["text"], value, x, y + 21, t["soft"], escape((label + " " + note).strip()))
        )
    return card(theme, "Activity", "".join(parts))


def languages(theme, top):
    t = THEMES[theme]
    parts = ['<clipPath id="c"><rect x="24" y="60" width="392" height="12" rx="6"/></clipPath>',
             '<g clip-path="url(#c)"><rect x="24" y="60" width="392" height="12" fill="%s"/>' % t["track"]]
    x = 24.0
    for _, share, color in top:
        width = 392 * share
        parts.append('<rect x="%.2f" y="60" width="%.2f" height="12" fill="%s"/>' % (x, width, color))
        x += width
    parts.append("</g>")
    for i, (name, share, color) in enumerate(top):
        cx, cy = 24 + (i % 2) * 206, 108 + (i // 2) * 32
        parts.append(
            '<circle cx="%d" cy="%d" r="6" fill="%s"/><text x="%d" y="%d" font-size="14" fill="%s">%s</text>'
            '<text x="%d" y="%d" font-size="14" fill="%s" text-anchor="end">%s</text>'
            % (cx + 6, cy - 5, color, cx + 20, cy, t["text"], escape(name), cx + 184, cy, t["soft"],
               "%.1f%%" % (share * 100) if share >= 0.001 else "under 0.1%")
        )
    return card(theme, "Languages in my public code", "".join(parts))


if __name__ == "__main__":
    stats, top = summarise(fetch())
    OUT.mkdir(exist_ok=True)
    for theme in THEMES:
        (OUT / ("activity-%s.svg" % theme)).write_text(activity(theme, stats), encoding="utf-8")
        (OUT / ("languages-%s.svg" % theme)).write_text(languages(theme, top), encoding="utf-8")
    print(stats, top)
