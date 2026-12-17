"""Generate the five files for assets/stats. No repository names or private data."""

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

USER = "saislamb97"
TODAY = datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).date()
STYLE = """
  <style>
    text { fill: #202936; font: 15px Arial, sans-serif }
    .panel { fill: #f4f7fb }
    .separator { stroke: #d6dfe8 }
    .accent { color: #2261c9; fill: #326cde }
    .past { fill: #769bed }
    .label { fill: #4d5c70; font-size: 14px }
    .number { font-weight: 600; font-size: 31px; letter-spacing: -.6px }
    .heading { font-weight: 600; font-size: 17px }
    @media (prefers-color-scheme: dark) {
      text { fill: #edf4ff }
      .panel { fill: #151d29 }
      .separator { stroke: #354353 }
      .accent { color: #88baff; fill: #88baff }
      .past { fill: #537dd9 }
      .label { fill: #b7c7db }
    }
  </style>"""
ICONS = (
    'M2 12h5m10 0h5M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0Z',
    'M5 5h14q2 0 2 2v13q0 2-2 2H5q-2 0-2-2V7q0-2 2-2Zm2-3v6m10-6v6M3 10h18M8 16l3 3 5-6',
    'M5 20V5a3 3 0 0 1 3-3h11v16H8a2 2 0 0 0 0 4h11M9 2v16',
    'M6 3v12m3 3c6 0 9-4 9-9m-9 9a3 3 0 1 0-6 0 3 3 0 0 0 6 0ZM21 6a3 3 0 1 0-6 0 3 3 0 0 0 6 0Z',
)
COLORS = ("#dfb626", "#3776ab", "#285bc7", "#c2652a", "#8956b7", "#8593a2")


def public(url):
    return subprocess.check_output(
        ["curl", "-fsSL", "--proto", "=https", "--retry", "2", "--max-time", "25", url],
        text=True,
    )


class Calendar(HTMLParser):
    """Parse the same anonymous contribution calendar visitors see on GitHub."""

    def __init__(self):
        super().__init__()
        self.days = {}
        self.header = ""
        self.heading = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id") == "js-contribution-activity-description":
            self.heading = tag
        if "data-date" in attrs and "data-level" in attrs:
            day = date.fromisoformat(attrs["data-date"])
            if day in self.days or attrs["data-level"] not in {"0", "1", "2", "3", "4"}:
                raise ValueError("Invalid contribution day")
            self.days[day] = attrs["data-level"] != "0"

    def handle_endtag(self, tag):
        if tag == self.heading:
            self.heading = None

    def handle_data(self, data):
        if self.heading:
            self.header += data

    def read(self, year):
        count = re.match(r"\s*([\d,]+)\s+contributions?\b", self.header)
        start = date(year, 1, 1)
        end = min(TODAY, date(year, 12, 31))
        expected = {start + timedelta(days=i) for i in range((end - start).days + 1)}
        if not count or not expected.issubset(self.days):
            raise ValueError(f"Incomplete public contribution calendar for {year}")
        total = int(count[1].replace(",", ""))
        active = sum(self.days[day] for day in expected)
        if total < active or bool(total) != bool(active):
            raise ValueError(f"Inconsistent public contribution calendar for {year}")
        return total, active


def calendar(year):
    url = f"https://github.com/users/{USER}/contributions?from={year}-01-01&to={year}-12-31"
    calendar = Calendar()
    calendar.feed(public(url))
    calendar.close()
    return calendar.read(year)


def repositories():
    # Use the public user endpoint, never the authenticated user's /user/repos.
    repos = {}
    page = 1
    while True:
        path = f"users/{USER}/repos?per_page=100&type=owner&sort=full_name&page={page}"
        if os.getenv("GH_TOKEN"):
            raw = subprocess.check_output(["gh", "api", path], text=True)
        else:
            raw = public("https://api.github.com/" + path)
        records = json.loads(raw)
        for repo in records:
            if repo["private"] or repo["owner"]["login"] != USER or repo["id"] in repos:
                raise ValueError("Unexpected repository in GitHub results")
            repos[repo["id"]] = repo
        if len(records) < 100:
            break
        page += 1
    languages = Counter(r["language"] for r in repos.values() if not r["fork"])
    if not languages:
        raise ValueError("Missing repository data")
    named = sorted((k for k in languages if k), key=lambda k: (-languages[k], k))[:5]
    shown = {key: languages[key] for key in named}
    remainder = sum(languages.values()) - sum(shown.values())
    if remainder:
        shown["Other or unclassified"] = remainder
    return len(repos), shown


def svg(width, height, title, parts):
    content = "\n  ".join(parts)
    result = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="title">
  <title id="title">{escape(title)}</title>{STYLE}
  {content}
