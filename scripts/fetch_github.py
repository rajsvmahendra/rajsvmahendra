#!/usr/bin/env python3
"""Fetch verified public GitHub profile data for README generation.

The script writes its JSON files only after the core REST requests succeed.
If a request fails, the previous snapshot is left untouched. Contribution data
is scraped from the public contribution calendar; if that endpoint is
unavailable, a recent previously verified calendar (<= 7 days old) is kept.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "profile.config.json").read_text(encoding="utf-8"))
USERNAME = os.environ.get("GH_PROFILE_USER", CONFIG["username"])
DATA_DIR = ROOT / "data"
PROFILE_FILE = DATA_DIR / "profile.json"
CONTRIBUTIONS_FILE = DATA_DIR / "contributions.json"
API = "https://api.github.com"


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def request_json(url: str, token: str | None = None):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "rajsvmahendra-profile-readme/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


def load_previous_profile() -> dict:
    if not PROFILE_FILE.exists():
        return {}
    try:
        return json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def load_recent_contributions() -> dict | None:
    if not CONTRIBUTIONS_FILE.exists():
        return None
    try:
        old = json.loads(CONTRIBUTIONS_FILE.read_text(encoding="utf-8"))
        if old.get("username", "").lower() != USERNAME.lower() or not old.get("days"):
            return None
        fetched = old.get("fetched_at")
        if not fetched:
            return None
        stamp = dt.datetime.fromisoformat(fetched.replace("Z", "+00:00"))
        if utc_now() - stamp > dt.timedelta(days=7):
            return None
        old["stale"] = True
        return old
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def fetch_all_repositories(token: str | None) -> list[dict]:
    all_repos: list[dict] = []
    page = 1
    while True:
        url = f"{API}/users/{USERNAME}/repos?type=owner&per_page=100&page={page}&sort=pushed"
        batch = request_json(url, token)
        if not isinstance(batch, list):
            raise RuntimeError("GitHub returned an unexpected repository response")
        all_repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    if not all_repos:
        raise RuntimeError("GitHub returned no repositories; refusing to replace the last valid snapshot")
    return all_repos


def get_language_data(repo: dict, token: str | None, old_repo: dict | None) -> dict[str, int]:
    # GitHub language bytes only need refreshing when the repository has changed.
    if old_repo and old_repo.get("pushed_at") == repo.get("pushed_at") and isinstance(old_repo.get("languages"), dict):
        return {str(k): int(v) for k, v in old_repo["languages"].items() if isinstance(v, (int, float))}
    data = request_json(repo["languages_url"], token)
    if not isinstance(data, dict):
        raise RuntimeError(f"Invalid language response for {repo['name']}")
    return {str(k): int(v) for k, v in data.items() if isinstance(v, (int, float)) and v >= 0}


def compute_streaks(days: list[dict]) -> tuple[int, int]:
    longest = run = 0
    for day in days:
        if day["count"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    current = 0
    idx = len(days) - 1
    today = dt.date.today().isoformat()
    if idx >= 0 and days[idx]["date"] == today and days[idx]["count"] == 0:
        idx -= 1  # today is incomplete; do not break yesterday's streak
    while idx >= 0 and days[idx]["count"] > 0:
        current += 1
        idx -= 1
    return current, longest


def fetch_contributions() -> dict | None:
    url = f"https://github.com/users/{USERNAME}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 profile-readme-bot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            html_doc = response.read().decode("utf-8", errors="replace")
        soup = BeautifulSoup(html_doc, "html.parser")
        cells = soup.select("td.ContributionCalendar-day")
        days: list[dict] = []
        for cell in cells:
            date = cell.get("data-date")
            if not date:
                continue
            tooltip_id = cell.get("id")
            tooltip = soup.find("tool-tip", attrs={"for": tooltip_id}) if tooltip_id else None
            tooltip_text = tooltip.get_text(" ", strip=True) if tooltip else ""
            if re.search(r"no contributions", tooltip_text, re.I):
                count = 0
            else:
                match = re.search(r"(\d[\d,]*)\s+contributions?", tooltip_text, re.I)
                if not match:
                    # No count text means markup has changed; do not guess from color levels.
                    raise RuntimeError("Could not parse a contribution count from GitHub's calendar markup")
                count = int(match.group(1).replace(",", ""))
            days.append({"date": date, "count": count})

        days.sort(key=lambda item: item["date"])
        if not 350 <= len(days) <= 380:
            raise RuntimeError(f"Unexpected contribution calendar length: {len(days)} days")

        total = sum(item["count"] for item in days)
        active_days = sum(1 for item in days if item["count"] > 0)
        best = max(days, key=lambda item: item["count"])
        current_streak, longest_streak = compute_streaks(days)
        return {
            "username": USERNAME,
            "fetched_at": utc_now().isoformat(timespec="seconds").replace("+00:00", "Z"),
            "range": {"start": days[0]["date"], "end": days[-1]["date"]},
            "total": total,
            "active_days": active_days,
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "best_day": {"date": best["date"], "count": best["count"]},
            "days": days,
        }
    except Exception as exc:
        print(f"[warn] contribution calendar unavailable: {exc}", file=sys.stderr)
        return load_recent_contributions()


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    previous = load_previous_profile()
    previous_repos = {
        repo.get("name", ""): repo
        for repo in (previous.get("profile", {}).get("repos", []) if previous else [])
    }

    print(f"Fetching public GitHub data for @{USERNAME}")
    user = request_json(f"{API}/users/{USERNAME}", token)
    if user.get("login", "").lower() != USERNAME.lower():
        raise RuntimeError("GitHub profile login did not match the configured username")

    raw_repos = [repo for repo in fetch_all_repositories(token) if not repo.get("private", False)]
    if not raw_repos:
        raise RuntimeError("No public repositories were returned; refusing to replace the last valid snapshot")
    repos: list[dict] = []
    language_totals: dict[str, int] = {}

    for raw in raw_repos:
        is_fork = bool(raw.get("fork"))
        langs = {} if is_fork else get_language_data(raw, token, previous_repos.get(raw["name"]))
        total_bytes = sum(langs.values())
        language_shares = {
            language: round(byte_count * 100 / total_bytes, 1)
            for language, byte_count in langs.items()
        } if total_bytes else {}
        primary_language = raw.get("language")
        if not primary_language and langs:
            primary_language = max(langs, key=langs.get)

        if not is_fork:
            for language, byte_count in langs.items():
                language_totals[language] = language_totals.get(language, 0) + byte_count

        repos.append({
            "name": raw["name"],
            "full_name": raw["full_name"],
            "description": raw.get("description"),
            "url": raw["html_url"],
            "homepage": raw.get("homepage") or None,
            "primary_language": primary_language,
            "languages": langs,
            "language_shares": language_shares,
            "stars": int(raw.get("stargazers_count", 0)),
            "forks": int(raw.get("forks_count", 0)),
            "open_issues": int(raw.get("open_issues_count", 0)),
            "pushed_at": raw.get("pushed_at"),
            "updated_at": raw.get("updated_at"),
            "created_at": raw.get("created_at"),
            "fork": is_fork,
        })

    total_language_bytes = sum(language_totals.values())
    language_distribution = {
        language: {
            "bytes": byte_count,
            "share": round(byte_count * 100 / total_language_bytes, 2),
        }
        for language, byte_count in sorted(language_totals.items(), key=lambda item: item[1], reverse=True)
    } if total_language_bytes else {}

    # Count stars received on owned repositories, excluding forks.
    total_stars = sum(repo["stars"] for repo in repos if not repo["fork"])
    total_forks = sum(repo["forks"] for repo in repos)
    contributions = fetch_contributions()

    profile = {
        "login": user["login"],
        "name": user.get("name") or CONFIG["name"],
        "bio": user.get("bio") or "",
        "location": user.get("location") or "",
        "avatar_url": user.get("avatar_url"),
        "html_url": user.get("html_url"),
        "public_repos": int(user.get("public_repos", len(repos))),
        "followers": int(user.get("followers", 0)),
        "following": int(user.get("following", 0)),
        "total_stars": total_stars,
        "total_forks": total_forks,
        "language_distribution": language_distribution,
        "repos": sorted(repos, key=lambda item: item.get("pushed_at") or "", reverse=True),
        "generated_at": utc_now().isoformat(timespec="seconds").replace("+00:00", "Z"),
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp_profile = PROFILE_FILE.with_suffix(".json.tmp")
    temp_contrib = CONTRIBUTIONS_FILE.with_suffix(".json.tmp")
    temp_profile.write_text(json.dumps({"profile": profile, "contributions": contributions}, indent=2), encoding="utf-8")
    if contributions:
        temp_contrib.write_text(json.dumps(contributions, indent=2), encoding="utf-8")
    temp_profile.replace(PROFILE_FILE)
    if contributions:
        temp_contrib.replace(CONTRIBUTIONS_FILE)
    elif CONTRIBUTIONS_FILE.exists():
        # A stale or unverifiable contribution snapshot must not be presented as live.
        CONTRIBUTIONS_FILE.unlink()

    print(f"Updated @{USERNAME}: {profile['public_repos']} public repositories, {total_stars} stars, {profile['followers']} followers")
    print(f"Languages measured across {sum(1 for repo in repos if not repo['fork'] and repo['languages'])} non-fork repositories")
    print(f"Contribution calendar: {contributions['total']} last-year contributions" if contributions else "Contribution calendar: unavailable (not fabricated)")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"[error] Profile refresh failed; previous snapshot was preserved: {error}", file=sys.stderr)
        sys.exit(1)
