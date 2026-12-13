"""Fill the "Recently pushed" block and refresh GitHub streak SVGs from real GitHub data.

Runs in GitHub Actions (see .github/workflows/update-readme.yml). Standard library only.
"""

import json
import os
import re
import textwrap
import urllib.request
from datetime import date
from pathlib import Path

USER = os.environ.get("GH_USER", "yaassshhhhh")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
START, END = "<!-- recent_pushes starts -->", "<!-- recent_pushes ends -->"
MIN_DESC = 20


def fetch_json(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "ignore")


def build_lines(repos):
    lines = []
    for repo in repos:
        if repo.get("fork") or repo.get("private") or repo.get("archived") or repo["name"].lower() == USER.lower():
            continue
        desc = " ".join((repo.get("description") or "").split())
        if len(desc) < MIN_DESC:
            continue
        desc = textwrap.shorten(desc, 80, placeholder="…")
        pushed = repo["pushed_at"][:10]
        lines.append(f"- [{repo['name']}]({repo['html_url']}) — {desc} · {pushed}")
        if len(lines) == 5:
            break
    return lines or ["_Updates automatically every day from my public repos._"]


def compute_streak_stats():
    today = date.today()
    total = 0
    year_cnt = 0
    days = {}
    for yr in range(2023, today.year + 1):
        html = fetch_text(f"https://github.com/users/{USER}/contributions?from={yr}-01-01&to={yr}-12-31")
        m = re.search(r"([\d,]+)\s+contributions?\s+in\s+\d{4}", html)
        cnt = int(m.group(1).replace(",", "")) if m else 0
        total += cnt
        if yr == today.year:
            year_cnt = cnt
        for dt, lvl in re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d+)"', html):
            days[dt] = int(lvl) > 0

    longest, cur, l_start, l_end, c_start = 0, 0, None, None, None
    for dt in sorted(days):
        if days[dt]:
            if cur == 0:
                c_start = dt
            cur += 1
            if cur >= longest:
                longest, l_start, l_end = cur, c_start, dt
        else:
            cur = 0

    # Current streak ending today or yesterday
    cur_streak = 0
    cur_start = today.isoformat()
    d = today
    while days.get(d.isoformat(), False):
        cur_streak += 1
        cur_start = d.isoformat()
        d = date.fromordinal(d.toordinal() - 1)
    cur_end = today.isoformat()

    s_dt = date.fromisoformat(cur_start)
    e_dt = date.fromisoformat(cur_end)
    cur_range = (
        f"{s_dt:%b %-d, %Y} – {e_dt:%b %-d, %Y}"
        if s_dt.year != e_dt.year
        else f"{s_dt:%b %-d} – {e_dt:%b %-d, %Y}"
    )

    return {
        "total": f"{total:,}",
        "year": str(today.year),
        "year_cnt": f"{year_cnt:,}",
        "cur_streak": str(cur_streak),
        "longest": str(longest),
        "cur_range": cur_range,
        "long_range": f"{date.fromisoformat(l_start):%b %-d, %Y} – {date.fromisoformat(l_end):%b %-d, %Y}" if l_start else "",
        "active_days": f"{cur_streak} days unbroken",
    }


def update_streak_svgs(stats):
    for name in ("streak-dark.svg", "streak-light.svg"):
        path = ROOT / "assets" / name
        if not path.exists():
            continue
        svg = path.read_text(encoding="utf-8")
        svg = re.sub(r'(<text x="140" y="76"[^>]*>)[^<]+(</text>)', rf'\g<1>{stats["total"]}\2', svg)
        svg = re.sub(r'(<text x="146" y="158"[^>]*>)[^<]+(</text>)', rf'\g<1>{stats["year"]}: {stats["year_cnt"]} commits\2', svg)
        svg = re.sub(r'(<text x="420" y="86"[^>]*>)[^<]+(</text>)', rf'\g<1>{stats["cur_streak"]}\2', svg)
        svg = re.sub(r'(<text x="420" y="168"[^>]*>)[^<]+(</text>)', rf'\g<1>{stats["cur_range"]}\2', svg)
        svg = re.sub(r'(<text x="700" y="76"[^>]*>)[^<]+(</text>)', rf'\g<1>{stats["longest"]}\2', svg)
        svg = re.sub(r'(<text x="700" y="134"[^>]*>)[^<]+(</text>)', rf'\g<1>{stats["long_range"]}\2', svg)
        svg = re.sub(r'(<text x="700" y="158"[^>]*>)[^<]+(</text>)', rf'\g<1>{stats["active_days"]}\2', svg)
        path.write_text(svg, encoding="utf-8")


def main():
    repos = fetch_json(f"https://api.github.com/users/{USER}/repos?sort=pushed&per_page=30&type=owner")
    text = README.read_text(encoding="utf-8")
    block = "\n".join(build_lines(repos))
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    new_text = pattern.sub(lambda _: f"{START}\n\n{block}\n\n{END}", text)
    if new_text != text:
        README.write_text(new_text, encoding="utf-8")
        print("README updated")

    stats = compute_streak_stats()
    update_streak_svgs(stats)
    print("Streak SVGs updated:", stats)


if __name__ == "__main__":
    main()
