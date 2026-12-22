#!/usr/bin/env python3
"""
build_assets.py — render every animated asset used by the README from real data.

Reads : data/profile.json  (profile, repos, language distribution, contributions)
Writes: README.md and the hero, highlights, signal, language, project,
        and contribution SVGs under assets/.

Repository metrics and project metadata are derived from the current public
GitHub snapshot. Curated project order and visual styling live in profile.config.json.

The avatar is a public image; it is cached in assets/avatar.jpg and embedded
as a base64 data URI in the hero so the README is self-contained.

Set STATIC=1 to emit frozen, fully-visible SVGs (no animation) — used for
previews and tests.
"""
import base64
import datetime
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data", "profile.json")
ASSETS = os.path.join(ROOT, "assets")
CONFIG = json.load(open(os.path.join(ROOT, "profile.config.json"), encoding="utf-8"))
FEATURED = CONFIG["featured"]
SELECTED = CONFIG["selected"]

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

INK = "#e9f1ee"
MUTED = "#8ba39b"
TEAL = "#14b8a6"
TEAL_BRIGHT = "#2dd4bf"

LANGUAGE_COLORS = {
    "Kotlin": "#a97bff",
    "JavaScript": "#f1e05a",
    "HTML": "#f97316",
    "CSS": "#519aba",
    "TypeScript": "#58a6ff",
    "Python": "#4b8bd4",
    "C#": "#4b9e41",
    "Java": "#b07219",
    "SCSS": "#cc6699",
    "Jupyter Notebook": "#f37626",
    "Shell": "#89e051",
    "Dockerfile": "#5b8a90",
    "TSQL": "#d6746a",
    "PowerShell": "#5a9dd4",
    "GLSL": "#ef3843",
}

HTML_ESCAPES = {"&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&apos;"}

# ---------------------------------------------------------------- animation helpers
STATIC = bool(os.environ.get("STATIC"))

CSS_IN = """
<style>
  @keyframes fadeUp { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
  .in { opacity: 1; animation: fadeUp 0.55s cubic-bezier(.2,.8,.2,1) backwards; }
  @media (prefers-reduced-motion: reduce) { .in { animation: none !important; opacity: 1 !important; } }
</style>"""


def e(s):
    for k, v in HTML_ESCAPES.items():
        s = str(s).replace(k, v)
    return s


def in_group(delay, body, dy=10):
    """Wrapper <g> that fades/slides in once (SMIL-free, CSS-driven)."""
    if STATIC:
        return f"<g>{body}</g>"
    return f'<g class="in" style="animation-delay:{delay:.2f}s">{body}</g>'


def load_data():
    with open(DATA, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_avatar(url):
    cached = os.path.join(ASSETS, "avatar.jpg")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "profile-readme-bot/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        if len(data) < 1000:
            raise ValueError("avatar suspiciously small")
        with open(cached, "wb") as fh:
            fh.write(data)
    except Exception as ex:
        if not os.path.exists(cached):
            print(f"[warn] avatar download failed ({ex}); using initials", file=sys.stderr)
            return None
        print(f"[warn] avatar refresh failed ({ex}); retaining cached avatar", file=sys.stderr)
    raw = open(cached, "rb").read()
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        mime = "image/png"
    else:
        mime = "image/jpeg"
    return base64.b64encode(raw).decode("ascii"), mime


def rel_date(iso):
    d = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).date()
    delta = (datetime.date.today() - d).days
    if delta <= 0:
        return "today"
    if delta == 1:
        return "yesterday"
    if delta < 30:
        return f"{delta} days ago"
    if delta < 365:
        return f"{delta // 30} months ago"
    return f"{delta // 365} year{'s' if delta // 365 > 1 else ''} ago"


