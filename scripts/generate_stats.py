"""Draw the live cards from the GitHub GraphQL API.

Standard library only: this runs nightly in CI and nothing here can break when a
dependency ships a new major.

    python scripts/generate_stats.py               # needs GITHUB_TOKEN, GH_LOGIN
    python scripts/generate_stats.py --year 2026   # that year's days, as JSON
    python scripts/generate_stats.py --check       # self-check, no network
"""
import json
import os
import subprocess
import sys
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from svgkit import CARD_W, COL2, GAP, MOTION, OUT, PAD, ROOT, THEMES, card, escape, number, write

API = "https://api.github.com/graphql"
REFRESH = "stats: refresh"      # the subject the nightly job commits under
MATCH_GITHUB = True             # False leaves this repository's refresh commits out of every figure
TOP_LANGS = 5
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

REPOS = """
query($login:String!, $cursor:String) {
  user(login:$login) {
    createdAt
    repositories(first:100, after:$cursor, privacy:PUBLIC, ownerAffiliations:OWNER, isFork:false) {
      pageInfo { hasNextPage endCursor }
      nodes { languages(first:15, orderBy:{field:SIZE, direction:DESC}) { edges { size node { name } } } }
    }
  }
}
"""

DAYS = """
query($login:String!, $from:DateTime!, $to:DateTime!) {
  user(login:$login) {
    contributionsCollection(from:$from, to:$to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


# --------------------------------------------------------------------------
# fetching
# --------------------------------------------------------------------------

def post(query: str, token: str, **variables) -> dict:
    req = urllib.request.Request(
        API, data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-generator"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read())
    if "errors" in body:
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]["user"]


def fetch_repos(login: str, token: str) -> tuple[int, list[dict]]:
    nodes, cursor = [], None
    while True:
        user = post(REPOS, token, login=login, cursor=cursor)
        nodes += user["repositories"]["nodes"]
        page = user["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            return int(user["createdAt"][:4]), nodes
        cursor = page["endCursor"]


def fetch_days(login: str, token: str, first_year: int, today: date) -> dict[str, int]:
    """Every day since the account opened.

    The API answers for at most one year at a time. Reading only the last one
    would cap a streak at 365 days and leave it there.
    """
    days: dict[str, int] = {}
    for year in range(first_year, today.year + 1):
        end = min(date(year, 12, 31), today)
        user = post(DAYS, token, login=login, **{"from": f"{year}-01-01T00:00:00Z",
                                                 "to": f"{end}T23:59:59Z"})
        for week in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in week["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    return days


def refresh_commits() -> Counter:
    """This repository's own refresh commits, per day."""
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], check=True,
                                    capture_output=True, text=True, encoding="utf-8").stdout
    if git("rev-parse", "--is-shallow-repository").strip() == "true":
        raise SystemExit("shallow clone: check out with fetch-depth: 0")
    rows = (line.split("|", 1) for line in git("log", "--format=%as|%s").splitlines())
    return Counter(day for day, subject in rows if subject == REFRESH)


# --------------------------------------------------------------------------
# shaping
# --------------------------------------------------------------------------

def without(days: dict[str, int], own: Counter) -> dict[str, int]:
    """The same days, less this repository's refresh commits."""
    return {d: max(0, n - own[d]) for d, n in sorted(days.items())}


def streaks(days: dict[str, int]) -> dict:
    """Current and longest runs of active days.

    Today never breaks a run: it is not over yet.
    """
    run, longest = [], []
    last = max(days)
    for d in sorted(days):
        if days[d]:
            run.append(d)
            if len(run) > len(longest):
                longest = run[:]
        elif d != last:
            run = []
    span = lambda r: (len(r), r[0] if r else "", r[-1] if r else "")
    return {"current": span(run), "longest": span(longest)}


