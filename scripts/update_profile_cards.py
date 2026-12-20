"""Generate profile cards from GitHub calendar counts and public metadata."""
import json
import os
import subprocess
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def graphql(query, **variables):
    command = ["gh", "api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        command += ["-f", f"{key}={value}"]
    result = subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8")
    data = json.loads(result.stdout)
    if data.get("errors"):
        raise RuntimeError(data["errors"])
    return data["data"]["user"]


def streaks(counts, today):
    """Require consecutive calendar dates; allow an unfinished current day."""
    active = sorted(date.fromisoformat(day) for day, count in counts.items() if count and day <= today.isoformat())
    longest = (0, None, None)
    start = previous = None
    length = 0
    for day in active:
        if previous is None or day != previous + timedelta(days=1):
            start, length = day, 0
        length += 1
        if length > longest[0]:
            longest = (length, start, day)
        previous = day
    end = today if counts.get(today.isoformat(), 0) else today - timedelta(days=1)
    current = 0
    cursor = end
    while counts.get(cursor.isoformat(), 0):
        current += 1
        cursor -= timedelta(days=1)
    return (current, cursor + timedelta(days=1) if current else None, end if current else None), longest


def frame(title, description, body, stamp):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="600" height="300" viewBox="0 0 600 300" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>
<rect x="1" y="1" width="598" height="298" rx="16" fill="#0B1020" stroke="#29496b"/>
<g font-family="Segoe UI,Arial,sans-serif"><text x="28" y="38" fill="#58a6ff" font-size="21" font-weight="700">{escape(title)}</text>
{body}
<path d="M28 255H572" stroke="#29496b"/><text x="28" y="280" fill="#9AABC7" font-size="12">Updated {stamp} · GitHub data</text></g></svg>\n'''


def date_range(streak):
    if not streak[0]:
        return "No active streak"
    return f"{streak[1]:%d %b %Y} – {streak[2]:%d %b %Y}"


def render_cards(counts, calendar, user, stars, now):
    stamp = now.strftime("%d %b %Y %H:%M UTC")
    current, longest = streaks(counts, now.date())
    total = sum(counts.values())
    body = '<text x="28" y="64" fill="#9AABC7" font-size="13">Contribution calendar · full account history</text>'
    for x, label, value, detail in [(28, "Total contributions", total, "Since account creation"), (324, "Current streak", current[0], date_range(current))]:
        body += f'<text x="{x}" y="108" fill="#C7D5EE" font-size="16">{label}</text><text x="{x}" y="156" fill="#79b8ff" font-size="40" font-weight="700">{value:,}</text><text x="{x}" y="182" fill="#9AABC7" font-size="12">{escape(detail)}</text>'
    body += f'<text x="28" y="226" fill="#C7D5EE" font-size="15">Longest streak: {longest[0]} days</text><text x="324" y="226" fill="#9AABC7" font-size="12">{escape(date_range(longest))}</text>'
    streak_svg = frame("Contribution streak", f"{current[0]} day current streak; {longest[0]} day longest streak; {total} contributions since account creation.", body, stamp)
    days = [d for w in calendar["weeks"] for d in w["contributionDays"]]
    active_days = sum(d["contributionCount"] > 0 for d in days)
    body = '<text x="28" y="64" fill="#9AABC7" font-size="13">Activity: last 12 months · public repository totals</text>'
    rows = [("Contributions · last 12 months", calendar["totalContributions"]), ("Active days · last 12 months", active_days), ("Public repositories · owned", user["repositories"]["totalCount"]), ("Stars · public owned repositories", stars), ("Followers", user["followers"]["totalCount"])]
    for i, (label, value) in enumerate(rows):
        y = 99 + i * 32
        body += f'<text x="28" y="{y}" fill="#C7D5EE" font-size="16">{escape(label)}</text><text x="570" y="{y}" fill="#79b8ff" font-size="19" font-weight="700" text-anchor="end">{value:,}</text>'
    stats_svg = frame("GitHub activity statistics", "; ".join(f"{label}: {value}" for label, value in rows), body, stamp)
    return streak_svg, stats_svg, {"updated_at": now.isoformat(), "current_streak": current[0], "longest_streak": longest[0], "all_time_contributions": total, "last_12_months_contributions": calendar["totalContributions"], "active_days": active_days, "public_repositories": user["repositories"]["totalCount"], "public_repository_stars": stars, "followers": user["followers"]["totalCount"], "today": counts.get(now.date().isoformat(), 0), "yesterday": counts.get((now.date() - timedelta(days=1)).isoformat(), 0)}


def main():
    owner = os.environ.get("PROFILE_OWNER", "Mohamxd777")
    now = datetime.now(timezone.utc)
    user = graphql('''query($login:String!){user(login:$login){createdAt followers{totalCount}
    repositories(first:100,privacy:PUBLIC,ownerAffiliations:OWNER){totalCount nodes{stargazerCount} pageInfo{hasNextPage endCursor}}
    contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}''', login=owner)
    stars = sum(r["stargazerCount"] for r in user["repositories"]["nodes"])
    page = user["repositories"]["pageInfo"]
    while page["hasNextPage"]:
        more = graphql('''query($login:String!,$cursor:String!){user(login:$login){repositories(first:100,after:$cursor,privacy:PUBLIC,ownerAffiliations:OWNER){nodes{stargazerCount} pageInfo{hasNextPage endCursor}}}}''', login=owner, cursor=page["endCursor"])["repositories"]
        stars += sum(r["stargazerCount"] for r in more["nodes"])
        page = more["pageInfo"]
    counts = {}
    for year in range(int(user["createdAt"][:4]), now.year + 1):
        end = min(now, datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc))
        history = graphql('''query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}''', login=owner, **{"from": f"{year}-01-01T00:00:00Z", "to": end.strftime("%Y-%m-%dT%H:%M:%SZ")})
        for week in history["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                counts[day["date"]] = day["contributionCount"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    streak, stats, summary = render_cards(counts, calendar, user, stars, now)
    for name, content in [("streak.svg", streak), ("statistics.svg", stats), ("profile-statistics.json", json.dumps(summary, indent=2) + "\n")]:
        (ROOT / "assets" / name).write_text(content, encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