# ---------------------------------------------------------------- hero
def render_hero(profile, avatar):
    W, H = 920, 360
    name = profile["name"]
    login = profile["login"]

    pills = [l for l in profile["language_distribution"].keys() if l not in ("HTML", "CSS")][:4]
    pill_items = []
    for l in pills:
        pill_items.append({"lang": l, "color": LANGUAGE_COLORS.get(l, "#2dd4bf")})

    big_stars = profile["total_stars"]
    big_repos = profile["public_repos"]

    av_x, av_y, av_r = 116, 168, 64
    if avatar:
        b64, mime = avatar
        avatar_img = f'<image href="data:{mime};base64,{b64}" x="{av_x - av_r}" y="{av_y - av_r}" width="{av_r * 2}" height="{av_r * 2}" clip-path="url(#avclip)"/>'
    else:
        initials = "".join(w[0] for w in name.split()[:2]).upper()
        avatar_img = (
            f'<circle cx="{av_x}" cy="{av_y}" r="{av_r}" fill="#0f332e" stroke="#14b8a6" stroke-opacity="0.6"/>'
            f'<text x="{av_x}" y="{av_y + 12}" text-anchor="middle" font-family="{FONT}" font-size="42" font-weight="700" fill="#2dd4bf">{initials}</text>'
        )

    # build pills list
    pill_items2 = []
    pill_x2 = 218
    for p in pill_items:
        label = p["lang"]
        w = 26 + len(label) * 8.6
        pill_items2.append(f'''
          <g transform="translate({pill_x2},258)">
            <rect width="{w:.0f}" height="31" rx="15.5" fill="#0e1d19" stroke="#1f3a32"/>
            <circle cx="16" cy="15.5" r="4.5" fill="{p['color']}"/>
            <text x="29" y="20.5" font-family="{FONT}" font-size="12.5" font-weight="600" fill="#c9dcd5">{e(label)}</text>
          </g>''')
        pill_x2 += w + 14
    pills_svg = "".join(pill_items2)

    handle_body = f'''
        <rect x="218" y="80" width="196" height="34" rx="9" fill="#0b1a16" stroke="#16302a"/>
        <circle cx="238" cy="97" r="4" fill="#2dd4bf"/>
        <text x="252" y="102" font-family="{MONO}" font-size="15" fill="#5eead4">@{e(login)}</text>
    '''
    name_body = f'''
        <text x="218" y="158" font-family="{FONT}" font-size="39" font-weight="800" fill="#f4fbf9">{e(name)}</text>
    '''
    headline = CONFIG["headline"].replace("|", "·")
    role_body = f'''
        <text x="218" y="188" font-family="{FONT}" font-size="14.5" font-weight="600" fill="#5eead4">{e(headline)}</text>
        <text x="218" y="216" font-family="{FONT}" font-size="13" fill="#94a89f">{e(CONFIG["university"])}</text>
    '''
    stars_body = f'''
        <text x="786" y="158" text-anchor="middle" font-family="{FONT}" font-size="86" font-weight="800" fill="url(#herograd)">{big_stars}</text>
        <text x="786" y="192" text-anchor="middle" font-family="{MONO}" font-size="12" letter-spacing="3" fill="#2dd4bf">STARS EARNED</text>
        <text x="786" y="214" text-anchor="middle" font-family="{FONT}" font-size="12" fill="#7c8f87">across owned, non-fork repositories</text>
    '''

    ring1 = f'''<circle cx="{av_x}" cy="{av_y}" r="{av_r + 11}" fill="none" stroke="url(#tealring)" stroke-width="3" opacity="0.95"/>'''
    ring2 = f'''<circle cx="{av_x}" cy="{av_y}" r="{av_r + 19}" fill="none" stroke="url(#tealring)" stroke-width="1.3" opacity="0.38"/>'''
    hero = (
        ring1 + "\n" +
        ring2 + "\n" +
        avatar_img + "\n" +
        in_group(0.10, handle_body) + "\n" +
        in_group(0.20, name_body) + "\n" +
        in_group(0.28, role_body) + "\n" +
        in_group(0.38, pills_svg) + "\n" +
        in_group(0.30, stars_body, dy=12)
    )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">
<defs>
  <linearGradient id="herobg" x1="0" y1="0" x2="0.85" y2="1">
    <stop offset="0" stop-color="#0d1a17"/><stop offset="0.55" stop-color="#0a1210"/><stop offset="1" stop-color="#070d0c"/>
  </linearGradient>
  <radialGradient id="heroglow" cx="0.82" cy="0.06" r="0.95">
    <stop offset="0" stop-color="#14b8a6" stop-opacity="0.28"/><stop offset="0.45" stop-color="#0ea5e9" stop-opacity="0.10"/><stop offset="1" stop-color="#000" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="heroglow2" cx="0.05" cy="0.98" r="0.85">
    <stop offset="0" stop-color="#065f46" stop-opacity="0.30"/><stop offset="1" stop-color="#000" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="tealring" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#2dd4bf"/><stop offset="1" stop-color="#14b8a6"/>
  </linearGradient>
  <linearGradient id="herograd" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#99f6e4"/><stop offset="0.55" stop-color="#2dd4bf"/><stop offset="1" stop-color="#0d9488"/>
  </linearGradient>
  <clipPath id="avclip"><circle cx="{av_x}" cy="{av_y}" r="{av_r}"/></clipPath>
