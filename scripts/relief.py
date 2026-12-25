"""Draw the last year of GitHub contributions as a relief map, in light and dark.

Usage: relief.py <calendar.json> <output folder>
The JSON is the answer to the GraphQL query in .github/workflows/relief.yml.
"""
import json
import math
import sys
from datetime import date
from pathlib import Path

W, H = 1280, 470
LEFT, WIDTH, SLANT = 50, 1040, 140   # each row further back moves right by a share of SLANT
FRONT, DEPTH, PEAK = 400, 130, 170   # y of the front row, depth of the map, tallest hill
COLS, ROWS = 212, 22
MARGIN = 2   # empty weeks at both ends, so that the hills come down to the ground

THEMES = {
    "light": dict(land="#f6f0e6", line="#8a6f4d", ink="#1c1a17", mute="#5d564c", hot="#e8480c", halo="#ffffff"),
    "dark": dict(land="#1b1814", line="#b39a78", ink="#f3eee6", mute="#aaa093", hot="#ff6a2b", halo="#0d1117"),
}


def load(path):
    user = json.loads(Path(path).read_text())["data"]["user"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [
        (week, day["weekday"], day["contributionCount"], date.fromisoformat(day["date"]))
        for week, w in enumerate(calendar["weeks"])
        for day in w["contributionDays"]
    ]
    return calendar["totalContributions"], days


def make_terrain(days):
    """Return height(week, weekday) from 0 to 1: every day is a small hill."""
    # The square root keeps one huge day from flattening the rest of the year.
    hills = [(w, d, math.sqrt(n)) for w, d, n, _ in days if n]

    def raw(week, weekday):
        return sum(
            h * math.exp(-(((week - w) / 0.9) ** 2) - ((weekday - d) / 0.9) ** 2)
            for w, d, h in hills
            if abs(week - w) < 3
        )

    top = max((raw(w, d) for w, d, _ in hills), default=1)
    return lambda week, weekday: raw(week, weekday) / top


def draw(total, days, theme):
    days = [(w + MARGIN, *rest) for w, *rest in days]
    weeks = max(w for w, *_ in days) + MARGIN
    height = make_terrain(days)

    def project(week, weekday, h):
        back = 1 - weekday / 6   # Sunday is at the back, Saturday at the front
        return LEFT + WIDTH * week / weeks + SLANT * back, FRONT - DEPTH * back - PEAK * h

    rows = []
    outline = []
    for r in range(ROWS):
        weekday = 6 * r / (ROWS - 1)
        points = []
        for c in range(COLS + 1):
            week = weeks * c / COLS
            x, y = project(week, weekday, height(week, weekday))
            outline.append((x, y))
            points.append(f"{x:.1f},{y:.1f}")
        x0, y0 = project(0, weekday, 0)
        x1, _ = project(weeks, weekday, 0)
        foot = y0 + (14 if r == ROWS - 1 else 8)
        line = " ".join(points)
        rows.append(
            f'<path d="M{x0:.1f},{foot:.1f} {line} {x1:.1f},{foot:.1f}Z" fill="{theme["land"]}"/>'
            f'<path d="M{line}" fill="none" stroke="{theme["line"]}" stroke-width="{1.8 if r % 4 == 1 else 1.1}"/>'
        )

    labels = []
    month = last_x = None
    for w, _, _, day in days:
        if day.month != month:
            x, _ = project(w, 6, 0)
            if month is not None and (last_x is None or x - last_x > 50) and x < LEFT + WIDTH - 20:
                labels.append(f'<text x="{x:.0f}" y="{FRONT + 42}" font-size="20">{day:%b}</text>')
                last_x = x
            month = day.month

    marker = ""
    week, weekday, count, day = max(days, key=lambda d: d[2])
    if count:
        x, y = project(week, weekday, height(week, weekday))
        text_x = min(max(x, 150), W - 150)
        # The label goes above every hill near it, so that no line runs through the text.
        text_y = min(py for px, py in outline if abs(px - text_x) < 85) - 16
        marker = (
            f'<path d="M{x:.1f},{y:.1f}V{text_y + 8:.1f}" stroke="{theme["hot"]}" stroke-width="3"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{theme["hot"]}" stroke="{theme["halo"]}" stroke-width="3"/>'
            f'<text x="{text_x:.0f}" y="{text_y:.0f}" text-anchor="middle" font-size="22" font-weight="600" '
            f'fill="{theme["hot"]}">{count} on {day.day} {day:%b}</text>'
        )

    title = f"{total:,} contributions in the last year"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{title}" '
        'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">'
        f'{"".join(rows)}<g fill="{theme["mute"]}">{"".join(labels)}</g>{marker}'
        f'<text x="{LEFT}" y="38" font-size="28" font-weight="600" fill="{theme["ink"]}">{title}</text></svg>\n'
    )


if __name__ == "__main__":
    total, days = load(sys.argv[1])
    for name, theme in THEMES.items():
        Path(sys.argv[2], f"relief-{name}.svg").write_text(draw(total, days, theme))
