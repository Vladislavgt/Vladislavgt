#!/usr/bin/env python3
"""Production generator for Vlad Hunt (@Vladislavgt) GitHub profile.

Zero external dependencies (Python 3.10+ stdlib only).
Usage:
  python scripts/generate.py          # rebuild all SVGs & README from data/prs.json
  python scripts/generate.py --sync   # fetch live merged upstream PRs from GitHub API first
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import random
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "prs.json"
ASSETS = ROOT / "assets"
README_PATH = ROOT / "README.md"

USERNAME = "Vladislavgt"
AI_CV_REPOS = {
    "harry0703/MoneyPrinterTurbo",
    "ultralytics/ultralytics",
    "chidiwilliams/buzz",
    "spencermountain/compromise",
    "infiniflow/ragflow",
    "roboflow/supervision",
}

MERGE_ICON = (
    "M5 3.25a.75.75 0 1 1-1.5 0 .75.75 0 0 1 1.5 0Zm0 2.122a2.25 2.25 0 1 0-1.5 0v.878A2.25 2.25 0 0 0 5.75 8.5h1.5"
    "v2.128a2.251 2.251 0 1 0 1.5 0V8.5h1.5a2.25 2.25 0 0 0 2.25-2.25v-.878a2.25 2.25 0 1 0-1.5 0v.878a.75.75 0 0 1"
    "-.75.75h-4.5A.75.75 0 0 1 5 6.25v-.878Zm3.75 7.378a.75.75 0 1 1-1.5 0 .75.75 0 0 1 1.5 0Zm3-8.75a.75.75 0 1 0 0"
    "-1.5.75.75 0 0 0 0 1.5Z"
)

# Concise human-written summaries for the collapsible index table; new PRs fall back to PR title.
CUSTOM_SUMMARIES = {
    ("harry0703/MoneyPrinterTurbo", 2117): "Equivalent JSON durations reuse silent-scene caches.",
    ("sveltejs/svelte", 20176): "Mixed-case media types such as `SCREEN` are recognised.",
    ("ultralytics/ultralytics", 28108): "An infinite depth reading no longer distorts the image's colour scale.",
    ("zxing/zxing", 2247): "A one-calendar-day event keeps its local end time across a clock change.",
    ("nicolargo/glances", 4068): "Processes tied on I/O or CPU time respect the secondary sort order.",
    ("symfony/symfony", 70972): "Pluralisation of *genus* and its compounds in EnglishInflector.",
    ("symfony/symfony", 71067): "Case-insensitive prefix and suffix trimming with lists.",
    ("Automattic/mongoose", 17013): "Applying defaults leaves an explicitly null nested path alone.",
    ("urfave/cli", 2724): "Preserved parser errors and custom exit codes for flag and positional values.",
    ("chidiwilliams/buzz", 1816): "A literal `-->` survives WebVTT export as caption text.",
    ("PHPMailer/PHPMailer", 3468): "Calendar invitations get their method from the actual METHOD property.",
    ("postcss/autoprefixer", 1624): "Required CSS transition prefixes survive next to custom properties.",
    ("spencermountain/compromise", 1479): "Invalid fractions are no longer treated as zero in comparisons.",
    ("dolanmiu/docx", 4153): "Word exports keep print-only HTML content under `not screen`.",
}

SHORT_LANG = {
    "JavaScript": "JS",
    "TypeScript": "TS",
    "Python": "Python",
    "PHP": "PHP",
    "Java": "Java",
    "Go": "Go",
    "Rust": "Rust",
    "C++": "C++",
    "Shell": "Shell",
}


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def fmt_stars(n: int) -> str:
    if n >= 1000:
        return f"{n / 1000:.1f}k"
    return str(n)


def fmt_total_stars(total: int) -> str:
    k = total // 1000
    return f"{k}k+"


def api_get(url: str) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "vladislavgt-profile-generator",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def sync_from_github() -> list[dict] | None:
    """Fetch all merged upstream PRs authored by USERNAME (excluding own repos)."""
    try:
        q = urllib.parse.quote(f"is:pr is:merged author:{USERNAME} -user:{USERNAME}")
        search = api_get(f"https://api.github.com/search/issues?q={q}&per_page=100")
        items = search.get("items", [])
        if not items:
            return None

        repo_cache: dict[str, dict] = {}
        records: list[dict] = []
        for it in items:
            repo_url = it.get("repository_url", "")
            full = "/".join(repo_url.rstrip("/").split("/")[-2:])
            if not full or full.lower().startswith(f"{USERNAME.lower()}/"):
                continue
            if full not in repo_cache:
                repo_cache[full] = api_get(f"https://api.github.com/repos/{full}")
            rm = repo_cache[full]
            records.append({
                "repo": full,
                "name": rm.get("name", full.split("/")[-1]),
                "number": it["number"],
                "title": it.get("title", ""),
                "url": it.get("html_url", ""),
                "closed_at": it.get("closed_at") or "",
                "stars": int(rm.get("stargazers_count", 0)),
                "language": rm.get("language") or "Code",
            })

        records.sort(key=lambda x: (-x["stars"], -x["number"]))
        DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        DATA_PATH.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[sync] updated {len(records)} merged upstream PRs across {len(repo_cache)} repos")
        return records
    except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
        print(f"[sync] warning: GitHub API unavailable ({exc}); keeping cached data/prs.json", file=sys.stderr)
        return None


def load_prs() -> list[dict]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def vh_logo(x: float, y: float, scale: float = 1.0) -> str:
    """Crisp pure-vector VH monogram matching @Vladislavgt's avatar (ivory + diagonal copper cut)."""
    # Coordinate space: 92 x 58
    return f"""
  <g transform="translate({x:.1f} {y:.1f}) scale({scale:.3f})" aria-label="VH monogram">
    <!-- Left V in warm ivory -->
    <polygon points="0,0 13.5,0 26.8,37.8 40.0,0 53.5,0 32.8,56 20.8,56" fill="#f3ebd8"/>
    <!-- H left stem bottom (ivory) + diagonal copper upper cut -->
    <polygon points="49.5,24.5 62.5,18.2 62.5,56 49.5,56" fill="#f3ebd8"/>
    <polygon points="53.5,0 62.5,0 62.5,15.8 49.5,22.1 49.5,11.2" fill="#c97d49"/>
    <line x1="49.5" y1="23.2" x2="62.5" y2="17.0" stroke="#e4a876" stroke-width="1.0" stroke-opacity="0.8"/>
    <!-- H crossbar + right stem (ivory) -->
    <rect x="61.5" y="24.5" width="17.0" height="10.8" fill="#f3ebd8"/>
    <rect x="76.5" y="0" width="13.2" height="56" fill="#f3ebd8"/>
  </g>"""


