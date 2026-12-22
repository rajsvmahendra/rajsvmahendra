#!/usr/bin/env python3
"""
Render data/contributions.json as an animated, teal-themed contribution heatmap.

The grid is the full 7 x N-week calendar from the last active day. Each cell
reveals once with a diagonal top-to-bottom cascade, then freezes (CSS keyframes
in the SVG <style> — SMIL-free, works in GitHub's <img> rendering).

Output: assets/activity.svg
"""
import datetime
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
IN_PATH = os.path.join(ROOT, "data", "contributions.json")
OUT_PATH = os.path.join(ROOT, "assets", "activity.svg")

# teal-glass ramp: empty -> brightest
PALETTE = ["#152420", "#0c3a31", "#0e5b46", "#12a184", "#2dd4bf", "#5eead4"]

CELL = 11
GAP = 3
STEP = CELL + GAP
PAD = 26
LEFT_LABEL_W = 34
TOP_LABEL_H = 26
TITLEBAR_H = 40

BG = "#0a1210"
BG2 = "#0e1a16"
FRAME = "#2dd4bf"
MUTED = "#8ba39b"
INK = "#e9f1ee"
TEAL = "#2dd4bf"

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def level_for(count):
    if count <= 0:
        return 0
    if count <= 1:
        return 1
    if count <= 2:
        return 2
    if count <= 3:
        return 3
    if count <= 4:
        return 4
    return 5


def build_grid(days):
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7
    grid = []
    col = [None] * lead
    for d in days:
        date = datetime.date.fromisoformat(d["date"])
        weekday = (date.weekday() + 1) % 7
        while len(col) < weekday:
            col.append(None)
        col.append((d["date"], d["count"] if "count" in d else d["score"],
                    level_for(d.get("count", d.get("score", 0)))))
        if len(col) == 7:
            grid.append(col)
            col = []
    if col:
        while len(col) < 7:
            col.append(None)
        grid.append(col)
    return grid


