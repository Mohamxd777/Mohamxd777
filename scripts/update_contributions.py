"""Rebuild the animated calendar from GitHub's contribution calendar (stdlib only)."""
import json
import os
import subprocess
from datetime import datetime, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLORS = ["#172942", "#1D4775", "#246DB5", "#3899EA", "#79B8FF"]
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]


def render(calendar, now):
    weeks = calendar["weeks"]
    days = [day for week in weeks for day in week["contributionDays"]]
    if not days or len(weeks) > 54:
        raise ValueError("GitHub returned an invalid contribution calendar")
    total = calendar["totalContributions"]
    stamp = now.strftime("%d %b %Y %H:%M UTC")
    parts = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="340" viewBox="0 0 1200 340" role="img" aria-labelledby="title desc">
<title id="title">{total} GitHub contributions — updated {stamp}</title>
<desc id="desc">Daily GitHub contribution calendar from {days[0]['date']} through {days[-1]['date']}. Blue intensity represents contribution level. Updated automatically daily.</desc>
<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#080e20"/><stop offset="1" stop-color="#102642"/></linearGradient><linearGradient id="scan"><stop stop-color="#58a6ff" stop-opacity="0"/><stop offset="1" stop-color="#79b8ff" stop-opacity=".4"/></linearGradient><clipPath id="cells"><rect x="84" y="129" width="1060" height="138"/></clipPath><style>.sweep{{animation:scan 8s linear infinite}}@keyframes scan{{from{{transform:translateX(-140px)}}to{{transform:translateX(1080px)}}}}@media(prefers-reduced-motion:reduce){{.sweep{{animation:none;opacity:0}}}}</style></defs>
<rect width="1200" height="340" rx="20" fill="url(#bg)"/><rect x="1" y="1" width="1198" height="338" rx="19" fill="none" stroke="#29496B"/>
<g font-family="Segoe UI,Arial,sans-serif"><text x="40" y="40" font-size="14" letter-spacing="2.5" fill="#58a6ff">CONTRIBUTION SIGNAL / LAST YEAR</text><text x="40" y="79" font-size="32" font-weight="700" fill="#eef4ff">{total:,} contributions</text><text x="40" y="313" font-size="15" fill="#a9bad5">Updated {stamp} · Refreshed daily from GitHub</text></g>
<g font-family="Segoe UI,Arial,sans-serif" font-size="14" fill="#a9bad5"><text x="40" y="162">Mon</text><text x="40" y="202">Wed</text><text x="40" y="242">Fri</text></g>''']
    previous_month = None
    step = min(20, 1056 / len(weeks))
    for column, week in enumerate(weeks):
        for day in week["contributionDays"]:
            date = datetime.strptime(day["date"], "%Y-%m-%d")
            x = 84 + column * step
            y = 130 + day["weekday"] * 20
            fill = COLORS[LEVELS.index(day["contributionLevel"])]
            label = escape(f"{day['date']}: {day['contributionCount']} contributions")
            parts.append(f'<rect x="{x:.2f}" y="{y}" width="16" height="16" rx="2" fill="{fill}"><title>{label}</title></rect>')
            if date.day == 1 and date.month != previous_month and column < len(weeks) - 2:
                parts.append(f'<text x="{x:.2f}" y="117" font-family="Segoe UI,Arial,sans-serif" font-size="14" fill="#a9bad5">{date:%b}</text>')
                previous_month = date.month
    parts.append('<g clip-path="url(#cells)"><g class="sweep"><rect y="129" width="140" height="138" fill="url(#scan)"/><rect x="138" y="129" width="2" height="138" fill="#79b8ff"/></g></g><path d="M40 280H1160" stroke="#29496B"/>')
    for i, color in enumerate(COLORS):
        parts.append(f'<rect x="{974 + i * 22}" y="300" width="16" height="16" rx="2" fill="{color}"/>')
    parts.append('<g font-family="Segoe UI,Arial,sans-serif" font-size="14" fill="#a9bad5"><text x="935" y="313">Less</text><text x="1092" y="313">More</text></g></svg>')
    return "\n".join(parts) + "\n"


def main():
    owner = os.environ.get("PROFILE_OWNER", "Mohamxd777")
    query = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
    totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}
    }}}}"""
    result = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}", "-f", f"login={owner}"],
                            check=True, capture_output=True, text=True, encoding="utf-8")
    data = json.loads(result.stdout)
    if data.get("errors"):
        raise RuntimeError(data["errors"])
    calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    target = ROOT / "assets/contribution-animated.svg"
    target.write_text(render(calendar, datetime.now(timezone.utc)), encoding="utf-8")
    print(f"Updated {target.name}: {calendar['totalContributions']} contributions")


if __name__ == "__main__":
    main()
