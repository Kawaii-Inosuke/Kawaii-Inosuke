#!/usr/bin/env python3
"""Generate the animated isometric "Contribution City" SVG from live GitHub data.

Usage
  GITHUB_TOKEN=... python scripts/generate_city.py --user Kawaii-Inosuke
  python scripts/generate_city.py --user Kawaii-Inosuke --input calendar.json   # offline test

The calendar JSON is the `contributionCalendar` object from GitHub's GraphQL API.
"""
import argparse, json, math, os, sys, urllib.request
from datetime import datetime, timezone

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
  }
}"""

def fetch_calendar(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "contribution-city"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data or not data.get("data", {}).get("user"):
        sys.exit(f"GitHub API error: {data.get('errors') or 'user not found'}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]

# ---- geometry (matches the original hand-tuned city) -------------------------
OX, OY = 340.0, 104.0        # centre of the first tile (week 0, Sunday)
DX, DY = 9.0, 4.6            # one step along either axis
HW, HH = 7.4, 3.8            # half width / half height of a tile diamond
H_MIN, H_MAX = 12.8, 51.9    # tower height range
TALL = 48.0                  # towers at least this tall get the beacon glow

def f(v): return f"{v:.1f}"
def pts(*p): return " ".join(f"{f(x)},{f(y)}" for x, y in p)

def height(count, peak):
    if peak <= 1: return H_MIN
    return H_MIN + (H_MAX - H_MIN) * (math.sqrt(count) - 1) / (math.sqrt(peak) - 1)

TILE = ('<polygon points="{p}" fill="#0f3836" fill-opacity="0.72" '
        'stroke="#14534e" stroke-opacity="0.6" stroke-width="0.6"/>')
DUR = 'dur="4s" repeatCount="indefinite" calcMode="spline" keyTimes="0;0.22;0.70;0.88;1" ' \
      'keySplines="0.16 1 0.3 1; 0 0 1 1; 0.7 0 0.84 0; 0 0 1 1"'

def poly(rest, grown, fill, begin):
    vals = ";".join([pts(*rest), pts(*grown), pts(*grown), pts(*rest), pts(*rest)])
    return (f'<polygon points="{pts(*rest)}" fill="{fill}"><animate attributeName="points" '
            f'values="{vals}" begin="{begin:.2f}s" {DUR}/></polygon>')

def tower(cx, cy, h, w, d):
    bright = h >= 30
    left, right, top = ("#14b8a6", "#0d9488", "#5eead4") if bright else ("#0f766e", "#115e59", "#2dd4bf")
    cls = "tall-tower" if h >= TALL else "tower"
    delay, begin = 0.03 * d + 0.05 * w, 0.01 * d + 0.018 * w
    L = lambda dy: [(cx - HW, cy - dy), (cx, cy + HH - dy), (cx, cy + HH), (cx - HW, cy)]
    R = lambda dy: [(cx, cy + HH - dy), (cx + HW, cy - dy), (cx + HW, cy), (cx, cy + HH)]
    T = lambda dy: [(cx, cy - HH - dy), (cx + HW, cy - dy), (cx, cy + HH - dy), (cx - HW, cy - dy)]
    # collapsed left/right faces have zero height (all points on the ground edge)
    Lr = [(cx - HW, cy), (cx, cy + HH), (cx, cy + HH), (cx - HW, cy)]
    Rr = [(cx, cy + HH), (cx + HW, cy), (cx + HW, cy), (cx, cy + HH)]
    return (f'<g class="{cls}" style="animation-delay:{delay:.2f}s">'
            + poly(Lr, L(h), left, begin) + poly(Rr, R(h), right, begin) + poly(T(0), T(h), top, begin)
            + '</g>')

def render(cal, user):
    cells = []
    for w, week in enumerate(cal["weeks"]):
        for day in week["contributionDays"]:
            cells.append((w, day["weekday"], day["contributionCount"], day["date"]))
    counts = [c for *_, c, _ in cells]
    peak = max(counts + [0])
    total = cal["totalContributions"]
    active = sum(1 for c in counts if c > 0)
    first, last = cells[0][3], cells[-1][3]

    body = []
    for w, d, c, _ in sorted(cells, key=lambda t: (t[0] + t[1], t[0])):   # back to front
        cx, cy = OX + DX * w - DX * d, OY + DY * w + DY * d
        if c <= 0:
            body.append(TILE.format(p=pts((cx, cy - HH), (cx + HW, cy), (cx, cy + HH), (cx - HW, cy))))
        else:
            body.append(tower(cx, cy, height(c, peak), w, d))

    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="418" viewBox="0 0 900 418" fill="none">
  <defs>
    <linearGradient id="bgCity" x1="0" y1="0" x2="900" y2="418" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#041919"/>
      <stop offset="55%" stop-color="#082829"/>
      <stop offset="100%" stop-color="#051c21"/>
    </linearGradient>
    <radialGradient id="cityGlow" cx="610" cy="245" r="260" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#2dd4bf" stop-opacity="0.2">
        <animate attributeName="stop-opacity" values="0.12;0.26;0.12" dur="3.2s" repeatCount="indefinite"/>
      </stop>
      <stop offset="100%" stop-color="#041919" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    .sans {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
    .tower {{ animation: cityWave 2.6s ease-in-out infinite; }}
    .tall-tower {{ animation: cityWave 2.6s ease-in-out infinite, beaconGlow 1.8s ease-in-out infinite; }}
    @keyframes cityWave {{ 0%, 100% {{ opacity: 0.82; }} 35% {{ opacity: 1; }} }}
    @keyframes beaconGlow {{ 0%, 100% {{ filter: brightness(1); }} 50% {{ filter: brightness(1.28); }} }}
  </style>

  <rect x="1" y="1" width="898" height="416" rx="14" fill="url(#bgCity)" stroke="#134e4a" stroke-width="1.2"/>
  <circle cx="610" cy="245" r="260" fill="url(#cityGlow)"/>

  <text x="36" y="42" class="mono" font-size="11.5" letter-spacing="2" fill="#5eead4">CONTRIBUTION CITY</text>
  <text x="36" y="92" class="sans" font-size="44" font-weight="800" fill="#f0fdfa">{total:,}</text>
  <text x="36" y="114" class="sans" font-size="14" fill="#99f6e4">contributions in the last year</text>
  <text x="36" y="146" class="mono" font-size="13" fill="#5eead4">{active} active days</text>
  <text x="36" y="168" class="mono" font-size="13" fill="#5eead4">Busiest day: {peak}</text>

  <g>{"".join(body)}</g>

  <text x="36" y="374" class="mono" font-size="11.5" fill="#5eead4">@{user}</text>
  <text x="36" y="392" class="mono" font-size="10.5" fill="#2dd4bf" opacity="0.75">3D view: isometric contribution skyline</text>
  <text x="864" y="400" class="mono" font-size="10" text-anchor="end" fill="#2dd4bf" opacity="0.55">live · {first} → {last} · synced {updated}</text>
</svg>
'''

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GH_USER", "Kawaii-Inosuke"))
    ap.add_argument("--input", help="offline calendar JSON (skips the API)")
    ap.add_argument("--out", default="assets/contribution-city.svg")
    a = ap.parse_args()
    if a.input:
        cal = json.load(open(a.input))
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token: sys.exit("Set GITHUB_TOKEN (or use --input)")
        cal = fetch_calendar(a.user, token)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", newline="\n") as fh: fh.write(render(cal, a.user))
    print(f"wrote {a.out}: {cal['totalContributions']} contributions")

if __name__ == "__main__":
    main()