def render(data):
    days = data["days"]
    total = data["total"]
    active = data.get("active_days", sum(1 for d in days if (d.get("count", d.get("score", 0)) > 0)))
    grid = build_grid(days)
    n_cols = len(grid)

    art_w = n_cols * STEP - GAP
    art_h = 7 * STEP - GAP

    canvas_w = PAD + LEFT_LABEL_W + art_w + PAD
    month_labels = []
    seen = set()
    for ci, column in enumerate(grid):
        for cell in column:
            if cell is None:
                continue
            date = datetime.date.fromisoformat(cell[0])
            if date.day <= 7:
                key = (date.year, date.month)
                if key not in seen:
                    seen.add(key)
                    month_labels.append((ci, MONTHS[date.month - 1]))
            break

    stats_h = 74
    canvas_h = TITLEBAR_H + TOP_LABEL_H + art_h + stats_h + PAD

    css = f"""
@keyframes cell {{ from {{ opacity: 0; transform: translateY(-5px); }} to {{ opacity: 1; transform: translateY(0); }} }}
.c {{ opacity: 1; animation: cell 0.38s cubic-bezier(.2,.8,.2,1) backwards; }}
@media (prefers-reduced-motion: reduce) {{ .c {{ animation: none !important; opacity: 1 !important; }} }}
""".strip()

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" '
        f'viewBox="0 0 {canvas_w} {canvas_h}" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif">',
        f'<style>{css}</style>',
        '<defs>'
        f'<linearGradient id="abg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{BG2}"/><stop offset="1" stop-color="{BG}"/></linearGradient>'
        f'<radialGradient id="aglow" cx="0.5" cy="0.1" r="0.9">'
        f'<stop offset="0" stop-color="#14b8a6" stop-opacity="0.14"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>'
        '</defs>',
        f'<rect width="{canvas_w}" height="{canvas_h}" rx="14" fill="url(#abg)"/>',
        f'<rect width="{canvas_w}" height="{canvas_h}" rx="14" fill="url(#aglow)"/>',
        f'<rect x="0.75" y="0.75" width="{canvas_w-1.5}" height="{canvas_h-1.5}" rx="14" '
        f'fill="none" stroke="{FRAME}" stroke-opacity="0.38" stroke-width="1.2"/>',
        f'<line x1="0" y1="{TITLEBAR_H}" x2="{canvas_w}" y2="{TITLEBAR_H}" stroke="{FRAME}" stroke-opacity="0.16"/>',
    ]
    parts.append(f'<text x="{PAD}" y="{TITLEBAR_H/2 + 4}" font-size="13.5" font-weight="700" fill="{INK}">Contribution Activity</text>')
    parts.append(f'<text x="{canvas_w - PAD}" y="{TITLEBAR_H/2 + 3}" text-anchor="end" font-family="ui-monospace, Menlo, Consolas, monospace" font-size="10.5" fill="{MUTED}">'
                 f'{total} contribution{"s" if total != 1 else ""} in the last year</text>')

    grid_top = TITLEBAR_H + TOP_LABEL_H
    grid_left = PAD + LEFT_LABEL_W

    for ci, label in month_labels:
        x = grid_left + ci * STEP
        parts.append(f'<text x="{x}" y="{TITLEBAR_H + 15}" fill="{MUTED}" font-size="10">{label}</text>')

    for wi, wname in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        y = grid_top + wi * STEP + CELL * 0.8
        parts.append(f'<text x="{PAD}" y="{y:.1f}" fill="{MUTED}" font-size="9.5">{wname}</text>')

    for ci, column in enumerate(grid):
        gx = grid_left + ci * STEP
        for ri, cell in enumerate(column):
            if cell is None:
                continue
            date_s, count, lvl = cell
            gy = grid_top + ri * STEP
            delay = ci * 0.018 + ri * 0.045
            plural = "s" if count != 1 else ""
            parts.append(
                f'<rect class="c" x="{gx}" y="{gy}" width="{CELL}" height="{CELL}" rx="2.6" '
                f'fill="{PALETTE[lvl]}" style="animation-delay:{delay:.3f}s">'
                f'<title>{date_s}: {count} contribution{plural}</title></rect>'
            )

    # legend
    leg_y = grid_top + art_h + 12
    legend_len = len(PALETTE) * (CELL + 2) + 66
    leg_x = canvas_w - PAD - legend_len
    parts.append(f'<text x="{leg_x}" y="{leg_y + CELL * 0.8:.1f}" fill="{MUTED}" font-size="10" text-anchor="end">Less</text>')
    lx = leg_x + 10
    for lvl, color in enumerate(PALETTE):
        parts.append(f'<rect x="{lx}" y="{leg_y}" width="{CELL}" height="{CELL}" rx="2.4" fill="{color}"/>')
        lx += CELL + 2
    parts.append(f'<text x="{lx + 6}" y="{leg_y + CELL * 0.8:.1f}" fill="{MUTED}" font-size="10">More</text>')

    # stats footer
    best = max(days, key=lambda d: (d.get("count", d.get("score", 0))))
    best_count = best.get("count", best.get("score", 0))
    sep_y = leg_y + CELL + 12
    parts.append(f'<line x1="0" y1="{sep_y}" x2="{canvas_w}" y2="{sep_y}" stroke="{FRAME}" stroke-opacity="0.22"/>')
    ly = sep_y + 20
    parts.append(f'<text x="{PAD}" y="{ly}" font-size="12" fill="{MUTED}">Total</text>')
    parts.append(f'<text x="{PAD}" y="{ly + 20}" font-family="ui-monospace, Menlo, Consolas, monospace" font-size="16" font-weight="700" fill="{TEAL}">{total:,}</text>')
    parts.append(f'<text x="{PAD + 170}" y="{ly}" font-size="12" fill="{MUTED}">Active days</text>')
    parts.append(f'<text x="{PAD + 170}" y="{ly + 20}" font-family="ui-monospace, Menlo, Consolas, monospace" font-size="16" font-weight="700" fill="#a78bfa">{active}</text>')
    parts.append(f'<text x="{PAD + 330}" y="{ly}" font-size="12" fill="{MUTED}">Best day</text>')
    parts.append(f'<text x="{PAD + 330}" y="{ly + 20}" font-family="ui-monospace, Menlo, Consolas, monospace" font-size="16" font-weight="700" fill="#22d3ee">{best_count} · {best["date"]}</text>')

    parts.append('</svg>')
    return "\n".join(parts)


def main():
    with open(IN_PATH) as fh:
        data = json.load(fh)
    # normalise keys: {"score": n, "date": d} from ghchart vs {"count": n}
    days = []
    for d in data["days"]:
        days.append({"date": d["date"], "count": d.get("count", d.get("score", 0))})
    data["days"] = days
    svg = render(data)
    with open(OUT_PATH, "w") as fh:
        fh.write(svg)
    print(f"Wrote {OUT_PATH} ({len(svg)//1024} KB)")


if __name__ == "__main__":
    main()