def build_manifold_geometry(cx: float, cy: float, scale_k: float, nu: int = 34, nv: int = 26):
    au, av = 0.24, -0.14

    def base_z(u: float, v: float) -> float:
        return (
            0.32 * math.sin(2.5 * u + 0.5) * math.cos(2.1 * v)
            + 0.19 * math.cos(3.3 * math.hypot(u, v) - 0.55)
            - 0.08 * (u * u + 0.65 * v * v)
        )

    def anomaly_bump(u: float, v: float) -> float:
        return 0.68 * math.exp(-((u - au) ** 2 + (v - av) ** 2) / 0.036)

    def project(u: float, v: float, z: float):
        yaw, pitch = -0.54, 0.58
        x1 = u * math.cos(yaw) - v * math.sin(yaw)
        y1 = u * math.sin(yaw) + v * math.cos(yaw)
        y2 = y1 * math.cos(pitch) - z * math.sin(pitch)
        z2 = y1 * math.sin(pitch) + z * math.cos(pitch)
        sc = scale_k / (3.15 - y2)
        return cx + x1 * sc, cy - z2 * sc

    base_pts = [[project(-1 + 2 * i / (nu - 1), -1 + 2 * j / (nv - 1),
                         base_z(-1 + 2 * i / (nu - 1), -1 + 2 * j / (nv - 1)))
                 for j in range(nv)] for i in range(nu)]
    anom_pts = [[project(-1 + 2 * i / (nu - 1), -1 + 2 * j / (nv - 1),
                         base_z(-1 + 2 * i / (nu - 1), -1 + 2 * j / (nv - 1)) +
                         anomaly_bump(-1 + 2 * i / (nu - 1), -1 + 2 * j / (nv - 1)))
                 for j in range(nv)] for i in range(nu)]

    mesh = []
    for i in range(nu):
        u_val = -1 + 2 * i / (nu - 1)
        is_c = abs(u_val - 0.14) < 0.45
        d = "M" + "L".join(f"{p[0]:.1f} {p[1]:.1f}" for p in base_pts[i])
        mesh.append(f'<path d="{d}" fill="none" stroke="{"#e0924c" if is_c else "#dad4c3"}" stroke-width="0.95" stroke-opacity="{0.60 if is_c else 0.32}"/>')
    for j in range(nv):
        v_val = -1 + 2 * j / (nv - 1)
        is_c = abs(v_val + 0.08) < 0.38
        d = "M" + "L".join(f"{base_pts[i][j][0]:.1f} {base_pts[i][j][1]:.1f}" for i in range(nu))
        mesh.append(f'<path d="{d}" fill="none" stroke="{"#f2b866" if is_c else "#b5afa0"}" stroke-width="0.82" stroke-opacity="{0.50 if is_c else 0.24}"/>')

    anom = []
    for i in range(nu):
        u_val = -1 + 2 * i / (nu - 1)
        if abs(u_val - au) > 0.36:
            continue
        seg = [anom_pts[i][j] for j in range(nv) if abs((-1 + 2 * j / (nv - 1)) - av) <= 0.36]
        if len(seg) > 2:
            anom.append(f'<path d="M{"L".join(f"{p[0]:.1f} {p[1]:.1f}" for p in seg)}" fill="none" stroke="#ff4854" stroke-width="1.4" stroke-opacity="0.9"/>')
    for j in range(nv):
        v_val = -1 + 2 * j / (nv - 1)
        if abs(v_val - av) > 0.36:
            continue
        seg = [anom_pts[i][j] for i in range(nu) if abs((-1 + 2 * i / (nu - 1)) - au) <= 0.36]
        if len(seg) > 2:
            anom.append(f'<path d="M{"L".join(f"{p[0]:.1f} {p[1]:.1f}" for p in seg)}" fill="none" stroke="#ff4854" stroke-width="1.2" stroke-opacity="0.8"/>')

    peak_x, peak_y = project(au, av, base_z(au, av) + anomaly_bump(au, av))
    clean_x, clean_y = project(au, av, base_z(au, av))

    traj = []
    for k in range(38):
        t = k / 37.0
        u = -0.88 + (au + 0.88) * t + 0.14 * math.sin(math.pi * t)
        v = 0.72 + (av - 0.72) * t - 0.18 * math.sin(math.pi * t)
        traj.append(project(u, v, base_z(u, v) + 0.04))
    traj_d = "M" + "L".join(f"{p[0]:.1f} {p[1]:.1f}" for p in traj)
    return "".join(mesh), "".join(anom), traj_d, (peak_x, peak_y), (clean_x, clean_y)


