"""Generate animated terminal SVGs for the GitHub profile README (GitHub dark palette).

Run:  python make_terminal.py   -> chawannua-terminal.svg
Live stats come from the GitHub GraphQL API. Token: $GITHUB_TOKEN / $GH_TOKEN, else `gh auth token`.
A daily GitHub Action re-runs this so the numbers stay current.
"""
import datetime as dt
import json
import os
import subprocess
import urllib.request
from html import escape

USER = "chawannua"

W, LINE_H, TOP = 900, 24, 70
CHAR_W = 8.6          # approx monospace advance at 14px
TYPE_SPEED = 0.035    # seconds per typed char
PAUSE_CMD = 0.35      # pause after a command is typed
PAUSE_OUT = 0.12      # gap between output lines

C = dict(bg="#0d1117", bar="#161b22", border="#30363d", fg="#c9d1d9", dim="#7d8590", green="#39d353",
         cyan="#58a6ff", blue="#58a6ff", yellow="#ffbd2e", red="#f85149", purple="#f85149",
         tl_red="#ff5f56", tl_yellow="#ffbd2e", tl_green="#27c93f")

# (kind, content): kind "cmd" -> typed command string, "out" -> [(text, color)], "prompt" -> blinking cursor
PROFILE = [
    ("cmd", "whoami"),
    ("out", [("chawanuea", "cyan"), ("  ·  computer engineering @ KMITL  ·  bangkok, TH", "fg")]),
    ("cmd", "cat focus.txt"),
    ("out", [("systems", "blue"), ("  ·  ", "dim"), ("iot & embedded", "green"), ("  ·  ", "dim"), ("cybersecurity & osint", "red")]),
    ("cmd", "ls ./honors"),
    ("out", [("[gold] ", "yellow"), ("IYIA 2023   ", "fg"), ("linebot-thermoguard     ", "cyan"), ("heat-index alerts via LINE", "dim")]),
    ("out", [("[gold] ", "yellow"), ("IYIA 2022   ", "fg"), ("smart-iot-calamity      ", "cyan"), ("disaster early-warning · lora", "dim")]),
    ("out", [("[ctf]  ", "red"), ("Youth Cyber Bootcamp 2025  ", "fg"), ("onsite finalist #23", "purple")]),
    ("out", [("[ml]   ", "cyan"), ("aihack Thailand 2026       ", "fg"), ("credit-default prediction · lead author", "dim")]),
    ("cmd", "ls ./projects --pinned"),
    ("out", [("air-defense-radar-sim          ", "cyan"), ("python · pygame", "dim")]),
    ("out", [("cubesat-ground-station         ", "cyan"), ("python · lora · balloon flight", "dim")]),
    ("out", [("packet-tracer-discord-presence ", "cyan"), ("python", "dim")]),
    ("prompt", ""),
]

# Lab scenario (fictional, reserved .example domain + lab IPs): OSINT -> network -> forensics -> IoT -> report.
REDTEAM = [
    ("cmd", "cd ~/lab && ls"),
    ("out", [("osint/  network/  forensics/  iot/  reports/", "blue")]),
    ("cmd", "subfinder -d corp.example -silent | httpx -sc -silent"),
    ("out", [("https://www.corp.example ", "fg"), ("[200]", "green")]),
    ("out", [("https://vpn.corp.example ", "fg"), ("[302]", "yellow")]),
    ("out", [("https://dev.corp.example ", "fg"), ("[403]", "red"), ("   ← staging exposed", "red")]),
    ("cmd", "theHarvester -d corp.example -b crtsh,duckduckgo"),
    ("out", [("[*] hosts found: ", "dim"), ("14", "cyan"), ("   [*] emails found: ", "dim"), ("6", "cyan"),
             ("   ← phishing surface", "yellow")]),
    ("cmd", "nmap -sV -T4 --top-ports 100 10.10.10.0/28"),
    ("out", [("10.10.10.5    ", "cyan"), ("22/ssh  445/smb   ", "fg"), ("← smbv1 enabled", "red")]),
    ("out", [("10.10.10.42   ", "cyan"), ("80/http  1883/mqtt ", "fg"), ("← iot broker", "yellow")]),
    ("cmd", "tshark -r capture.pcap -Y dns -T fields -e dns.qry.name | sort | uniq -c | sort -rn"),
    ("out", [("    288 upd4te-cdn.example   ", "fg"), ("← beacon every 60s", "red")]),
    ("out", [("     41 corp.example", "dim")]),
    ("cmd", "mosquitto_sub -h 10.10.10.42 -t '#' -v -C 1"),
    ("out", [("sensors/seismic/pga  ", "cyan"), ("0.02", "fg"), ("   ← no auth required", "red")]),
    ("out", [("[high] ", "red"), ("dns beaconing · smbv1 · anonymous mqtt · exposed staging", "fg")]),
    ("cmd", "git commit -m \"report: osint + network findings for corp.example\""),
    ("out", [("[main 9e1d4b7] report: osint + network findings for corp.example", "dim")]),
    ("prompt", ""),
]