</defs>
{CSS_IN if not STATIC else ""}
<rect width="{W}" height="{H}" rx="18" fill="url(#herobg)"/>
<rect width="{W}" height="{H}" rx="18" fill="url(#heroglow)"/>
<rect width="{W}" height="{H}" rx="18" fill="url(#heroglow2)"/>
<rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="17.5" fill="none" stroke="#2dd4bf" stroke-opacity="0.32" stroke-width="1.4"/>
<text x="44" y="28" font-family="{MONO}" font-size="11" letter-spacing="3.5" fill="#3f9e8c">LIVE GITHUB PROFILE</text>
<text x="{W-44}" y="28" text-anchor="end" font-family="{MONO}" font-size="11" letter-spacing="2" fill="#3f9e8c">AUTO SYNC</text>
{hero}
<line x1="40" y1="308" x2="{W-40}" y2="308" stroke="#2dd4bf" stroke-opacity="0.13"/>
<text x="{W/2}" y="334" text-anchor="middle" font-family="{FONT}" font-size="12.5" fill="#7c8f87">{e(name)} — live data from GitHub · auto-refreshed by GitHub Actions</text>
</svg>'''
    return svg


# ---------------------------------------------------------------- highlights
def render_highlights(profile, latest, contrib):
    W, H = 860, 168
    top_languages = list(profile.get("language_distribution", {}).keys())[:3]
    lang_text = " · ".join(top_languages) if top_languages else "Language data unavailable"
    if contrib:
        contribution_text = f"{contrib['total']:,} contributions"
        contribution_sub = (f"Last verified · {contrib.get('fetched_at', '')[:10]}" if contrib.get("stale")
                            else "From GitHub's public calendar")
    else:
        contribution_text = "Contribution data unavailable"
        contribution_sub = "No number displayed rather than guessing"
    latest_name = latest.get("name", "Latest repository")
    latest_date = rel_date(latest["pushed_at"]) if latest.get("pushed_at") else "date unavailable"
    chips = [
        ("#2dd4bf", "#102e27", "TOP LANGUAGES", lang_text, "Detected from repository language bytes"),
        ("#34d399", "#0e2a24", "LATEST UPDATE", latest_name, f"Last pushed · {latest_date}"),
        ("#22d3ee", "#10242b", "PUBLIC SIGNAL", f"{profile['total_stars']} stars · {profile['total_forks']} forks", contribution_sub),
    ]
    chip_w, chip_h, gap = 250, 104, 16
    total_w = 3 * chip_w + 2 * gap
    x0 = (W - total_w) / 2
    y0 = 48
    chips_svg = []
    for i, (accent, bg, kicker, value, sub) in enumerate(chips):
        x = x0 + i * (chip_w + gap)
        value_lines = truncate_lines(wrap_text(value, 25), 1)
        sub_lines = truncate_lines(wrap_text(sub, 34), 1)
        chips_svg.append(in_group(0.20 + i * 0.12, f'''
            <rect x="{x:.1f}" y="{y0}" width="{chip_w}" height="{chip_h}" rx="12" fill="{bg}" stroke="#16332c"/>
            <rect x="{x:.1f}" y="{y0 + 14}" width="3.5" height="{chip_h - 28}" rx="1.75" fill="{accent}"/>
            <text x="{x + 18}" y="{y0 + 32}" font-family="{MONO}" font-size="10.5" letter-spacing="2.4" fill="{accent}">{e(kicker)}</text>
            <text x="{x + 18}" y="{y0 + 61}" font-family="{FONT}" font-size="14.5" font-weight="700" fill="#f2fbf8">{e(value_lines[0])}</text>
            <text x="{x + 18}" y="{y0 + 84}" font-family="{FONT}" font-size="10.5" fill="#8ba39b">{e(sub_lines[0])}</text>
        ''', dy=12))

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">
<defs>
  <linearGradient id="hlbg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0b2b25"/><stop offset="0.55" stop-color="#0a1f1b"/><stop offset="1" stop-color="#0d1a17"/>
  </linearGradient>
  <radialGradient id="hlglow" cx="0.5" cy="-0.3" r="0.95">
    <stop offset="0" stop-color="#14b8a6" stop-opacity="0.34"/><stop offset="0.5" stop-color="#0d9488" stop-opacity="0.13"/><stop offset="1" stop-color="#000" stop-opacity="0"/>
  </radialGradient>
</defs>
{CSS_IN if not STATIC else ""}
<rect width="{W}" height="{H}" rx="16" fill="url(#hlbg)"/>
<rect width="{W}" height="{H}" rx="16" fill="url(#hlglow)"/>
<rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="15" fill="none" stroke="#2dd4bf" stroke-opacity="0.38" stroke-width="1.3"/>
<text x="26" y="30" font-family="{MONO}" font-size="11" letter-spacing="3" fill="#2dd4bf">HIGHLIGHTS</text>
<text x="{W-26}" y="30" text-anchor="end" font-family="{MONO}" font-size="11" fill="#39bfa8">{e('> highlights.scan')}</text>
{''.join(chips_svg)}
</svg>'''
    return svg