def languages(repos: list[dict]) -> list[tuple[str, float]]:
    size: Counter = Counter()
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            size[edge["node"]["name"]] += edge["size"]
    total = sum(size.values()) or 1
    return [(name, n / total) for name, n in size.most_common(TOP_LANGS)]


def best_week(days: dict[str, int]) -> tuple[int, str]:
    """The busiest Sunday-to-Saturday week, and the Sunday it started on."""
    weeks: Counter = Counter()
    for d, n in days.items():
        day = date.fromisoformat(d)
        weeks[str(day - timedelta((day.weekday() + 1) % 7))] += n
    sunday, n = max(weeks.items(), key=lambda kv: kv[1])
    return n, sunday


def nice(iso: str, this_year: int | None = None) -> str:
    """Jul 5, or Jul 5, 2025 when that is not the year being drawn."""
    if not iso:
        return ""
    text = f"{MONTHS[int(iso[5:7]) - 1]} {int(iso[8:])}"
    return text if this_year in (None, int(iso[:4])) else f"{text}, {iso[:4]}"


# --------------------------------------------------------------------------
# drawing
# --------------------------------------------------------------------------

def figure(x: float, value: int, label: str, note: str, delay: float) -> str:
    return (number(x, 70, 38, f"{value:,}", delay)
            + f'<text class="b" x="{x}" y="100" font-size="15">{escape(label)}</text>'
            + f'<text class="d" x="{x}" y="120" font-size="13">{escape(note)}</text>')


def draw_pair(theme: str, left: tuple, right: tuple) -> str:
    return card(theme, 152, figure(PAD, *left, 0) + figure(COL2, *right, .15),
                f"{left[0]:,} {left[1]}, {left[2]}. {right[0]:,} {right[1]}, {right[2]}.",
                MOTION, display=True)


def draw_month(theme: str, days: dict[str, int]) -> str:
    """Thirty days, one bar each, on a straight scale."""
    recent = sorted(days.items())[-30:]
    total, peak = sum(n for _, n in recent), max(n for _, n in recent) or 1
    best = max(recent, key=lambda kv: kv[1])
    inner = CARD_W - 2 * GAP - 2 * PAD
    step, base, room = inner / 30, 156, 88
    bars = []
    for i, (d, n) in enumerate(recent):
        h = max(2, n / peak * room)
        tone = "a" if d == best[0] else ("t" if n == 0 else "f")
        bars.append(f'<rect class="u {tone}" x="{PAD + i * step:.1f}" y="{base - h:.1f}" '
                    f'width="{step - 3:.1f}" height="{h:.1f}" rx="1.5" '
                    f'style="animation-delay:{i * .02:.2f}s"/>')
    body = (f'<text class="b" x="{PAD}" y="38" font-size="15">Last 30 days</text>'
            f'<text class="d e" x="{PAD + inner}" y="38" font-size="13">'
            f'{total:,} contributions</text>'
            + "".join(bars)
            + f'<text class="d" x="{PAD}" y="177" font-size="12">{nice(recent[0][0])}</text>'
            f'<text class="d e" x="{PAD + inner}" y="177" font-size="12">{nice(recent[-1][0])}</text>')
    return card(theme, 200, body,
                f"Last 30 days: {total:,} contributions, most on {nice(best[0])} with {best[1]:,}.",
                MOTION + f".f{{fill:{THEMES[theme]['dim']}}}")