QUERY = """
query($login: String!) {
  user(login: $login) {
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
      }
    }
  }
}"""


def fetch_stats():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        token = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-terminal"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise RuntimeError(data["errors"])
    u = data["data"]["user"]
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    days = [d for d in days if d["date"] <= dt.date.today().isoformat()]
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        longest = max(longest, run)
    current = 0
    # today with no contributions yet does not break the streak
    for i, d in enumerate(reversed(days)):
        if d["contributionCount"]:
            current += 1
        elif i > 0:
            break
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            size, color = langs.get(n, (0, e["node"]["color"]))
            langs[n] = (size + e["size"], e["node"]["color"] or "#7d8590")
    total = sum(v[0] for v in langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1][0])[:4]
    return dict(
        stars=sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        commits=cc["totalCommitContributions"], prs=u["pullRequests"]["totalCount"],
        issues=u["issues"]["totalCount"], contribs=cc["contributionCalendar"]["totalContributions"],
        current=current, longest=longest,
        langs=[(n, v[0] / total * 100, v[1]) for n, v in top],
    )


def stats_lines(s):
    bar_w = 30
    lines = [
        ("cmd", "gh stats --last-year"),
        ("out", [("stars ", "dim"), (f"{s['stars']:,}", "yellow"), ("   commits ", "dim"), (f"{s['commits']:,}", "green"),
                 ("   prs ", "dim"), (f"{s['prs']:,}", "cyan"), ("   issues ", "dim"), (f"{s['issues']:,}", "cyan"),
                 ("   contributions ", "dim"), (f"{s['contribs']:,}", "green")]),
        ("out", [("streak ", "dim"), (f"{s['current']}d", "red"), (" current", "dim"),
                 ("   ", "dim"), (f"{s['longest']}d", "yellow"), (" longest", "dim")]),
        ("cmd", "gh langs --top 4"),
    ]
    for name, pct_, color in s["langs"]:
        filled = max(1, round(pct_ / 100 * bar_w))
        lines.append(("out", [(f"{name:<12}", "fg"), ("█" * filled, color),
                              ("░" * (bar_w - filled), "border"), (f" {pct_:5.1f}%", "dim")]))
    return lines