def build_hero(prs: list[dict], mobile: bool = False) -> str:
    pr_count = len(prs)
    repos = {p["repo"]: p["stars"] for p in prs}
    repo_count = len(repos)
    stars_str = fmt_total_stars(sum(repos.values()))
    stats_line = f"{pr_count} merged PRs · {repo_count} projects · {stars_str} ★"

    W, H = (420, 470) if mobile else (880, 418)
    mcx, mcy, msc = (206.0, 344.0, 265.0) if mobile else (606.0, 232.0, 415.0)
    mesh_svg, anom_svg, traj_d, (px, py), (cx, cy) = build_manifold_geometry(mcx, mcy, msc)

    T = 9.6
    css = f"""
  .anom {{ opacity: 1; }}
  .patched {{ opacity: 0; }}
  @media (prefers-reduced-motion: reduce) {{
    .anom, .lock, .ring, .glint, .traj {{ display: none; }}
    .patched {{ opacity: 1; }}
  }}
  @media (prefers-reduced-motion: no-preference) {{
    @keyframes anomState {{
      0%, 42% {{ opacity: 1; transform: translateY(0px); }}
      50%, 88% {{ opacity: 0; transform: translateY(16px); }}
      95%, 100% {{ opacity: 1; transform: translateY(0px); }}
    }}
    @keyframes trajRun {{
      0% {{ stroke-dashoffset: 65; opacity: 0.85; }}
      42% {{ stroke-dashoffset: 0; opacity: 1; }}
      54%, 86% {{ stroke-dashoffset: -115; opacity: 0; }}
      90% {{ stroke-dashoffset: 115; opacity: 0; }}
      100% {{ stroke-dashoffset: 65; opacity: 0.85; }}
    }}
    @keyframes lockSnap {{
      0%, 36% {{ opacity: 0.3; transform: scale(1.42); }}
      44%, 56% {{ opacity: 1; transform: scale(1.0); }}
      66%, 100% {{ opacity: 0; transform: scale(0.85); }}
    }}
    @keyframes patchGlow {{
      0%, 45% {{ opacity: 0; transform: scale(0.6); }}
      52%, 86% {{ opacity: 1; transform: scale(1.0); }}
      94%, 100% {{ opacity: 0; transform: scale(0.7); }}
    }}
    @keyframes waveRing {{
      0%, 44% {{ r: 6; opacity: 0; }}
      48% {{ opacity: 0.9; }}
      76% {{ r: 82; opacity: 0; }}
      100% {{ r: 82; opacity: 0; }}
    }}
    @keyframes glintPass {{
      0% {{ transform: translateX(-220px) skewX(-20deg); opacity: 0; }}
      20% {{ opacity: 0.14; }}
      55% {{ transform: translateX({W + 140}px) skewX(-20deg); opacity: 0; }}
      100% {{ transform: translateX({W + 140}px) skewX(-20deg); opacity: 0; }}
    }}
    .anom {{ animation: anomState {T}s cubic-bezier(.16,1,.3,1) infinite; }}
    .traj {{ stroke-dasharray: 115; stroke-dashoffset: 65; animation: trajRun {T}s cubic-bezier(.4,0,.2,1) infinite; }}
    .lock {{ transform-box: fill-box; transform-origin: center; animation: lockSnap {T}s cubic-bezier(.16,1,.3,1) infinite; }}
    .patched {{ transform-box: fill-box; transform-origin: center; animation: patchGlow {T}s ease-out infinite; }}
    .ring {{ animation: waveRing {T}s ease-out infinite; }}
    .glint {{ animation: glintPass {T}s ease-in-out infinite; }}
  }}
"""

    if mobile:
        header = f"""
  <text x="26" y="38" fill="#a8a393" font-family="ui-monospace,SFMono-Regular,Consolas,monospace" font-size="11" letter-spacing="1.2">@VLADISLAVGT</text>
  {vh_logo(348, 17, 0.48)}
  <line x1="26" y1="56" x2="394" y2="56" stroke="#f2efdf" stroke-opacity="0.09"/>
  <text x="26" y="110" fill="#f2efdf" font-family="Georgia,'Times New Roman',serif" font-size="44" font-weight="400" letter-spacing="-0.8">Vlad <tspan font-style="italic">Hunt</tspan></text>
  <rect x="28" y="124" width="38" height="2.2" fill="#d9773b"/>
  <text x="26" y="152" fill="#ded9c8" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="13">Machine learning · Information retrieval</text>
  <text x="26" y="172" fill="#ded9c8" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="13">Computer vision · Web design · Automation</text>
  <text x="26" y="202" fill="#b3ae9e" font-family="ui-monospace,Consolas,monospace" font-size="11.5">{esc(stats_line)}</text>"""
        pill_dx = -114 if px > 275 else 18
    else:
        header = f"""
  <text x="40" y="42" fill="#a8a393" font-family="ui-monospace,SFMono-Regular,Consolas,monospace" font-size="11.5" letter-spacing="1.3">@VLADISLAVGT</text>
  {vh_logo(782, 18, 0.62)}
  <line x1="40" y1="64" x2="840" y2="64" stroke="#f2efdf" stroke-opacity="0.09"/>
  <text x="40" y="164" fill="#f2efdf" font-family="Georgia,'Times New Roman',serif" font-size="60" font-weight="400" letter-spacing="-1">Vlad</text>
  <text x="40" y="224" fill="#f2efdf" font-family="Georgia,'Times New Roman',serif" font-size="60" font-style="italic" font-weight="400" letter-spacing="-1">Hunt</text>
  <rect x="42" y="246" width="42" height="2.4" fill="#d9773b"/>
  <text x="40" y="282" fill="#ded9c8" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="14.5">Machine learning · Information retrieval</text>
  <text x="40" y="305" fill="#ded9c8" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="14.5">Computer vision · Web design · Automation</text>
  <text x="40" y="346" fill="#b3ae9e" font-family="ui-monospace,Consolas,monospace" font-size="12.5">{esc(stats_line)}</text>"""
        pill_dx = 28

    anom_pill_x = px + pill_dx
    clean_pill_x = cx + pill_dx
    anom_line_x = anom_pill_x + (106 if pill_dx < 0 else 0)
    clean_line_x = clean_pill_x + (98 if pill_dx < 0 else 0)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img">
<title>Vlad Hunt — Open-Source Contributor ({esc(stats_line)})</title>
<style>{css}</style>
<defs>
  <clipPath id="hc"><rect width="{W}" height="{H}" rx="14"/></clipPath>
  <radialGradient id="hbg" cx="{"52%" if mobile else "68%"}" cy="{"70%" if mobile else "52%"}" r="62%">
    <stop offset="0%" stop-color="#292017"/>
    <stop offset="52%" stop-color="#151615"/>
    <stop offset="100%" stop-color="#0e0f0e"/>
  </radialGradient>
  <radialGradient id="rSpk" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="#ff3b47" stop-opacity="0.72"/>
    <stop offset="100%" stop-color="#ff3b47" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="gFix" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="#f2d189" stop-opacity="0.74"/>
    <stop offset="55%" stop-color="#4ade80" stop-opacity="0.24"/>
    <stop offset="100%" stop-color="#4ade80" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="shG" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="#f2d189" stop-opacity="0"/>
    <stop offset="50%" stop-color="#fff4d6" stop-opacity="0.48"/>
    <stop offset="100%" stop-color="#f2d189" stop-opacity="0"/>
  </linearGradient>
</defs>
<g clip-path="url(#hc)">
  <rect width="{W}" height="{H}" fill="url(#hbg)"/>
  <rect width="{W}" height="{H}" rx="14" fill="none" stroke="#2c2a25" stroke-width="1"/>
  {header}
  <g>{mesh_svg}</g>
  <path d="{traj_d}" fill="none" stroke="#f2c078" stroke-width="1.2" stroke-opacity="0.22" stroke-dasharray="3 4"/>
  <path d="{traj_d}" pathLength="100" fill="none" stroke="#ffd28a" stroke-width="2.6" stroke-linecap="round" class="traj"/>
  <g class="anom">
    <circle cx="{px:.1f}" cy="{py:.1f}" r="44" fill="url(#rSpk)"/>
    {anom_svg}
    <circle cx="{px:.1f}" cy="{py:.1f}" r="4.2" fill="#ff424e"/>
    <line x1="{px:.1f}" y1="{py:.1f}" x2="{anom_line_x:.1f}" y2="{py - 26:.1f}" stroke="#ff5c66" stroke-width="1"/>
    <rect x="{anom_pill_x:.1f}" y="{py - 40:.1f}" width="106" height="22" rx="3" fill="#210e11" stroke="#ff4854" stroke-width="1"/>
    <text x="{anom_pill_x + 53:.1f}" y="{py - 25.5:.1f}" text-anchor="middle" fill="#ff9ca3" font-family="ui-monospace,Consolas,monospace" font-size="10.2" font-weight="700">ANOMALY · ∞</text>
  </g>
  <g class="lock" fill="none" stroke="#f2d189" stroke-width="1.6">
    <path d="M {cx-18:.1f} {cy-8:.1f} V {cy-18:.1f} H {cx-8:.1f} M {cx+8:.1f} {cy-18:.1f} H {cx+18:.1f} V {cy-8:.1f} M {cx+18:.1f} {cy+8:.1f} V {cy+18:.1f} H {cx+8:.1f} M {cx-8:.1f} {cy+18:.1f} H {cx-18:.1f} V {cy+8:.1f}"/>
  </g>
  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="none" stroke="#f2d189" stroke-width="1.4" class="ring"/>
  <g class="patched">
    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="40" fill="url(#gFix)"/>
    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.2" fill="#4ade80"/>
    <line x1="{cx:.1f}" y1="{cy:.1f}" x2="{clean_line_x:.1f}" y2="{cy - 24:.1f}" stroke="#4ade80" stroke-width="1"/>
    <rect x="{clean_pill_x:.1f}" y="{cy - 38:.1f}" width="98" height="22" rx="3" fill="#0f2117" stroke="#4ade80" stroke-width="1"/>
    <text x="{clean_pill_x + 49:.1f}" y="{cy - 23.5:.1f}" text-anchor="middle" fill="#86efac" font-family="ui-monospace,Consolas,monospace" font-size="10.2" font-weight="700">PATCHED ✓</text>
  </g>
  <rect x="0" y="64" width="170" height="{H - 64}" fill="url(#shG)" class="glint"/>
