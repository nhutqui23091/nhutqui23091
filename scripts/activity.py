"""Draw the activity chart on the profile, in a light and a dark version.

Usage: python scripts/activity.py <github-login> <output-folder>
Needs GITHUB_TOKEN. Uses only the Python standard library.
"""

import base64
import json
import os
import sys
import urllib.request
from pathlib import Path

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER) { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount } }
      }
    }
  }
}
"""
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
THEMES = {
    "light": {"bg": "#ECEDF0", "ink": "#0F1216", "sub": "#3E4651", "bar": "#9AA2AD"},
    "dark": {"bg": "#161B22", "ink": "#F3F5F7", "sub": "#B3BCC8", "bar": "#5C6674"},
}
ACCENT = "#E5243B"


def fetch(login):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise SystemExit(f"GitHub API error: {result['errors']}")
    user = result["data"]["user"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = [
        [day["contributionCount"] for day in week["contributionDays"]]
        for week in calendar["weeks"]
    ]
    return calendar["totalContributions"], user["repositories"]["totalCount"], weeks


def longest_streak(weeks):
    best = run = 0
    for count in (count for week in weeks for count in week):
        run = run + 1 if count else 0
        best = max(best, run)
    return best


def font_face(name, file):
    data = base64.b64encode((FONTS / file).read_bytes()).decode()
    return f"@font-face{{font-family:{name};src:url(data:font/woff2;base64,{data})}}"


def draw(total, repos, weeks, theme):
    colors = THEMES[theme]
    sums = [sum(week) for week in weeks]
    peak = max(sums) or 1
    left, right, base, tallest, slant = 48, 1152, 372, 190, 0.325
    step = (right - left - tallest * slant) / len(sums)
    bars = []
    for index, value in enumerate(sums):
        # A square root keeps quiet weeks visible next to very busy ones.
        height = max(4, tallest * (value / peak) ** 0.5)
        x, shift = left + index * step, height * slant
        fill = ACCENT if value == peak else colors["bar"]
        bars.append(
            f'<path style="animation-delay:{index * 0.015:.2f}s" fill="{fill}" '
            f'd="M{x:.1f} {base}l{shift:.1f} {-height:.1f}h{step * 0.68:.1f}'
            f'l{-shift:.1f} {height:.1f}z"/>'
        )
    streak = longest_streak(weeks)
    facts = [
        (48, f"{total:,}", "contributions this past year"),
        (580, f"{streak}", "day best streak" if streak == 1 else "days, best streak"),
        (910, f"{repos}", "public repos"),
    ]
    text = "".join(
        f'<text class="d" x="{x - 3}" y="98" font-size="68" fill="{colors["ink"]}">{number}</text>'
        f'<text class="x" x="{x}" y="138" font-size="30" fill="{colors["sub"]}">{label}</text>'
        for x, number, label in facts
    )
    label = ". ".join(f"{number} {name}" for _, number, name in facts)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 420" role="img" '
        f'aria-label="{label}."><style>'
        + font_face("D", "archivo-display.woff2")
        + font_face("X", "archivo-text.woff2")
        + ".d{font-family:D,Arial Black,sans-serif;letter-spacing:-.02em}"
        ".x{font-family:X,Arial,sans-serif}"
        f"path{{transform-origin:0 {base}px;animation:grow .8s cubic-bezier(.16,1,.3,1) both}}"
        "@keyframes grow{from{transform:scaleY(0)}}"
        "@media(prefers-reduced-motion:reduce){path{animation:none}}</style>"
        f'<rect width="1200" height="420" rx="16" fill="{colors["bg"]}"/>'
        f'{text}{"".join(bars)}</svg>'
    )


def main():
    login, folder = sys.argv[1], Path(sys.argv[2])
    total, repos, weeks = fetch(login)
    folder.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        svg = draw(total, repos, weeks, theme)
        (folder / f"activity-{theme}.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