# ---------------------------------------------------------------- signal
def render_signal(profile, contrib):
    W, H = 900, 202
    contribution_value = f"{contrib['total']:,}" if contrib else "—"
    contribution_note = (f"last verified {contrib.get('fetched_at', '')[:10]}" if contrib and contrib.get("stale")
                         else "contributions in the last year" if contrib else "calendar unavailable")
    cells = [
        ("STARS EARNED", str(profile["total_stars"]), "#2dd4bf"),
        ("CONTRIBUTIONS", contribution_value, "#c084fc"),
        ("PUBLIC REPOS", str(profile["public_repos"]), "#60a5fa"),
        ("FOLLOWERS", str(profile["followers"]), "#22d3ee"),
        ("FOLLOWING", str(profile["following"]), "#3fb950"),
    ]
    notes = ["on owned, non-fork repositories", contribution_note, "owned public repositories", "GitHub followers", "accounts followed"]
    cell_w, gap, cell_h = 158, 12, 112
    total_w = len(cells) * cell_w + (len(cells) - 1) * gap
    x0 = (W - total_w) / 2
    y0 = 72
    cell_svg = []
    for i, (label, value, color) in enumerate(cells):
        x = x0 + i * (cell_w + gap)
        cell_svg.append(in_group(0.15 + i * 0.08, f'''
            <rect x="{x:.1f}" y="{y0}" width="{cell_w}" height="{cell_h}" rx="13" fill="#0c1b18" stroke="#1c3530"/>
            <text x="{x + 14}" y="{y0 + 27}" font-family="{MONO}" font-size="9.6" letter-spacing="1.1" fill="{color}">{e(label)}</text>
            <text x="{x + 14}" y="{y0 + 66}" font-family="{FONT}" font-size="34" font-weight="800" fill="{color}">{e(value)}</text>
            <text x="{x + 14}" y="{y0 + 91}" font-family="{FONT}" font-size="9.4" fill="#8ba39b">{e(notes[i])}</text>
        ''', dy=10))

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">
<defs>
  <linearGradient id="sigbg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0b2b25"/><stop offset="0.5" stop-color="#0a1c18"/><stop offset="1" stop-color="#0d1610"/>
  </linearGradient>
  <radialGradient id="sigglow" cx="0.28" cy="-0.35" r="0.95">
    <stop offset="0" stop-color="#14b8a6" stop-opacity="0.33"/><stop offset="0.55" stop-color="#0d9488" stop-opacity="0.12"/><stop offset="1" stop-color="#000" stop-opacity="0"/>
  </radialGradient>
</defs>
{CSS_IN if not STATIC else ""}
<rect width="{W}" height="{H}" rx="16" fill="url(#sigbg)"/>
<rect width="{W}" height="{H}" rx="16" fill="url(#sigglow)"/>
<rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="15" fill="none" stroke="#2dd4bf" stroke-opacity="0.36" stroke-width="1.3"/>
<text x="26" y="34" font-family="{FONT}" font-size="21" font-weight="700" fill="#f2fbf8">Profile Signal</text>
<text x="26" y="52" font-family="{MONO}" font-size="9.5" letter-spacing="1.6" fill="#5cc9b3">LIVE PUBLIC GITHUB DATA · REFRESHED DAILY</text>
<text x="{W-26}" y="34" text-anchor="end" font-family="{MONO}" font-size="12" fill="#2dd4bf">{e('> signal.scan')}</text>
{''.join(cell_svg)}
</svg>'''
    return svg


# ---------------------------------------------------------------- stack
def render_stack(profile):
    W, H = 860, 266
    dist = profile["language_distribution"]
    rows = 7
    shown = list(dist.items())[:rows]
    other = list(dist.items())[rows:]
    other_share = sum(v["share"] for _, v in other)

    bar_x, bar_w, bar_y_top, row_h = 172, 498, 66, 25

    bars = []
    for i, (lang, info) in enumerate(shown):
        y = bar_y_top + i * row_h
        color = LANGUAGE_COLORS.get(lang, "#2dd4bf")
        share = info["share"]
        fill_w = bar_w * share / 100
        bars.append(in_group(0.15 + i * 0.08, f'''
            <circle cx="36" cy="{y + 8}" r="6" fill="{color}"/>
            <text x="50" y="{y + 12}" font-family="{FONT}" font-size="11.5" font-weight="700" fill="{color}">{e(lang)}</text>
            <rect x="{bar_x}" y="{y + 2}" width="{bar_w}" height="12" rx="6" fill="#14211e"/>
            <rect x="{bar_x}" y="{y + 2}" width="{fill_w:.1f}" height="12" rx="6" fill="{color}"/>
            <text x="{bar_x + bar_w + 70}" y="{y + 12}" text-anchor="end" font-family="{MONO}" font-size="11.5" font-weight="700" fill="{color}">{share:.1f}%</text>
        ''', dy=8))

    more_y = bar_y_top + rows * row_h + 16

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">
<defs>
  <linearGradient id="stackbg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0b2b25"/><stop offset="0.5" stop-color="#0a1f1b"/><stop offset="1" stop-color="#0d1a20"/>
  </linearGradient>
  <radialGradient id="stackglow" cx="0.72" cy="-0.35" r="0.95">
    <stop offset="0" stop-color="#14b8a6" stop-opacity="0.32"/><stop offset="0.55" stop-color="#0d9488" stop-opacity="0.10"/><stop offset="1" stop-color="#000" stop-opacity="0"/>
  </radialGradient>
</defs>
{CSS_IN if not STATIC else ""}
<rect width="{W}" height="{H}" rx="16" fill="url(#stackbg)"/>
<rect width="{W}" height="{H}" rx="16" fill="url(#stackglow)"/>
<rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="15" fill="none" stroke="#2dd4bf" stroke-opacity="0.36" stroke-width="1.3"/>
<text x="26" y="34" font-family="{FONT}" font-size="21" font-weight="700" fill="#f2fbf8">Language Stack</text>
<text x="26" y="50" font-family="{MONO}" font-size="9.5" letter-spacing="1.4" fill="#5cc9b3">REPOSITORY LANGUAGE SHARE — BYTE-WEIGHTED, NON-FORK REPOS</text>
<text x="{W-26}" y="34" text-anchor="end" font-family="{MONO}" font-size="12" fill="#2dd4bf">{e('> stack.scan')}</text>
{''.join(bars)}
<text x="26" y="{more_y}" font-family="{FONT}" font-size="11.5" fill="#7c8f87">{e('Also detected: ' + ', '.join(l for l, _ in other)) if other else 'Bars are relative to the most-used language; percentages show the actual byte share.'}</text>
</svg>'''
    return svg