def draw_langs(theme: str, langs: list[tuple[str, float]]) -> str:
    inner = CARD_W - 2 * GAP - 2 * PAD
    x0, room, peak = PAD + 96, inner - 96 - 46, langs[0][1]
    rows = [f'<text class="b" x="{PAD}" y="38" font-size="15">Languages</text>'
            f'<text class="d e" x="{PAD + inner}" y="38" font-size="13">in public repositories</text>']
    for i, (name, share) in enumerate(langs):
        y = 71 + i * 25
        rows.append(
            f'<text x="{PAD}" y="{y}" font-size="14">{escape(name)}</text>'
            f'<rect class="t" x="{x0}" y="{y - 8}" width="{room}" height="6" rx="3"/>'
            f'<rect class="w {"a" if i == 0 else "f"}" x="{x0}" y="{y - 8}" '
            f'width="{share / peak * room:.1f}" height="6" rx="3" style="animation-delay:{i * .06:.2f}s"/>'
            f'<text class="d e" x="{PAD + inner}" y="{y}" font-size="13">{share * 100:.0f}%</text>')
    return card(theme, 200, "".join(rows),
                "Languages in public repositories by size: "
                + ", ".join(f"{n} {s * 100:.0f} percent" for n, s in langs) + ".",
                MOTION + f".f{{fill:{THEMES[theme]['dim']}}}")


# --------------------------------------------------------------------------
# self-check
# --------------------------------------------------------------------------

def check() -> None:
    d = lambda n: str(date(2026, 1, 1) + timedelta(n))

    s = streaks({d(0): 3, d(1): 1, d(2): 0, d(3): 2, d(4): 5, d(5): 4})
    assert s["current"] == s["longest"] == (3, d(3), d(5)), s

    # A zero today does not end a run; a zero yesterday does.
    assert streaks({d(0): 2, d(1): 4, d(2): 0})["current"][0] == 2
    assert streaks({d(0): 2, d(1): 0, d(2): 4})["current"][0] == 1

    # A run longer than a year keeps counting.
    assert streaks({d(i): 1 for i in range(500)})["current"][0] == 500

    # A day holding nothing but this page's own commit is not an active day.
    real = without({d(0): 4, d(1): 1, d(2): 3}, Counter({d(0): 1, d(1): 1}))
    assert real == {d(0): 3, d(1): 0, d(2): 3}, real
    assert streaks(real)["longest"][0] == 1

    # Jan 1 2026 is a Thursday, so the 4th opens a new week.
    assert best_week({d(0): 5, d(2): 5, d(3): 7, d(9): 1}) == (10, "2025-12-28")

    assert nice("2026-07-05") == nice("2026-07-05", 2026) == "Jul 5"
    assert nice("2025-01-01", 2026) == "Jan 1, 2025"
    print("self-check ok")


def main() -> None:
    if "--check" in sys.argv:
        return check()
    login, token = os.environ.get("GH_LOGIN"), os.environ.get("GITHUB_TOKEN")
    if not login or not token:
        raise SystemExit("set GH_LOGIN and GITHUB_TOKEN")

    today = datetime.now(timezone.utc).date()
    first_year, repos = fetch_repos(login, token)
    days = fetch_days(login, token, first_year, today)
    if not MATCH_GITHUB:
        days = without(days, refresh_commits())

    if "--year" in sys.argv:
        year = sys.argv[sys.argv.index("--year") + 1]
        return print(json.dumps({d: n for d, n in days.items() if d.startswith(year)}))

    last = dict(sorted(days.items())[-365:])
    langs, s, week = languages(repos), streaks(days), best_week(days)
    (run, since, _), (longest, begin, end) = s["current"], s["longest"]
    near = lambda iso: nice(iso, today.year)
    # A live record would print the same number twice, so its place goes to the best week.
    beside = ((longest, "longest streak", f"{near(begin)} to {near(end)}") if longest > run
              else (week[0], "best week", f"from {near(week[1])}"))
    for theme in THEMES:
        write(OUT / f"streak-{theme}.svg", draw_pair(
            theme, (run, "day streak", f"since {near(since)}" if run else "starts today"), beside))
        write(OUT / f"totals-{theme}.svg", draw_pair(
            theme, (sum(last.values()), "contributions", "in the last year"),
            (sum(days.values()), "all time", f"since {first_year}")))
        write(OUT / f"month-{theme}.svg", draw_month(theme, days))
        write(OUT / f"languages-{theme}.svg", draw_langs(theme, langs))


if __name__ == "__main__":
    main()