def build(lines, title, label, out, cycle, rows=None):
    """rows: visible line count; older lines scroll up when the session is longer than that."""
    rows = rows or len(lines)
    H = TOP + LINE_H * rows + 20
    shows = []
    hide_at = cycle - 0.8   # everything fades out before the loop restarts

    def pct(t):
        return f"{min(t / cycle * 100, 100):.2f}%"

    css, body = [], []
    t = 0.6
    for i, (kind, content) in enumerate(lines):
        y = TOP + i * LINE_H
        show = t
        shows.append(show)
        if kind in ("cmd", "prompt"):
            n = len(content)
            type_end = show + n * TYPE_SPEED
            css.append(f"@keyframes l{i}{{0%,{pct(show)}{{opacity:0}}{pct(show + 0.01)},{pct(hide_at)}{{opacity:1}}{pct(hide_at + 0.3)},100%{{opacity:0}}}}")
            css.append(f".l{i}{{animation:l{i} {cycle}s linear infinite}}")
            text = (f'<tspan fill="{C["green"]}">❯ </tspan>'
                    f'<tspan fill="{C["fg"]}">{escape(content)}</tspan>')
            body.append(f'<text class="l{i}" x="28" y="{y}">{text}</text>')
            x0 = 28 + 2 * CHAR_W
            if n:
                # cover rect slides right in steps -> typing effect
                dist = n * CHAR_W + 4
                css.append(
                    f"@keyframes c{i}{{0%,{pct(show)}{{transform:translateX(0);animation-timing-function:steps({n})}}"
                    f"{pct(type_end)},100%{{transform:translateX({dist:.1f}px)}}}}")
                css.append(f".c{i}{{animation:c{i} {cycle}s infinite}}")
                body.append(f'<rect class="c{i}" x="{x0:.1f}" y="{y - 15}" width="{dist + 12:.1f}" height="20" fill="{C["bg"]}"/>')
                # caret that follows the typing then disappears
                css.append(
                    f"@keyframes k{i}{{0%,{pct(show)}{{opacity:0;transform:translateX(0);animation-timing-function:steps({n})}}"
                    f"{pct(show + 0.01)}{{opacity:1;transform:translateX(0);animation-timing-function:steps({n})}}"
                    f"{pct(type_end)}{{opacity:1;transform:translateX({n * CHAR_W:.1f}px)}}"
                    f"{pct(type_end + 0.01)},100%{{opacity:0;transform:translateX({n * CHAR_W:.1f}px)}}}}")
                css.append(f".k{i}{{animation:k{i} {cycle}s infinite}}")
                body.append(f'<rect class="k{i}" x="{x0:.1f}" y="{y - 13}" width="8" height="16" fill="{C["fg"]}"/>')
                t = type_end + PAUSE_CMD
            else:
                # final prompt: blinking cursor
                css.append(".blink{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}")
                body.append(f'<g class="l{i}"><rect class="blink" x="{x0:.1f}" y="{y - 13}" width="8" height="16" fill="{C["fg"]}"/></g>')
        else:
            css.append(f"@keyframes l{i}{{0%,{pct(show)}{{opacity:0}}{pct(show + 0.15)},{pct(hide_at)}{{opacity:1}}{pct(hide_at + 0.3)},100%{{opacity:0}}}}")
            css.append(f".l{i}{{animation:l{i} {cycle}s linear infinite}}")
            spans = "".join(f'<tspan fill="{C.get(c, c)}">{escape(s)}</tspan>' for s, c in content)
            body.append(f'<text class="l{i}" x="28" y="{y}" xml:space="preserve">{spans}</text>')
            t += PAUSE_OUT

    assert t < hide_at - 3, f"{out}: timeline too long ({t:.1f}s)"
    widest = max(len(c) + 2 if k == "cmd" else sum(len(s) for s, _ in c) for k, c in lines if k != "prompt")
    assert 28 + widest * CHAR_W < W - 20, f"{out}: a line is too wide ({widest} chars)"

    scroll_css, feed_open, feed_close = "", "", ""
    if len(lines) > rows:
        # smooth scroll up one line each time a line appears past the last visible row
        frames, off = ["0%{transform:translateY(0)}"], 0
        for i in range(rows, len(lines)):
            frames.append(f"{pct(shows[i])}{{transform:translateY({-off}px)}}")
            off = (i - rows + 1) * LINE_H
            frames.append(f"{pct(shows[i] + 0.15)}{{transform:translateY({-off}px)}}")
        frames.append(f"{pct(hide_at + 0.3)}{{transform:translateY({-off}px)}}")
        frames.append(f"{pct(hide_at + 0.35)},100%{{transform:translateY(0)}}")
        scroll_css = "@keyframes scroll{" + "".join(frames) + "}" + f".scroll{{animation:scroll {cycle}s linear infinite}}"
        feed_open = f'<clipPath id="feed"><rect x="0" y="36" width="{W}" height="{H - 44}"/></clipPath><g clip-path="url(#feed)"><g class="scroll">'
        feed_close = "</g></g>"

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(label)}">
<style>
text{{font-family:'Fira Code','JetBrains Mono','SF Mono',Menlo,Consolas,'Liberation Mono',monospace;font-size:14px;white-space:pre}}
.title{{fill:{C["dim"]};font-size:12px}}
{chr(10).join(css)}
{scroll_css}
</style>
<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="{C["bg"]}" stroke="{C["border"]}"/>
<path d="M10 0h{W - 20}a10 10 0 0 1 10 10v24H0V10A10 10 0 0 1 10 0z" fill="{C["bar"]}"/>
<circle cx="22" cy="17" r="6" fill="{C["tl_red"]}"/><circle cx="42" cy="17" r="6" fill="{C["tl_yellow"]}"/><circle cx="62" cy="17" r="6" fill="{C["tl_green"]}"/>
<text class="title" x="{W / 2}" y="21" text-anchor="middle">{escape(title)}</text>
{feed_open}
{chr(10).join(body)}
{feed_close}
</svg>
'''
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg.encode("ascii", "xmlcharrefreplace").decode())
    print(f"ok  {out}  {W}x{H}  timeline {t:.1f}s / cycle {cycle}s")


SESSION = PROFILE[:-1] + stats_lines(fetch_stats()) + REDTEAM
build(SESSION, "chawannua@kmitl: ~ — zsh", "chawannua terminal: profile, live GitHub stats and an OSINT + network lab session",
      "chawannua-terminal.svg", 34.0, rows=20)