</g>
</svg>"""


def build_drama_card(kind: str, stars_label: str, slot_idx: int) -> str:
    """Build ONE self-contained clickable drama card SVG with ONLY its own lean keyframes.
    slot_idx (0, 1, 2) staggers timing across a shared 12s master loop left -> center -> right.
    """
    W, H = 278, 288
    T = 12.0
    t_broke = 1.2 + slot_idx * 4.0
    t_hit = t_broke + 1.6
    rng = random.Random(200 + slot_idx * 37)

    def pct(sec: float) -> str:
        return f"{(sec / T) * 100:.2f}%"

    css = [f"""
  .dim, .bad, .slW, .sp {{ opacity: 0; }}
  @media (prefers-reduced-motion: reduce) {{
    .dim, .bad, .slW, .sp {{ display: none; }}
    .ok {{ opacity: 1; }}
  }}
  @media (prefers-reduced-motion: no-preference) {{
    @keyframes dim {{
      0%, {pct(t_broke)} {{ opacity: 0; }}
      {pct(t_broke + 0.25)}, {pct(t_hit)} {{ opacity: 0.48; }}
      {pct(t_hit + 0.55)}, 100% {{ opacity: 0; }}
    }}
    @keyframes ok {{
      0%, {pct(t_broke)} {{ opacity: 1; }}
      {pct(t_broke + 0.1)}, {pct(t_hit + 0.08)} {{ opacity: 0; }}
      {pct(t_hit + 0.35)}, 100% {{ opacity: 1; }}
    }}
    @keyframes bad {{
      0%, {pct(t_broke)} {{ opacity: 0; }}
      {pct(t_broke + 0.1)}, {pct(t_hit + 0.05)} {{ opacity: 1; }}
      {pct(t_hit + 0.15)}, 100% {{ opacity: 0; }}
    }}
    @keyframes slW {{
      0%, {pct(t_hit)} {{ opacity: 0; transform: scaleX(0); }}
      {pct(t_hit + 0.12)} {{ opacity: 1; transform: scaleX(1); }}
      {pct(t_hit + 0.34)}, 100% {{ opacity: 0; transform: scale(1, 0.12); }}
    }}
    .dim {{ animation: dim {T}s ease-in-out infinite; }}
    .ok {{ animation: ok {T}s ease-in-out infinite; }}
    .bad {{ animation: bad {T}s ease-in-out infinite; }}
    .slW {{ transform-box: fill-box; transform-origin: left center; animation: slW {T}s cubic-bezier(.2,.8,.2,1) infinite; }}"""]

    cx, cy = 139.0, 132.0
    sparks = []
    for s in range(8):
        ang = -26 * math.pi / 180
        dist = rng.uniform(-74, 74)
        sx, sy = cx + dist * math.cos(ang), cy + dist * math.sin(ang)
        vx, vy = rng.uniform(-24, 44), -rng.uniform(22, 68)
        life = rng.uniform(0.55, 0.82)
        t0 = t_hit + 0.04 + s * 0.015
        steps = [f"0%, {pct(t0)} {{ opacity: 0; transform: translate(0px, 0px); }}"]
        for k in range(1, 6):
            u = life * k / 5.0
            op = 1.0 if k < 4 else (0.5 if k == 4 else 0.0)
            steps.append(f"{pct(t0 + u)} {{ opacity: {op}; transform: translate({vx*u:.1f}px, {vy*u + 190*u*u:.1f}px); }}")
        steps.append("100% { opacity: 0; transform: translate(0px, 0px); }")
        css.append(f"    @keyframes sp{s} {{ {''.join(steps)} }} .sp{s} {{ animation: sp{s} {T}s linear infinite; }}")
        col = ["#fff0c8", "#ff9e52", "#ff5252", "#f2c078"][s % 4]
        sz = rng.uniform(3.2, 5.2)
        sparks.append(f'<rect x="{sx:.1f}" y="{sy:.1f}" width="{sz:.1f}" height="{sz:.1f}" rx="1" fill="{col}" class="sp sp{s}"/>')
    css.append("  }")

    strike_svg = (
        f'<g transform="translate({cx:.1f} {cy:.1f}) rotate(-26)">'
        f'<path d="M-110 0 Q0 -8 110 0 Q0 8 -110 0 Z" fill="url(#slashC)" class="slW"/>'
        f'<path d="M-102 0 Q0 -3.2 102 0 Q0 3.2 -102 0 Z" fill="#ffffff" class="slW"/>'
        f'</g>{"".join(sparks)}'
    )

    if kind == "moneyprinter":
        glow = "#4d3b1b"
        title, sub = "MoneyPrinterTurbo", "AI AUTOMATION · PR #2117"
        line1, line2 = "Equivalent JSON durations", "reuse silent-scene caches"
        scene = """
    <text x="32" y="96" fill="#8f8a7d" font-family="ui-monospace,Consolas,monospace" font-size="11">dur: 1  ==  1.0</text>
    <g class="ok">
      <rect x="32" y="108" width="100" height="24" rx="4" fill="#2a2115" stroke="#e09c5a"/>
      <rect x="144" y="108" width="100" height="24" rx="4" fill="#11291c" stroke="#4ade80"/>
      <text x="82" y="124" text-anchor="middle" fill="#f2d189" font-family="ui-monospace,Consolas,monospace" font-size="10.5">SCENE A</text>
      <text x="194" y="124" text-anchor="middle" fill="#86efac" font-family="ui-monospace,Consolas,monospace" font-size="10.5" font-weight="700">CACHE HIT</text>
      <rect x="32" y="144" width="212" height="28" rx="5" fill="#102519" stroke="#4ade80" stroke-width="0.9"/>
      <text x="138" y="162" text-anchor="middle" fill="#86efac" font-family="ui-monospace,Consolas,monospace" font-size="11" font-weight="700">✓ REUSED · NO REBUILD</text>
    </g>
    <g class="bad">
      <rect x="32" y="108" width="100" height="24" rx="4" fill="#2d1014" stroke="#ff424e"/>
      <rect x="144" y="108" width="100" height="24" rx="4" fill="#2d1014" stroke="#ff424e"/>
      <text x="82" y="124" text-anchor="middle" fill="#ff8f96" font-family="ui-monospace,Consolas,monospace" font-size="10.5">ENCODE</text>
      <text x="194" y="124" text-anchor="middle" fill="#ff8f96" font-family="ui-monospace,Consolas,monospace" font-size="10.5">ENCODE</text>
      <rect x="32" y="144" width="212" height="28" rx="5" fill="#2d1014" stroke="#ff424e" stroke-width="0.9"/>
      <text x="138" y="162" text-anchor="middle" fill="#ff8f96" font-family="ui-monospace,Consolas,monospace" font-size="11" font-weight="700">✕ CACHE MISS · REBUILT</text>
    </g>"""
    elif kind == "svelte":
        glow = "#592e1b"
        title, sub = "Svelte", "WEB COMPILER · PR #20176"
        line1, line2 = "Mixed-case CSS media queries", "now match on screen"
        scene = """
    <text x="32" y="96" fill="#8f8a7d" font-family="ui-monospace,Consolas,monospace" font-size="11">MediaQuery AST</text>
    <rect x="32" y="106" width="214" height="30" rx="5" fill="#191a18" stroke="#3a3730"/>
    <text x="44" y="125" fill="#f2c078" font-family="ui-monospace,Consolas,monospace" font-size="12.5" font-weight="700">@media SCREEN</text>
    <g class="ok">
      <rect x="32" y="146" width="214" height="30" rx="5" fill="#102519" stroke="#4ade80" stroke-width="0.9"/>
      <text x="44" y="165" fill="#86efac" font-family="ui-monospace,Consolas,monospace" font-size="11.5" font-weight="700">✓ matched: screen</text>
    </g>
    <g class="bad">
      <rect x="32" y="146" width="214" height="30" rx="5" fill="#2d1014" stroke="#ff424e" stroke-width="0.9"/>
      <text x="44" y="165" fill="#ff8f96" font-family="ui-monospace,Consolas,monospace" font-size="11.5" font-weight="700">✕ NO MATCH</text>
    </g>"""
    else:
        glow = "#194d44"
        title, sub = "Ultralytics", "COMPUTER VISION · PR #28108"
        line1, line2 = "Invalid depths stop distorting", "colour scales"
        heights = [36, 48, 56, 66, 74, 62, 54, 46, 58, 68, 52, 42]
        colors_ok = ["#cc8742", "#d9954c", "#e4a85a", "#e8be6b", "#a3d678", "#58d68d",
                     "#48c996", "#46b8a2", "#58d68d", "#8ed47c", "#d9a455", "#cc8742"]
        ok_b = "".join(f'<rect x="{26+i*19}" y="{178-h}" width="13" height="{h}" rx="2" fill="{colors_ok[i]}" opacity="0.92"/>' for i, h in enumerate(heights))
        bad_b = "".join(
            f'<rect x="{26+i*19}" y="86" width="13" height="92" rx="2" fill="#ff3b47"/>' if i == 5
            else f'<rect x="{26+i*19}" y="{178-int(h*0.26)}" width="13" height="{int(h*0.26)}" rx="2" fill="#4f4844"/>'
            for i, h in enumerate(heights)
        )
        scene = f"""
    <g class="ok">
      {ok_b}
      <rect x="182" y="80" width="66" height="20" rx="10" fill="#11291c" stroke="#4ade80" stroke-width="0.9"/>
      <text x="215" y="94" text-anchor="middle" fill="#86efac" font-family="ui-monospace,Consolas,monospace" font-size="10.5" font-weight="700">✓ NORM</text>
    </g>
    <g class="bad">
      {bad_b}
      <rect x="166" y="80" width="82" height="20" rx="10" fill="#2d1014" stroke="#ff424e" stroke-width="0.9"/>
      <text x="207" y="94" text-anchor="middle" fill="#ff8f96" font-family="ui-monospace,Consolas,monospace" font-size="10.5" font-weight="700">DEPTH: ∞</text>
    </g>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img">
<title>{esc(title)} — {esc(line1)} {esc(line2)}</title>
<style>{"\n".join(css)}</style>
<defs>
  <linearGradient id="slashC" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="#ff6a33" stop-opacity="0"/>
    <stop offset="35%" stop-color="#ff8c42" stop-opacity="0.9"/>
    <stop offset="72%" stop-color="#fff0cc"/>
    <stop offset="100%" stop-color="#ff6a33" stop-opacity="0"/>
  </linearGradient>
  <radialGradient id="cg" cx="50%" cy="38%" r="62%">
    <stop offset="0%" stop-color="{glow}" stop-opacity="0.65"/>
    <stop offset="100%" stop-color="#141514" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="ce" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="#ffffff" stop-opacity="0.16"/>
    <stop offset="100%" stop-color="#ffffff" stop-opacity="0.04"/>
  </linearGradient>
</defs>
<rect width="{W}" height="{H}" rx="12" fill="#141514" stroke="url(#ce)" stroke-width="1"/>
<rect width="{W}" height="{H}" rx="12" fill="url(#cg)"/>
<text x="20" y="34" fill="#f2efdf" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="18" font-weight="700">{esc(title)}</text>
<text x="20" y="52" fill="#9a9588" font-family="ui-monospace,Consolas,monospace" font-size="11">{esc(sub)}</text>
<rect x="18" y="70" width="242" height="122" rx="8" fill="#0d0e0d" stroke="#2c2e2b"/>
<rect x="18" y="70" width="242" height="122" rx="8" fill="#2b090d" class="dim"/>
{scene}
{strike_svg}
<text x="20" y="222" fill="#e6e2d3" font-family="system-ui,-apple-system,sans-serif" font-size="13">{esc(line1)}</text>
<text x="20" y="240" fill="#e6e2d3" font-family="system-ui,-apple-system,sans-serif" font-size="13">{esc(line2)}</text>
<text x="20" y="268" fill="#8f8a7d" font-family="ui-monospace,Consolas,monospace" font-size="11">{esc(stars_label)} ★</text>
<g transform="translate(194, 256)">
  <path transform="scale(0.88)" fill="#c084fc" d="{MERGE_ICON}"/>
  <text x="18" y="11" fill="#c084fc" font-family="ui-monospace,Consolas,monospace" font-size="11.5" font-weight="700">Merged</text>
</g>
</svg>"""


def build_board(prs: list[dict], mobile: bool = False) -> str:
    """Warm copper-charcoal Solari split-flap departure board. Auto-paginates all merged PRs."""
    rows_per_page = 7
    pages_raw = [prs[i:i + rows_per_page] for i in range(0, len(prs), rows_per_page)]
    num_pages = max(1, len(pages_raw))
    repo_count = len({p["repo"] for p in prs})

    if mobile:
        W = 420
        cols = [(17, "UPSTREAM PROJECT"), (6, "STARS"), (6, "PR")]
        pad_x, top_y, col_gap = 12, 54, 7
    else:
        W = 880
        cols = [(20, "UPSTREAM PROJECT"), (9, "STACK"), (7, "STARS"), (7, "PR")]
        pad_x, top_y, col_gap = 24, 56, 14

    total_cells = sum(c[0] for c in cols)
    pitch = (W - 2 * pad_x - col_gap * (len(cols) - 1)) / total_cells
    cell_w = pitch - 1.8
    cell_h = pitch * (1.72 if mobile else 1.56)
    row_gap = 6.0
    H = int(top_y + rows_per_page * (cell_h + row_gap) + 34)

    page_dur = 7.0
    T = page_dur * num_pages
    flip_pct = (0.09 / T) * 100.0
    rng = random.Random(len(prs) * 17 + (1 if mobile else 0))

    css_lines = []
    if num_pages > 1:
        css_lines.append(",".join(f".p{p}" for p in range(1, num_pages)) + ",.f0,.f1{opacity:0}")
        css_lines.append("@media (prefers-reduced-motion: reduce){" + ",".join(f".p{p}" for p in range(1, num_pages)) + ",.f0,.f1{display:none}.p0{opacity:1}}")
        css_lines.append("@media (prefers-reduced-motion: no-preference){")
        for p in range(num_pages):
            seg = 100.0 / num_pages
            s0 = p * seg + (2 * flip_pct if p > 0 else 0.0)
            e0 = (p + 1) * seg
            if p == 0:
                css_lines.append(f"@keyframes p0{{0%,{e0 - 2*flip_pct:.3f}%{{opacity:1}}{e0:.3f}%,{100 - flip_pct:.3f}%{{opacity:0}}100%{{opacity:1}}}}")
            else:
                css_lines.append(f"@keyframes p{p}{{0%,{s0:.3f}%{{opacity:0}}{s0 + flip_pct:.3f}%,{e0 - 2*flip_pct:.3f}%{{opacity:1}}{e0:.3f}%,100%{{opacity:0}}}}")
            css_lines.append(f".p{p}{{animation:p{p} {T:.1f}s step-end infinite}}")
        for fk in range(2):
            pts = ["0%{opacity:0}"]
            for p in range(num_pages):
                at = ((p + 1) * 100.0 / num_pages) - (2 - fk) * flip_pct
                pts.append(f"{at:.3f}%{{opacity:1}}{at + flip_pct:.3f}%{{opacity:0}}")
            pts.append("100%{opacity:0}")
            css_lines.append(f"@keyframes f{fk}{{{''.join(pts)}}}.f{fk}{{animation:f{fk} {T:.1f}s step-end infinite}}")
        css_lines.append("}")

    flaps, seams, texts, headers = [], [], [], []
    cur_x = pad_x
    for c_idx, (count, title) in enumerate(cols):
        is_right = title in ("STARS", "PR")
        hx = cur_x + count * pitch - 2 if is_right else cur_x + 1
        headers.append(
            f'<text x="{hx:.1f}" y="{top_y - 11}" text-anchor="{"end" if is_right else "start"}" '
            f'fill="#8f8a7d" font-family="ui-monospace,Consolas,monospace" font-size="{9.5 if mobile else 10.5}" letter-spacing="1">{title}</text>'
        )

        for r in range(rows_per_page):
            y = top_y + r * (cell_h + row_gap)
            vals, colors = [], []
            for p_idx in range(num_pages):
                page = pages_raw[p_idx]
                if r < len(page):
                    item = page[r]
                    is_ai = item["repo"] in AI_CV_REPOS
                    lang = SHORT_LANG.get(item["language"], item["language"][:7])
                    if title == "UPSTREAM PROJECT":
                        raw, col = item["name"].upper(), ("#e89c54" if is_ai else "#f2efdf")
                    elif title == "STACK":
                        raw, col = lang.upper(), "#a8a393"
                    elif title == "STARS":
                        raw, col = fmt_stars(item["stars"]).upper(), "#e6d8bd"
                    else:
                        raw, col = f"#{item['number']}", "#6ee7a8"
                else:
                    raw, col = "", "#6e6a60"
                val = raw[:count].rjust(count) if is_right else raw[:count].ljust(count)
                vals.append(val)
                colors.append(col)

            for i in range(count):
                x = cur_x + i * pitch
                flaps.append(f"M{x:.1f} {y:.1f}h{cell_w:.1f}v{cell_h:.1f}h-{cell_w:.1f}z")
                seams.append(f"M{x:.1f} {y + cell_h / 2:.1f}h{cell_w:.1f}")
                delay = i * 0.02 + r * 0.08 + c_idx * 0.12
                tx = x + cell_w / 2
                ty = y + cell_h * 0.67
                fsize = pitch * (0.86 if mobile else 0.90)
                for p_idx in range(num_pages):
                    ch = vals[p_idx][i]
                    if ch != " ":
                        cls = f' class="p{p_idx}" style="animation-delay:{delay:.2f}s"' if num_pages > 1 else ""
                        texts.append(
                            f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" fill="{colors[p_idx]}" '
                            f'font-family="ui-monospace,SFMono-Regular,Consolas,monospace" font-size="{fsize:.1f}" font-weight="700"{cls}>{esc(ch)}</text>'
                        )
                if num_pages > 1 and len({v[i] for v in vals}) > 1:
                    for fk in range(2):
                        rch = rng.choice("ABCDEFGHKLMNPRSTUVWXYZ0123456789")
                        texts.append(
                            f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" fill="#6f6a5f" '
                            f'font-family="ui-monospace,Consolas,monospace" font-size="{fsize:.1f}" font-weight="700" '
                            f'class="f{fk}" style="animation-delay:{delay:.2f}s">{rch}</text>'
                        )
        cur_x += count * pitch + col_gap

    page_indicators = ""
    for p_idx in range(num_pages):
        cls = f' class="p{p_idx}"' if num_pages > 1 else ""
        page_indicators += (
            f'<text x="{W - pad_x}" y="{H - 11}" text-anchor="end" fill="#cc8742" '
            f'font-family="ui-monospace,Consolas,monospace" font-size="10.5"{cls}>{p_idx + 1:02d} / {num_pages:02d}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img">
<title>Vlad Hunt — {len(prs)} merged pull requests across {repo_count} upstream projects</title>
<style>{"".join(css_lines)}</style>
<rect width="{W}" height="{H}" rx="12" fill="#101110" stroke="#2c2a25" stroke-width="1"/>
<rect x="6" y="6" width="{W - 12}" height="{H - 12}" rx="8" fill="#161614"/>
<text x="{pad_x}" y="26" fill="#d9773b" font-family="ui-monospace,Consolas,monospace" font-size="{10 if mobile else 11}" font-weight="700" letter-spacing="1.2">● MERGED CONTRIBUTIONS</text>
<text x="{W - pad_x}" y="26" text-anchor="end" fill="#9a9588" font-family="ui-monospace,Consolas,monospace" font-size="{10 if mobile else 11}">{len(prs)} PRs / {repo_count} PROJECTS</text>
{"".join(headers)}
<path d="{"".join(flaps)}" fill="#21201d"/>
{"".join(texts)}
<path d="{"".join(seams)}" stroke="#0f100e" stroke-width="1.05"/>
<text x="{pad_x}" y="{H - 11}" fill="#7c786a" font-family="ui-monospace,Consolas,monospace" font-size="10">RANKED BY UPSTREAM STARS · AUTO-SYNCED</text>
{page_indicators}
</svg>"""


QUOTES = [
    {
        "slug": "ultralytics",
        "lines": [
            "“Thanks @Vladislavgt for identifying how one",
            "missing reading can change a whole depth map…",
            "matched the reference pixel for pixel.”",
        ],
        "author": "Glenn Jocher",
        "role": "Ultralytics · PR #28108",
        "monogram": "U",
        "accent": "#cc8742",
        "url": "https://github.com/ultralytics/ultralytics/pull/28108#issuecomment-8231702467",
    },
    {
        "slug": "zxing",
        "lines": [
            "“Looks great—clean, minimal fix that adheres to",
            "RFC 5545 while preserving Java 8 and older",
            "Android compatibility.”",
        ],
        "author": "Sean Owen",
        "role": "ZXing · PR #2247",
        "monogram": "ZX",
        "accent": "#d9954c",
        "url": "https://github.com/zxing/zxing/pull/2247#pullrequestreview-6565742855",
    },
    {
        "slug": "moneyprinter",
        "lines": [
            "“I rendered with 1 and then 1.0. The second",
            "revision reused the export, and a real duration",
            "change still triggered a rebuild.”",
        ],
        "author": "harry0703",
        "role": "MoneyPrinterTurbo · PR #2117",
        "monogram": "MP",
        "accent": "#e09c5a",
        "url": "https://github.com/harry0703/MoneyPrinterTurbo/pull/2117#issuecomment-8271109234",
    },
    {
        "slug": "docx",
        "lines": [
            "“Losing an invoice’s total is a good catch, and",
            "comparing with Chromium’s print output is a",
            "great way to show the fix is right.”",
        ],
        "author": "Dolan Miu",
        "role": "docx · PR #4153",
        "monogram": "dx",
        "accent": "#c87c4a",
        "url": "https://github.com/dolanmiu/docx/pull/4153#pullrequestreview-6563344641",
    },
]


def build_quote_card(q: dict, idx: int) -> str:
    """Editorial maintainer quote card inspired by Mort1d, unified into Signal Field copper-charcoal.
    Features staggered silk-light glint sweep, travelling copper caustic pulse along the curve,
    and subtle breathing glow (100% CSS, respects prefers-reduced-motion).
    """
    W, H = 434, 184
    T = 9.6
    delay = idx * 2.1
    quote_lines = "".join(
        f'<text x="24" y="{44 + i * 24}" fill="#f2efdf" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="15.5" font-weight="600" letter-spacing="-0.1">{esc(line)}</text>'
        for i, line in enumerate(q["lines"])
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img">
<title>{esc(q["author"])} ({esc(q["role"])}): {esc(" ".join(q["lines"]))}</title>
<style>
  .glint, .trace {{ opacity: 0; }}
  @media (prefers-reduced-motion: reduce) {{
    .glint, .trace {{ display: none; }}
  }}
  @media (prefers-reduced-motion: no-preference) {{
    @keyframes silkBreath {{
      0%, 100% {{ opacity: 0.42; }}
      35% {{ opacity: 0.95; }}
      70% {{ opacity: 0.52; }}
    }}
    @keyframes cardGlint {{
      0%, 8% {{ transform: translateX(-160px) skewX(-22deg); opacity: 0; }}
      18% {{ opacity: 0.34; }}
      38% {{ transform: translateX(520px) skewX(-22deg); opacity: 0; }}
      100% {{ transform: translateX(520px) skewX(-22deg); opacity: 0; }}
    }}
    @keyframes curveTrace {{
      0%, 10% {{ stroke-dashoffset: 118; opacity: 0; }}
      16% {{ opacity: 0.95; }}
      42% {{ stroke-dashoffset: -28; opacity: 0.9; }}
      48%, 100% {{ stroke-dashoffset: -28; opacity: 0; }}
    }}
    @keyframes barPulse {{
      0%, 10%, 48%, 100% {{ opacity: 0.72; }}
      24% {{ opacity: 1; }}
    }}
    .silk {{ animation: silkBreath {T}s ease-in-out {delay:.1f}s infinite; }}
    .glint {{ animation: cardGlint {T}s ease-in-out {delay:.1f}s infinite; }}
    .trace {{ stroke-dasharray: 26 130; stroke-dashoffset: 118; animation: curveTrace {T}s cubic-bezier(.35,0,.25,1) {delay:.1f}s infinite; }}
    .bar {{ animation: barPulse {T}s ease-in-out {delay:.1f}s infinite; }}
  }}
</style>
<defs>
  <clipPath id="qc"><rect width="{W}" height="{H}" rx="12"/></clipPath>
  <radialGradient id="qg" cx="86%" cy="84%" r="66%">
    <stop offset="0%" stop-color="{q["accent"]}" stop-opacity="0.52"/>
    <stop offset="48%" stop-color="#6e3c1b" stop-opacity="0.20"/>
    <stop offset="100%" stop-color="#141514" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="ribbon" x1="0" y1="1" x2="1" y2="0">
    <stop offset="0%" stop-color="{q["accent"]}" stop-opacity="0"/>
    <stop offset="50%" stop-color="#f2d189" stop-opacity="0.62"/>
    <stop offset="100%" stop-color="#fff4d6" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="glintSweep" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="#f2d189" stop-opacity="0"/>
    <stop offset="50%" stop-color="#fff5dc" stop-opacity="0.72"/>
    <stop offset="100%" stop-color="#f2d189" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="qedge" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="#ffffff" stop-opacity="0.16"/>
    <stop offset="100%" stop-color="#ffffff" stop-opacity="0.04"/>
  </linearGradient>
</defs>
<g clip-path="url(#qc)">
  <rect width="{W}" height="{H}" fill="#141514"/>
  <rect width="{W}" height="{H}" fill="url(#qg)" class="silk"/>
  <!-- Copper silk caustic curves + travelling light spark -->
  <path d="M 160 198 C 250 164, 330 148, 446 58" fill="none" stroke="url(#ribbon)" stroke-width="2.0" class="silk"/>
  <path d="M 160 198 C 250 164, 330 148, 446 58" pathLength="100" fill="none" stroke="#fff3d1" stroke-width="2.6" stroke-linecap="round" class="trace"/>
  <path d="M 195 202 C 280 174, 354 156, 450 86" fill="none" stroke="url(#ribbon)" stroke-width="1.0" opacity="0.55" class="silk"/>
  <!-- Diagonal glass-glint sweep across the card -->
  <rect x="0" y="0" width="110" height="{H}" fill="url(#glintSweep)" class="glint"/>
  <rect width="{W}" height="{H}" rx="12" fill="none" stroke="url(#qedge)" stroke-width="1"/>
  <!-- Left copper editorial accent bar -->
  <rect x="0" y="24" width="3.2" height="68" rx="1.6" fill="{q["accent"]}" class="bar"/>
  {quote_lines}
  <!-- Author badge bottom-left -->
  <rect x="24" y="126" width="36" height="36" rx="8" fill="#1e1c19" stroke="#3c342a" stroke-width="1"/>
  <text x="42" y="149" text-anchor="middle" fill="#f2d189" font-family="ui-monospace,Consolas,monospace" font-size="13" font-weight="700">{esc(q["monogram"])}</text>
  <text x="72" y="141" fill="#f2efdf" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="13.5" font-weight="700">{esc(q["author"])}</text>
  <text x="72" y="158" fill="#a8a393" font-family="ui-monospace,Consolas,monospace" font-size="11">{esc(q["role"])}</text>
</g>
</svg>"""


def build_readme(prs: list[dict]) -> str:
    pr_count = len(prs)
    repos = {p["repo"]: p["stars"] for p in prs}
    repo_count = len(repos)
    stars_str = fmt_total_stars(sum(repos.values()))

    # Group multiple PRs in same repo for clean table rows
    grouped: list[tuple[str, str, list[dict]]] = []
    seen: dict[str, int] = {}
    for p in prs:
        if p["repo"] in seen:
            grouped[seen[p["repo"]]][2].append(p)
        else:
            seen[p["repo"]] = len(grouped)
            grouped.append((p["name"], p["repo"], [p]))

    table_rows = []
    for name, repo, items in grouped:
        parts = []
        for it in items:
            summary = CUSTOM_SUMMARIES.get((repo, it["number"])) or it["title"]
            summary = summary.replace("|", "\\|").replace("\n", " ").strip()
            parts.append(f"[{summary}]({it['url']})")
        table_rows.append(f"| {name} | {' · '.join(parts)} |")

    # Live-verified GitHub query strictly excluding own repos (-user:Vladislavgt)
    all_prs_url = f"https://github.com/pulls?q=is%3Apr+author%3A{USERNAME}+-user%3A{USERNAME}+is%3Amerged"

    # Inline HTML blocks without whitespace/newlines between </a><a> so GitHub keeps cards in one clean row!
    cards_html = (
        '<a href="https://github.com/harry0703/MoneyPrinterTurbo/pull/2117">'
        '<picture><source media="(max-width: 640px)" srcset="assets/card-moneyprinter.svg" width="100%">'
        '<img src="assets/card-moneyprinter.svg" width="32.6%" align="top" alt="MoneyPrinterTurbo PR #2117 — Equivalent JSON durations reuse silent-scene caches.">'
        '</picture></a> '
        '<a href="https://github.com/sveltejs/svelte/pull/20176">'
        '<picture><source media="(max-width: 640px)" srcset="assets/card-svelte.svg" width="100%">'
        '<img src="assets/card-svelte.svg" width="32.6%" align="top" alt="Svelte PR #20176 — Mixed-case CSS media queries now match on screen.">'
        '</picture></a> '
        '<a href="https://github.com/ultralytics/ultralytics/pull/28108">'
        '<picture><source media="(max-width: 640px)" srcset="assets/card-ultralytics.svg" width="100%">'
        '<img src="assets/card-ultralytics.svg" width="32.6%" align="top" alt="Ultralytics PR #28108 — Invalid depths stop distorting colour scales.">'
        '</picture></a>'
    )

    quotes_row1 = (
        f'<a href="{QUOTES[0]["url"]}">'
        '<picture><source media="(max-width: 640px)" srcset="assets/quote-ultralytics.svg" width="100%">'
        '<img src="assets/quote-ultralytics.svg" width="49.4%" align="top" alt="Glenn Jocher (Ultralytics) review comment">'
        '</picture></a> '
        f'<a href="{QUOTES[1]["url"]}">'
        '<picture><source media="(max-width: 640px)" srcset="assets/quote-zxing.svg" width="100%">'
        '<img src="assets/quote-zxing.svg" width="49.4%" align="top" alt="Sean Owen (ZXing) review comment">'
        '</picture></a>'
    )
    quotes_row2 = (
        f'<a href="{QUOTES[2]["url"]}">'
        '<picture><source media="(max-width: 640px)" srcset="assets/quote-moneyprinter.svg" width="100%">'
        '<img src="assets/quote-moneyprinter.svg" width="49.4%" align="top" alt="harry0703 (MoneyPrinterTurbo) review comment">'
        '</picture></a> '
        f'<a href="{QUOTES[3]["url"]}">'
        '<picture><source media="(max-width: 640px)" srcset="assets/quote-docx.svg" width="100%">'
        '<img src="assets/quote-docx.svg" width="49.4%" align="top" alt="Dolan Miu (docx) review comment">'
        '</picture></a>'
    )

    return f"""<picture>
  <source media="(max-width: 640px)" srcset="assets/hero-mobile.svg">
  <img src="assets/hero.svg" width="100%" alt="Vlad Hunt (@Vladislavgt) — {pr_count} merged pull requests across {repo_count} upstream projects ({stars_str} combined stars).">
</picture>

### Selected fixes

<p>{cards_html}</p>

### Merged contributions

<picture>
  <source media="(max-width: 640px)" srcset="assets/board-mobile.svg">
  <img src="assets/board.svg" width="100%" alt="Split-flap board of {pr_count} merged pull requests across {repo_count} upstream repositories.">
</picture>

### What maintainers wrote

<p>{quotes_row1}</p>
<p>{quotes_row2}</p>

<!-- pr-table:start -->
<details>
<summary><b>The full patch index</b> · {pr_count} merged pull requests</summary>

| Project | What changed |
| :--- | :--- |
{chr(10).join(table_rows)}

[See all {pr_count} merged upstream pull requests on GitHub]({all_prs_url})

</details>
<!-- pr-table:end -->
"""


def validate_xml(path: Path) -> None:
    ET.fromstring(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sync", action="store_true", help="Refresh data/prs.json from GitHub API before building")
    args = parser.parse_args()

    if args.sync:
        sync_from_github()

    prs = load_prs()
    ASSETS.mkdir(parents=True, exist_ok=True)
    stars_map = {p["repo"]: fmt_stars(p["stars"]) for p in prs}

    outputs = {
        ASSETS / "hero.svg": build_hero(prs, mobile=False),
        ASSETS / "hero-mobile.svg": build_hero(prs, mobile=True),
        ASSETS / "card-moneyprinter.svg": build_drama_card("moneyprinter", stars_map.get("harry0703/MoneyPrinterTurbo", "151.7k"), 0),
        ASSETS / "card-svelte.svg": build_drama_card("svelte", stars_map.get("sveltejs/svelte", "90.7k"), 1),
        ASSETS / "card-ultralytics.svg": build_drama_card("ultralytics", stars_map.get("ultralytics/ultralytics", "64.7k"), 2),
        ASSETS / "board.svg": build_board(prs, mobile=False),
        ASSETS / "board-mobile.svg": build_board(prs, mobile=True),
    }
    for idx, q in enumerate(QUOTES):
        outputs[ASSETS / f"quote-{q['slug']}.svg"] = build_quote_card(q, idx)

    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8")
        validate_xml(path)
        print(f"  OK {path.relative_to(ROOT)} ({len(content) // 1024} KB)")

    README_PATH.write_text(build_readme(prs), encoding="utf-8")
    print(f"  OK README.md ({len(prs)} PRs)")


if __name__ == "__main__":
    main()