</svg>
'''
    ElementTree.fromstring(result)
    return result


def overview(metrics, label, mobile):
    cols, width = (2, 400) if mobile else (4, 840)
    height = 172 if mobile else 90
    parts = [f'<rect width="{width}" height="{height}" rx="9" class="panel"/>']
    for i, ((metric, description), icon) in enumerate(zip(metrics, ICONS)):
        x, y = i % cols * (width // cols), (i // cols) * 84
        parts.append(f'<g transform="translate({x} {y})">')
        if i % cols:
            parts.append('<path d="M0 16V72" class="separator"/>')
        parts.extend([
            f'<g class="accent"><path d="{icon}" transform="translate(18 23) scale(.9)" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></g>',
            f'<text x="49" y="45" class="number">{metric:,}</text>',
            f'<text x="18" y="68" class="label">{description}</text>',
            '</g>',
        ])
    return svg(width, height, label, parts)


def activity(years, languages, label, mobile):
    width, height = (400, 388) if mobile else (840, 210)
    parts = ['<text class="heading" x="4" y="25">Contributions by year</text>']
    for i, (year, value) in enumerate(years.items()):
        y = 59 + i * 34
        bar = 242 * value / max(1, max(years.values()))
        year_label = f"{year} YTD" if year == TODAY.year else str(year)
        shade = "accent" if year == TODAY.year else "past"
        parts.extend([
            f'<text x="4" y="{y}">{year_label}</text>',
            f'<rect x="88" y="{y-12}" width="{bar:.1f}" height="13" rx="3" class="{shade}"/>',
            f'<text x="392" y="{y}" text-anchor="end">{value:,}</text>',
        ])
    x, y = (0, 182) if mobile else (443, 0)
    parts.append(f'<g transform="translate({x} {y})">')
    parts.append('<text class="heading" x="4" y="25">Public repositories by primary language</text>')
    start = 4
    for i, ((key, count), color) in enumerate(zip(languages.items(), COLORS)):
        size = (388 - 2 * (len(languages) - 1)) * count / sum(languages.values())
        x, y = 9 + (i % 2) * 204, 91 + i // 2 * 33
        parts.extend([
            f'<rect x="{start:.1f}" y="45" width="{size:.1f}" height="14" fill="{color}"/>',
            f'<circle cx="{x}" cy="{y-5}" r="5" fill="{color}"/>',
            f'<text x="{x+13}" y="{y}">{escape(key)}</text>',
            f'<text x="{x+178}" y="{y}" text-anchor="end">{count}</text>',
        ])
        start += size + 2
    parts.append("</g>")
    stamp = TODAY.strftime("%d %b %Y")
    parts.append(f'<path d="M4 {height-35}H{width-4}" class="separator"/>')
    parts.append(f'<text x="4" y="{height-11}" class="label">Updated {stamp} · Language counts exclude forks</text>')
    return svg(width, height, label, parts)


def render():
    years = {}
    for year in range(TODAY.year - 3, TODAY.year + 1):
        years[year], active = calendar(year)
    total, languages = repositories()
    metrics = [
        (years[TODAY.year], f"Contributions in {TODAY.year}"),
        (active, f"Active days in {TODAY.year}"),
        (total, "Public repositories"),
        (sum(languages.values()), "Repos excluding forks"),
    ]
    stamp = TODAY.strftime("%d %b %Y")
    top = (f"GitHub activity as of {stamp}. {years[TODAY.year]:,} contributions on "
           f"{active} days this year. {total} public repositories, {sum(languages.values())} excluding forks.")
    chart = "Contributions by year. " + ", ".join(f"{y} ({n:,})" for y, n in years.items())
    chart += ". Public repositories by primary language, excluding forks. " + ", ".join(f"{k} ({n})" for k, n in languages.items())
    files = {}
    for mobile, suffix in [(False, ""), (True, "-small")]:
        files[f"overview{suffix}.svg"] = overview(metrics, top, mobile)
        files[f"activity{suffix}.svg"] = activity(years, languages, chart, mobile)

    lines = [
        "# Saiful Islam · GitHub activity", "", f"Updated {stamp} (Malaysia time).", "",
        "| Metric | Count |", "| --- | ---: |",
        *(f"| {k} | {v:,} |" for v, k in metrics[:-1]),
        f"| Public repositories excluding forks | {sum(languages.values()):,} |", "",
        "| Year | Contributions |", "| --- | ---: |",
        *(f"| {year} | {count:,} |" for year, count in years.items()), "",
        "| Primary language | Public repositories excluding forks |", "| --- | ---: |",
        *(f"| {escape(k)} | {v} |" for k, v in languages.items()), "",
        "## How to read these numbers", "",
        "- **Contributions** come from my [public GitHub calendar](https://github.com/saislamb97?tab=overview). "
        "The current year covers January 1 through the date above. GitHub may include anonymized private contributions.",
        "- **Active days** are days with at least one contribution.",
        "- **Languages** are counted once per public repository using GitHub’s primary language classification. "
        "The breakdown excludes forks. “Other or unclassified” groups less common languages and repositories "
        "with no assigned language.", "",
        "[Profile](https://github.com/saislamb97) · "
        "[Refresh history](https://github.com/saislamb97/saislamb97/actions/workflows/stats.yml)", "",
    ]
    files["README.md"] = "\n".join(lines)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Empty directory for generated files")
    dest = parser.parse_args().output
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        parser.error("Choose an empty output directory")
    for name, data in render().items():
        (dest / name).write_text(data, encoding="utf-8")
    print("Generated a complete snapshot for", TODAY)


if __name__ == "__main__":
    main()