# ---------------------------------------------------------------- shared svg helpers
def split_name_lines(name, max_chars):
    parts = str(name).split("-")
    lines, cur = [], ""
    for i, p in enumerate(parts):
        seg = p + ("-" if i < len(parts) - 1 else "")
        if len(cur) + len(seg) <= max_chars:
            cur += seg
        else:
            if cur:
                lines.append(cur)
            cur = seg
    if cur:
        lines.append(cur)
    return lines


def wrap_text(text, max_chars):
    words = str(text).split()
    lines, cur = [], ""
    for w in words:
        if len(w) > max_chars:
            if cur:
                lines.append(cur)
                cur = ""
            while len(w) > max_chars:
                lines.append(w[:max_chars])
                w = w[max_chars:]
            cur = w
            continue
        candidate = (cur + " " + w).strip()
        if len(candidate) <= max_chars:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def truncate_lines(lines, max_lines):
    if len(lines) <= max_lines:
        return lines
    return lines[:max_lines - 1] + [lines[max_lines - 1].rstrip() + "…"]


def render_featured(profile, featured_names):
    """Render four curated projects without inferred percentages or fake scores."""
    W, H = 860, 330
    repos = {r["name"]: r for r in profile["repos"]}
    names = [name for name in featured_names if name in repos][:4]
    if not names:
        return render_unavailable("Featured projects", "No configured featured repositories were found in the public API response.", W, H)
    detail = repos[names[0]]
    tiles_svg = []
    tw, th, gap = 224, 116, 13
    x0, y0 = 24, 34
    for i, name in enumerate(names):
        repo = repos[name]
        x = x0 + (i % 2) * (tw + gap)
        y = y0 + (i // 2) * (th + gap)
        primary = repo.get("primary_language") or "No language"
        color = LANGUAGE_COLORS.get(primary, "#2dd4bf")
        short = primary[:2].upper() if primary != "No language" else "—"
        display_name = CONFIG.get("project_titles", {}).get(name, name)
        label = display_name if len(display_name) <= 22 else display_name[:21].rstrip("-_ ") + "…"
        tiles_svg.append(in_group(0.12 + i * 0.09, f'''
            <rect x="{x:.1f}" y="{y:.1f}" width="{tw}" height="{th}" rx="12" fill="#0c1613" stroke="#1c3530"/>
            <rect x="{x:.1f}" y="{y + 12}" width="3.5" height="{th - 24}" rx="1.75" fill="#2dd4bf" opacity="0.9"/>
            <circle cx="{x + 38}" cy="{y + 35}" r="19" fill="{color}" fill-opacity="0.16" stroke="{color}" stroke-opacity="0.55"/>
            <text x="{x + 38}" y="{y + 39}" text-anchor="middle" font-family="{MONO}" font-size="11" font-weight="800" fill="{color}">{e(short)}</text>
            <text x="{x + tw - 15}" y="{y + 24}" text-anchor="end" font-family="{MONO}" font-size="10" fill="#39bfa8">OPEN</text>
            <text x="{x + 15}" y="{y + 76}" font-family="{FONT}" font-size="13.5" font-weight="700" fill="#f2fbf8">{e(label)}</text>
            <text x="{x + 15}" y="{y + 98}" font-family="{MONO}" font-size="9.5" font-weight="600" letter-spacing="0.4" fill="#7c8f87">{e(primary)} · ★ {repo.get('stars', 0)}</text>
        ''', dy=10))

    dx, dy, dw, dh = 548, 24, 288, 282
    detail_name = CONFIG.get("project_titles", {}).get(detail["name"], detail["name"])
    detail_title_lines = truncate_lines(wrap_text(detail_name, 19), 2)
    detail_title_svg = "".join(
        f'<text x="{dx + 16}" y="{dy + 57 + i * 23}" font-family="{FONT}" font-size="20" font-weight="800" fill="#e8fbf6">{e(line)}</text>'
        for i, line in enumerate(detail_title_lines)
    )
    detail_lines = truncate_lines(wrap_text(detail.get("description") or "No public description has been set for this repository.", 36), 3)
    desc_start_y = dy + (108 if len(detail_title_lines) > 1 else 92)
    desc_svg = "".join(
        f'<text x="{dx + 16}" y="{desc_start_y + i * 16}" font-family="{FONT}" font-size="11.5" fill="#a8bdb4">{e(line)}</text>'
        for i, line in enumerate(detail_lines)
    )
    primary = detail.get("primary_language") or "Language not specified"
    pushed = rel_date(detail["pushed_at"]) if detail.get("pushed_at") else "date unavailable"
    detail_svg = f'''
      <rect x="{dx}" y="{dy}" width="{dw}" height="{dh}" rx="14" fill="#0e2320" stroke="#1f4a3e" stroke-width="1.2"/>
      <text x="{dx + 16}" y="{dy + 27}" font-family="{MONO}" font-size="10" letter-spacing="2.2" fill="#2dd4bf">SPOTLIGHT · FEATURED</text>
      {detail_title_svg}
      {desc_svg}
      <line x1="{dx + 16}" y1="{dy + 172}" x2="{dx + dw - 16}" y2="{dy + 172}" stroke="#1f4a3e"/>
      <text x="{dx + 16}" y="{dy + 196}" font-family="{FONT}" font-size="11.5" fill="#c9dcd5">{e(primary)} · {detail.get('stars', 0)} stars · {detail.get('forks', 0)} forks</text>
      <text x="{dx + 16}" y="{dy + 218}" font-family="{FONT}" font-size="11.5" fill="#7c8f87">Updated {e(pushed)}</text>
      <text x="{dx + 16}" y="{dy + 262}" font-family="{MONO}" font-size="13" font-weight="700" fill="#5eead4">OPEN REPOSITORY BELOW</text>
    '''

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">
<defs>
  <linearGradient id="featbg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b2b25"/><stop offset="0.5" stop-color="#0a1f1b"/><stop offset="1" stop-color="#0d1a19"/></linearGradient>
  <radialGradient id="featglow" cx="0.16" cy="-0.4" r="0.9"><stop offset="0" stop-color="#14b8a6" stop-opacity="0.32"/><stop offset="0.6" stop-color="#0d9488" stop-opacity="0.10"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
</defs>
{CSS_IN if not STATIC else ""}
<rect width="{W}" height="{H}" rx="16" fill="url(#featbg)"/><rect width="{W}" height="{H}" rx="16" fill="url(#featglow)"/>
<rect x="0.75" y="0.75" width="{W-1.5}" height="{H-1.5}" rx="15" fill="none" stroke="#2dd4bf" stroke-opacity="0.36" stroke-width="1.3"/>
<text x="24" y="22" font-family="{MONO}" font-size="10.5" letter-spacing="2.4" fill="#2dd4bf">FEATURED WORK · {len(names):02d}</text>
<text x="{W-24}" y="22" text-anchor="end" font-family="{MONO}" font-size="11" fill="#39bfa8">{e('> projects.scan')}</text>
{''.join(tiles_svg)}{detail_svg}
</svg>'''
    return svg


def render_selected(profile, names):
    W = 860
    repos = {r["name"]: r for r in profile["repos"]}
    names = [name for name in names if name in repos][:6]
    if not names:
        return render_unavailable("Selected work", "No selected repositories were found in the public API response.", W, 210)
    cols, card_h, row_gap = 3, 184, 14
    card_w = (W - 48 - (cols - 1) * 14) / cols
    rows = (len(names) + cols - 1) // cols
    H = 30 + rows * card_h + (rows - 1) * row_gap + 18
    cards = []
    for i, name in enumerate(names):
        repo = repos[name]
        display_name = CONFIG.get("project_titles", {}).get(name, name)
        x = 24 + (i % cols) * (card_w + 14)
        y = 18 + (i // cols) * (card_h + row_gap)
        primary = repo.get("primary_language") or "No language"
        color = LANGUAGE_COLORS.get(primary, "#2dd4bf")
        title_lines = truncate_lines(split_name_lines(display_name, 25), 2)
        title_svg = "".join(
            f'<text x="{x + 16}" y="{y + 36 + j * 18}" font-family="{FONT}" font-size="13" font-weight="800" fill="#58a6ff">{e(line)}</text>'
            for j, line in enumerate(title_lines)
        )
        lang_y = y + 40 + (len(title_lines) - 1) * 18 + 23
        desc = (repo.get("description") or "No public description has been set.").strip()
        desc_lines = truncate_lines(wrap_text(desc, 34), 3)
        desc_svg = "".join(
            f'<text x="{x + 16}" y="{lang_y + 23 + j * 15}" font-family="{FONT}" font-size="10.5" fill="#a8bdb4">{e(line)}</text>'
            for j, line in enumerate(desc_lines)
        )
        pushed = rel_date(repo["pushed_at"]) if repo.get("pushed_at") else "date unavailable"
        cards.append(in_group(0.12 + i * 0.06, f'''
            <rect x="{x:.1f}" y="{y}" width="{card_w:.1f}" height="{card_h}" rx="14" fill="#0c1613" stroke="#1c3530"/>
            {title_svg}
            <circle cx="{x + 19}" cy="{lang_y + 4}" r="4.5" fill="{color}"/>
            <text x="{x + 31}" y="{lang_y + 8}" font-family="{FONT}" font-size="10" font-weight="600" fill="#c9dcd5">{e(primary)}</text>
            {desc_svg}
            <line x1="{x + 16}" y1="{y + 154}" x2="{x + card_w - 16}" y2="{y + 154}" stroke="#1c3530"/>
            <text x="{x + 16}" y="{y + 173}" font-family="{MONO}" font-size="9.5" fill="#fbbf24">★ {repo.get('stars', 0)} · {repo.get('forks', 0)} forks</text>
            <text x="{x + card_w - 16}" y="{y + 173}" text-anchor="end" font-family="{FONT}" font-size="9" fill="#7c8f87">{e(pushed)}</text>
        ''', dy=10))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">
<defs><radialGradient id="selglow" cx="0.78" cy="-0.4" r="0.9"><stop offset="0" stop-color="#14b8a6" stop-opacity="0.16"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient></defs>
{CSS_IN if not STATIC else ""}
<rect width="{W}" height="{H}" rx="14" fill="#070d0c"/><rect width="{W}" height="{H}" rx="14" fill="url(#selglow)"/>
{''.join(cards)}
</svg>'''
    return svg


def render_unavailable(title, message, width=860, height=180):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="{FONT}">
<defs><linearGradient id="ubg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#0b2b25"/><stop offset="1" stop-color="#0d1117"/></linearGradient></defs>
<rect width="{width}" height="{height}" rx="16" fill="url(#ubg)" stroke="#2dd4bf" stroke-opacity=".35"/>
<text x="28" y="48" font-size="21" font-weight="700" fill="#f2fbf8">{e(title)}</text>
<text x="28" y="82" font-size="13" fill="#8ba39b">{e(message)}</text>
</svg>'''


def markdown_links(names, repo_map):
    links = []
    for name in names:
        repo = repo_map.get(name)
        if repo:
            label = CONFIG.get("project_titles", {}).get(name, name)
            links.append(f"[{label}]({repo['url']})")
    return " · ".join(links) if links else "_No matching public repositories were found._"


def build_readme(profile, contributions, featured_names, selected_names):
    links = CONFIG["links"]
    repo_map = {repo["name"]: repo for repo in profile["repos"]}
    recent = [repo for repo in profile["repos"] if not repo.get("fork")][:3]
    recent_lines = []
    for repo in recent:
        description = repo.get("description") or "No public description has been set."
        pushed = repo.get("pushed_at") or "date unavailable"
        recent_lines.append(f"- [{repo['name']}]({repo['url']}) — {description} *(pushed {pushed[:10]})*")
    recent_md = "\n".join(recent_lines) if recent_lines else "- No recent public repositories were returned by the API."
    if contributions and contributions.get("stale"):
        activity_note = f"Showing the last successfully retrieved public calendar (last verified {contributions.get('fetched_at', '')[:10]}); the latest refresh could not retrieve a newer copy."
    elif contributions:
        activity_note = "The calendar is sourced from GitHub's public contribution calendar."
    else:
        activity_note = "The contribution calendar was unavailable during the last refresh; no contribution total is shown."
    generated = profile.get("generated_at", "")
    loc = f" · {profile['location']}" if profile.get("location") else ""
    ascii_block = '<img align="right" src="./rajsv-ascii.svg" width="240" alt="ASCII portrait of Rajsv Mahendra">' if os.path.exists(os.path.join(ROOT, "rajsv-ascii.svg")) else ""
    readme = f'''<!-- Generated automatically by scripts/build_assets.py. Edit profile.config.json to change profile links and featured repositories. -->
<div align="center">
  <img src="./assets/hero.svg" width="100%" alt="Rajsv Mahendra GitHub profile hero">
  <p>
    <a href="{e(links['portfolio'])}">Portfolio</a> ·
    <a href="{e(links['linkedin'])}">LinkedIn</a> ·
    <a href="mailto:{e(links['email'])}">Email</a> ·
    <a href="{e(links['resume'])}">Resume</a> ·
    <a href="https://github.com/{e(profile['login'])}?tab=repositories">All repositories</a>
  </p>
</div>

---

## Building in public

{ascii_block}

I’m a Computer Science undergraduate at **Lovely Professional University**{loc}. I build project-led work across **AI and machine learning, data analytics, full-stack development, and Android**. This profile is generated from my public GitHub repositories; repository metrics and language distribution are refreshed automatically.

<br clear="all">

## What I’m building

<img src="./assets/highlights.svg" width="100%" alt="Latest repository and profile highlights">

<details>
<summary>Recently pushed repositories</summary>

{recent_md}
</details>

## Featured work

<img src="./assets/featured.svg" width="100%" alt="Featured project dashboard">

{markdown_links(featured_names, repo_map)}

## Selected projects

<img src="./assets/selected.svg" width="100%" alt="Selected project cards">

{markdown_links(selected_names, repo_map)}

## GitHub profile signal

<img src="./assets/signal.svg" width="100%" alt="Live GitHub profile statistics">

## Repository language distribution

<img src="./assets/stack.svg" width="100%" alt="Language byte distribution across public non-fork repositories">

<sub>Percentages are calculated from GitHub's language-byte API across public non-fork repositories. They describe repository composition, not personal skill proficiency.</sub>

## Contribution activity

<img src="./assets/activity.svg" width="100%" alt="GitHub contribution activity calendar">

<sub>{e(activity_note)}</sub>

---

<div align="center">
  <h2>Let’s build something</h2>
  <p>Open to thoughtful collaboration, ambitious products, and useful open-source work.</p>
  <p>
    <a href="{e(links['portfolio'])}">Portfolio</a> ·
    <a href="{e(links['linkedin'])}">LinkedIn</a> ·
    <a href="mailto:{e(links['email'])}">Email</a> ·
    <a href="{e(links['resume'])}">Resume</a>
  </p>
  <sub>Generated from public GitHub data · Last data refresh: {e(generated)}</sub>
</div>
'''
    (Path(ROOT) / "README.md").write_text(readme, encoding="utf-8")


FEATURED = CONFIG["featured"]
SELECTED = CONFIG["selected"]


def main():
    data = load_data()
    profile = data.get("profile") or {}
    contributions = data.get("contributions")
    if profile.get("login", "").lower() != CONFIG["username"].lower():
        raise SystemExit("profile.json does not match profile.config.json username; run scripts/fetch_github.py")
    repos = profile.get("repos") or []
    if not repos:
        raise SystemExit("No public repositories in data/profile.json; refusing to generate an empty dashboard")

    latest = max([repo for repo in repos if not repo.get("fork")] or repos, key=lambda repo: repo.get("pushed_at") or "")
    profile["active_days"] = contributions.get("active_days") if contributions else None
    profile["contributions_total"] = contributions.get("total") if contributions else None

    os.makedirs(ASSETS, exist_ok=True)
    avatar = load_avatar(profile.get("avatar_url"))

    with open(os.path.join(ASSETS, "hero.svg"), "w", encoding="utf-8") as fh:
        fh.write(render_hero(profile, avatar))
    with open(os.path.join(ASSETS, "highlights.svg"), "w", encoding="utf-8") as fh:
        fh.write(render_highlights(profile, latest, contributions))
    with open(os.path.join(ASSETS, "signal.svg"), "w", encoding="utf-8") as fh:
        fh.write(render_signal(profile, contributions))
    with open(os.path.join(ASSETS, "stack.svg"), "w", encoding="utf-8") as fh:
        fh.write(render_stack(profile))

    repo_names = {repo["name"] for repo in repos}
    featured = [name for name in FEATURED if name in repo_names][:4]
    selected = [name for name in SELECTED if name in repo_names and name not in featured][:6]
    missing = [name for name in FEATURED + SELECTED if name not in repo_names]
    for name in missing:
        print(f"[info] configured repository not found or not public: {name}")

    with open(os.path.join(ASSETS, "featured.svg"), "w", encoding="utf-8") as fh:
        fh.write(render_featured(profile, featured))
    with open(os.path.join(ASSETS, "selected.svg"), "w", encoding="utf-8") as fh:
        fh.write(render_selected(profile, selected))

    if contributions and contributions.get("days"):
        subprocess.check_call([sys.executable, os.path.join(HERE, "render_heatmap.py")])
    else:
        activity = render_unavailable("Contribution activity", "GitHub's public contribution calendar could not be verified on this refresh.", 900, 190)
        with open(os.path.join(ASSETS, "activity.svg"), "w", encoding="utf-8") as fh:
            fh.write(activity)

    build_readme(profile, contributions, featured, selected)
    print(f"Built dashboard: {profile['public_repos']} public repositories, {profile['total_stars']} stars, {profile['followers']} followers")
    print(f"Featured: {', '.join(featured) if featured else 'none matched'}")
    print(f"Selected: {', '.join(selected) if selected else 'none matched'}")


if __name__ == "__main__":
    main()
