#!/usr/bin/env python3
"""Generate cohesive dark/light SVG assets for the SherryBX GitHub profile README.

Pure Python stdlib (no third-party packages). Supports:
- --input FILE   read viewer JSON exported by gh api graphql (local preview/dev)
- --token TOKEN  query GitHub GraphQL API directly (used in GitHub Actions)
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import sys
import urllib.request
from pathlib import Path

THEMES = {
    "dark": {
        "bg": "#0D1117",
        "surface": "#11161F",
        "surface_alt": "#161D29",
        "pill_bg": "#192231",
        "border": "#242F42",
        "border_soft": "#1B2433",
        "grid_dot": "#1E293B",
        "text": "#E8EEF6",
        "text_sub": "#97A4B8",
        "text_muted": "#64748B",
        "accent": "#8BA3C7",
        "accent_warm": "#D7B286",
        "glow_a": "#2A4066",
        "glow_b": "#4A3A28",
        "bar_track": "#1A2230",
        "arc": "#27344A",
    },
    "light": {
        "bg": "#FFFFFF",
        "surface": "#F8FAFC",
        "surface_alt": "#F1F5F9",
        "pill_bg": "#EDF2F7",
        "border": "#DCE4EE",
        "border_soft": "#E8EDF4",
        "grid_dot": "#D8E1EC",
        "text": "#0F172A",
        "text_sub": "#475569",
        "text_muted": "#7C8A9E",
        "accent": "#4C6B94",
        "accent_warm": "#A77B4A",
        "glow_a": "#BFD2EC",
        "glow_b": "#EBD5B8",
        "bar_track": "#E5EBF2",
        "arc": "#D5DFEB",
    },
}

FONT_SANS = "'Inter','SF Pro Display','Segoe UI',-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif"
FONT_MONO = "'JetBrains Mono','SF Mono','Cascadia Code','Fira Code',ui-monospace,Consolas,monospace"

# Curated 6 flagship projects shown in the 2x3 SVG bento grid.
FEATURED = [
    {
        "name": "XiaoQi-sgmodule",
        "badge": "RULE MODULE",
        "accent_lang": "Shadowrocket",
        "color": "#5C8AE6",
        "line1": "Shadowrocket ad-blocking modules engineered",
        "line2": "for the iOS 50 MB NE memory budget.",
        "metric_mode": "stars_forks",
    },
    {
        "name": "Glaykuku",
        "badge": "DESKTOP APP",
        "accent_lang": "Rust · Tauri 2",
        "color": "#DEA584",
        "line1": "Windows-native floating command launcher",
        "line2": "built with Tauri 2, Rust, and React.",
        "metric_mode": "commits",
    },
    {
        "name": "librepods",
        "badge": "FORK · +63",
        "accent_lang": "Kotlin · Android",
        "color": "#A97BFF",
        "line1": "AirPods Max 2 (A3454) support for Android 17",
        "line2": "and HyperOS 4 with ATT & TiPi routing fixes.",
        "metric_mode": "commits",
    },
    {
        "name": "ZHIMOwriter",
        "badge": "WEB STUDIO",
        "accent_lang": "TypeScript",
        "color": "#3178C6",
        "line1": "WYSIWYG Markdown typesetting workspace",
        "line2": "for WeChat Official Accounts, dual themes.",
        "metric_mode": "stars_forks",
    },
    {
        "name": "md2picgo",
        "badge": "UTILITY",
        "accent_lang": "Python",
        "color": "#4E89BF",
        "line1": "Batch-upload local Markdown images to PicGo",
        "line2": "beds and rewrite links cleanly in place.",
        "metric_mode": "stars_forks",
    },
    {
        "name": "ArticlePrintOptimizer",
        "badge": "USERSCRIPT",
        "accent_lang": "JavaScript",
        "color": "#D4B94B",
        "line1": "Clean reader mode and PDF print optimizer",
        "line2": "for CSDN, Zhihu, Kanxue, 52pojie & forums.",
        "metric_mode": "stars_commits",
    },
]

# Crisp inline geometric icon paths (16x16 viewBox)
ICON_STAR = (
    "M8 1.5l1.95 3.95 4.36.63-3.15 3.07.74 4.35L8 11.45l-3.9 2.05.74-4.35"
    "-3.15-3.07 4.36-.63L8 1.5z"
)
ICON_FORK = (
    "M5 3.25a1.75 1.75 0 100 3.5 1.75 1.75 0 000-3.5zm6 0a1.75 1.75 0 100 3.5 "
    "1.75 1.75 0 000-3.5zM8 10a1.75 1.75 0 100 3.5A1.75 1.75 0 008 10z"
)
ICON_COMMIT = "M8 5a3 3 0 100 6 3 3 0 000-6zm-6.5 3H5m6 0h3.5"
ICON_ARROW = "M5.5 10.5l5-5m0 0H6.5m4 0v4"
ICON_GLOBE = (
    "M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM1.5 8h13M8 1.5c1.8 1.9 2.7 4.1 "
    "2.7 6.5S9.8 12.6 8 14.5C6.2 12.6 5.3 10.4 5.3 8S6.2 3.4 8 1.5z"
)
ICON_REPO = (
    "M3.5 2.5h9v11h-9zM3.5 10.8h9M5.7 5.3h4.6"
)
ICON_USER = (
    "M8 7.5a2.5 2.5 0 100-5 2.5 2.5 0 000 5zM3 13.5c0-2.5 2.2-4.2 5-4.2s5 1.7 5 4.2"
)


def esc(val: object) -> str:
    return html.escape(str(val), quote=True)


def fmt_date(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        d = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return d.strftime("%b %Y")
    except ValueError:
        return iso[:7]


def fmt_num(n: int) -> str:
    if n >= 1000:
        return f"{n/1000:.1f}k"
    return str(n)


def fetch_viewer(owner: str, token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        login
        name
        followers { totalCount }
        starredRepositories { totalCount }
        contributionsCollection {
          totalCommitContributions
          contributionCalendar { totalContributions }
        }
        repositories(first: 100, ownerAffiliations: [OWNER], privacy: PUBLIC) {
          nodes {
            name
            description
            isArchived
            isFork
            stargazerCount
            forkCount
            pushedAt
            primaryLanguage { name color }
            languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name color } }
            }
            repositoryTopics(first: 6) { nodes { topic { name } } }
            defaultBranchRef { target { ... on Commit { history(first: 1) { totalCount } } } }
            licenseInfo { spdxId }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": owner}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-svg-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def compute_languages(active_orig: list[dict]) -> list[dict]:
    totals: dict[str, dict] = {}
    for r in active_orig:
        edges = (r.get("languages") or {}).get("edges") or []
        for e in edges:
            name = e["node"]["name"]
            if name in {"Shell", "Batchfile", "Makefile", "Procfile"}:
                continue
            color = e["node"].get("color") or "#8BA3C7"
            if name not in totals:
                totals[name] = {"name": name, "size": 0, "color": color}
            totals[name]["size"] += int(e["size"])
    ranked = sorted(totals.values(), key=lambda x: -x["size"])
    top = ranked[:5]
    other = sum(x["size"] for x in ranked[5:])
    if other > 0:
        top.append({"name": "Other", "size": other, "color": "#64748B"})
    total_size = sum(x["size"] for x in top) or 1
    for item in top:
        item["pct"] = item["size"] / total_size * 100.0
    return top


def render_hero(viewer: dict, theme_name: str, updated: str) -> str:
    t = THEMES[theme_name]
    login = esc(viewer.get("login") or "SherryBX")
    display = esc(viewer.get("name") or "Sherry")
    pills = ["Rust / Tauri", "Kotlin / Android", "Python", "TypeScript", "MITM / Reverse"]
    pill_svgs = []
    px = 40
    for label in pills:
        pw = int(len(label) * 6.55 + 22)
        pill_svgs.append(
            f'<rect x="{px}" y="156" width="{pw}" height="24" rx="12" '
            f'fill="{t["pill_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="{px + pw / 2:.1f}" y="172" text-anchor="middle" '
            f'font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_sub"]}" '
            f'letter-spacing="0.02em">{esc(label)}</text>'
        )
        px += pw + 8

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="212" viewBox="0 0 840 212" role="img" aria-label="{display} profile header">
  <defs>
    <pattern id="dots-{theme_name}" x="0" y="0" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="1.2" cy="1.2" r="1" fill="{t["grid_dot"]}" opacity="0.65"/>
    </pattern>
    <radialGradient id="glowA-{theme_name}" cx="82%" cy="18%" r="58%">
      <stop offset="0%" stop-color="{t["glow_a"]}" stop-opacity="0.52"/>
      <stop offset="100%" stop-color="{t["surface"]}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glowB-{theme_name}" cx="16%" cy="92%" r="48%">
      <stop offset="0%" stop-color="{t["glow_b"]}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{t["surface"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="accentLine-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["accent"]}" stop-opacity="0.95"/>
      <stop offset="55%" stop-color="{t["accent_warm"]}" stop-opacity="0.75"/>
      <stop offset="100%" stop-color="{t["accent"]}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="heroClip-{theme_name}">
      <rect x="0.5" y="0.5" width="839" height="211" rx="14"/>
    </clipPath>
  </defs>

  <g clip-path="url(#heroClip-{theme_name})">
    <rect x="0" y="0" width="840" height="212" fill="{t["surface"]}"/>
    <rect x="0" y="0" width="840" height="212" fill="url(#dots-{theme_name})"/>
    <rect x="0" y="0" width="840" height="212" fill="url(#glowA-{theme_name})"/>
    <rect x="0" y="0" width="840" height="212" fill="url(#glowB-{theme_name})"/>

    <!-- Minimal geometric orbital arcs (right side) -->
    <g fill="none" stroke="{t["arc"]}" stroke-width="1">
      <circle cx="722" cy="108" r="142" opacity="0.65"/>
      <circle cx="722" cy="108" r="98" opacity="0.82"/>
      <circle cx="722" cy="108" r="56" stroke-dasharray="3 5"/>
      <line x1="590" y1="108" x2="840" y2="108" opacity="0.45"/>
      <line x1="722" y1="0" x2="722" y2="212" opacity="0.45"/>
    </g>
    <circle cx="722" cy="52" r="3" fill="{t["accent_warm"]}" opacity="0.9"/>
    <circle cx="634" cy="151" r="2.5" fill="{t["accent"]}" opacity="0.85"/>

    <!-- Monogram mark inside crisp rounded tile -->
    <rect x="688" y="74" width="68" height="68" rx="16" fill="{t["surface_alt"]}" stroke="{t["border"]}" stroke-width="1"/>
    <text x="722" y="121" text-anchor="middle" font-family="{FONT_SANS}" font-size="34" font-weight="700" fill="{t["text"]}" letter-spacing="-0.04em">S<tspan fill="{t["accent_warm"]}">.</tspan></text>

    <!-- Right-side subtle metadata labels -->
    <text x="802" y="28" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{t["text_muted"]}" letter-spacing="0.12em">EST. 2022 · @{login}</text>
    <text x="802" y="190" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{t["text_muted"]}" letter-spacing="0.08em">SHERRY77.ME · {esc(updated)}</text>

    <!-- Top accent hairline -->
    <rect x="40" y="0" width="220" height="2" fill="url(#accentLine-{theme_name})"/>

    <!-- Eyebrow -->
    <circle cx="44" cy="40" r="3.2" fill="{t["accent_warm"]}"/>
    <text x="56" y="43.5" font-family="{FONT_MONO}" font-size="10.5" font-weight="500" fill="{t["accent"]}" letter-spacing="0.14em">SYSTEMS  ·  REVERSE  ·  TOOLING</text>

    <!-- Main heading -->
    <text x="40" y="96" font-family="{FONT_SANS}" font-size="46" font-weight="700" fill="{t["text"]}" letter-spacing="-0.035em">{display}</text>

    <!-- Tagline -->
    <text x="40" y="126" font-family="{FONT_SANS}" font-size="15" font-weight="400" fill="{t["text_sub"]}" letter-spacing="-0.005em">Building quiet native tools, mobile instrumentation &amp; traffic-level software.</text>

    <!-- Discipline pills -->
    {"".join(pill_svgs)}
  </g>

  <rect x="0.5" y="0.5" width="839" height="211" rx="14" fill="none" stroke="{t["border"]}" stroke-width="1"/>
</svg>'''


def render_nav_pill(label: str, icon: str, width: int, theme_name: str, accent: bool = False) -> str:
    t = THEMES[theme_name]
    stroke = t["accent"] if accent else t["border"]
    bg = t["pill_bg"] if accent else t["surface"]
    fg = t["text"] if accent else t["text_sub"]
    ic = t["accent_warm"] if accent else t["accent"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="32" viewBox="0 0 {width} 32" role="img" aria-label="{esc(label)}">
  <rect x="0.5" y="0.5" width="{width - 1}" height="31" rx="8" fill="{bg}" stroke="{stroke}" stroke-width="1"/>
  <g transform="translate(13, 8)" fill="none" stroke="{ic}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
    <path d="{icon}"/>
  </g>
  <text x="35" y="20" font-family="{FONT_MONO}" font-size="11.5" font-weight="500" fill="{fg}" letter-spacing="0.01em">{esc(label)}</text>
</svg>'''


def render_overview(viewer: dict, active: list[dict], langs: list[dict], theme_name: str, updated: str) -> str:
    t = THEMES[theme_name]
    total_stars = sum(int(r.get("stargazerCount", 0)) for r in active)
    total_repos = len(active)
    contribs = int((viewer.get("contributionsCollection") or {}).get("contributionCalendar", {}).get("totalContributions", 0))
    followers = int((viewer.get("followers") or {}).get("totalCount", 0))

    stats = [
        ("STARS", fmt_num(total_stars), "active public repos"),
        ("REPOSITORIES", fmt_num(total_repos), "curated & maintained"),
        ("CONTRIBUTIONS", fmt_num(contribs), "past 12 months"),
        ("FOLLOWERS", fmt_num(followers), "github community"),
    ]
    cols = []
    col_w = 210
    for i, (label, value, sub) in enumerate(stats):
        x = i * col_w
        if i > 0:
            cols.append(f'<line x1="{x}" y1="22" x2="{x}" y2="76" stroke="{t["border_soft"]}" stroke-width="1"/>')
        cols.append(
            f'<text x="{x + 28}" y="30" font-family="{FONT_MONO}" font-size="10" fill="{t["text_muted"]}" letter-spacing="0.12em">{esc(label)}</text>'
            f'<text x="{x + 28}" y="58" font-family="{FONT_SANS}" font-size="27" font-weight="700" fill="{t["text"]}" letter-spacing="-0.03em">{esc(value)}</text>'
            f'<text x="{x + 28}" y="74" font-family="{FONT_SANS}" font-size="11" fill="{t["text_muted"]}">{esc(sub)}</text>'
        )

    # Stacked horizontal language bar
    bar_x, bar_y, bar_w, bar_h = 28, 114, 784, 8
    rects = []
    cx = float(bar_x)
    for idx, item in enumerate(langs):
        seg_w = bar_w * (item["pct"] / 100.0)
        if idx == len(langs) - 1:
            seg_w = (bar_x + bar_w) - cx
        rects.append(
            f'<rect x="{cx:.2f}" y="{bar_y}" width="{max(seg_w, 0):.2f}" height="{bar_h}" fill="{item["color"]}"/>'
        )
        cx += seg_w

    legend = []
    lx = 28
    for item in langs:
        txt = f'{item["name"]}  {item["pct"]:.1f}%'
        legend.append(
            f'<circle cx="{lx + 4}" cy="141" r="3.5" fill="{item["color"]}"/>'
            f'<text x="{lx + 13}" y="144.5" font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_sub"]}">{esc(item["name"])} '
            f'<tspan fill="{t["text_muted"]}">{item["pct"]:.1f}%</tspan></text>'
        )
        lx += int(len(txt) * 6.9 + 28)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="164" viewBox="0 0 840 164" role="img" aria-label="Account overview and language distribution">
  <defs>
    <clipPath id="barClip-{theme_name}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/>
    </clipPath>
  </defs>

  <rect x="0.5" y="0.5" width="839" height="163" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  {"".join(cols)}

  <line x1="28" y1="88" x2="812" y2="88" stroke="{t["border_soft"]}" stroke-width="1"/>
  <text x="28" y="105" font-family="{FONT_MONO}" font-size="9.5" fill="{t["text_muted"]}" letter-spacing="0.12em">ORIGINAL CODEBASE LANGUAGES</text>
  <text x="812" y="105" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{t["text_muted"]}" letter-spacing="0.08em">SYNCED {esc(updated)}</text>

  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4" fill="{t["bar_track"]}"/>
  <g clip-path="url(#barClip-{theme_name})">
    {"".join(rects)}
  </g>
  {"".join(legend)}
</svg>'''


def render_card(spec: dict, repo: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 412, 138
    name = spec["name"]
    badge = spec["badge"]
    lang_label = spec["accent_lang"]
    dot_color = spec["color"]
    stars = int(repo.get("stargazerCount", 0))
    forks = int(repo.get("forkCount", 0))
    commits = int(((repo.get("defaultBranchRef") or {}).get("target") or {}).get("history", {}).get("totalCount", 0))
    pushed = fmt_date(repo.get("pushedAt"))

    badge_w = int(len(badge) * 5.9 + 14)
    title_x = 22
    est_title_w = sum(
        11.2 if ch in "MWQO" else 9.8 if ch.isupper() else 9.4 if ch in "mw" else 4.6 if ch in "ilIj" else 5.8 if ch in "rtf-." else 8.4
        for ch in name
    )
    badge_x = min(title_x + int(est_title_w) + 14, 368 - badge_w)

    # Bottom right metric group
    metrics_parts = []
    if spec["metric_mode"] == "stars_forks":
        metrics_parts.append((ICON_STAR, str(stars), False))
        metrics_parts.append((ICON_FORK, str(forks), True))
    elif spec["metric_mode"] == "stars_commits":
        metrics_parts.append((ICON_STAR, str(stars), False))
        metrics_parts.append((ICON_COMMIT, f"{commits}", False))
    else:
        metrics_parts.append((ICON_COMMIT, f"{commits} commits", False))

    metric_svg = []
    rx = 390
    # Draw right-to-left: date, then metrics with clean breathing room
    date_w = int(len(pushed) * 6.3)
    metric_svg.append(
        f'<text x="{rx}" y="118.5" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" fill="{t["text_muted"]}">{esc(pushed)}</text>'
    )
    rx -= date_w + 16
    for path_d, val, filled in reversed(metrics_parts):
        vw = int(len(val) * 6.4)
        metric_svg.append(
            f'<text x="{rx}" y="118.5" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_sub"]}">{esc(val)}</text>'
        )
        rx -= vw + 22
        if filled:
            metric_svg.append(
                f'<g transform="translate({rx + 2}, 107)" fill="{t["text_muted"]}">'
                f'<path d="{path_d}"/><line x1="5" y1="6.7" x2="8" y2="9.8" stroke="{t["text_muted"]}" stroke-width="1.2"/>'
                f'<line x1="11" y1="6.7" x2="8" y2="9.8" stroke="{t["text_muted"]}" stroke-width="1.2"/></g>'
            )
        else:
            metric_svg.append(
                f'<g transform="translate({rx + 2}, 107)" fill="none" stroke="{t["text_muted"]}" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">'
                f'<path d="{path_d}"/></g>'
            )
        rx -= 12

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(name)}">
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  <rect x="22" y="0.5" width="38" height="2" rx="1" fill="{dot_color}"/>

  <!-- Title + badge + arrow -->
  <text x="{title_x}" y="35" font-family="{FONT_SANS}" font-size="15.5" font-weight="650" fill="{t["text"]}" letter-spacing="-0.02em">{esc(name)}</text>
  <rect x="{badge_x}" y="21" width="{badge_w}" height="18" rx="4" fill="{t["pill_bg"]}" stroke="{t["border_soft"]}" stroke-width="1"/>
  <text x="{badge_x + badge_w / 2:.1f}" y="33" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.6" font-weight="500" fill="{t["accent"]}" letter-spacing="0.06em">{esc(badge)}</text>
  <g transform="translate(376, 22)" fill="none" stroke="{t["text_muted"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
    <path d="{ICON_ARROW}"/>
  </g>

  <!-- Description (two clean lines) -->
  <text x="22" y="64" font-family="{FONT_SANS}" font-size="12.5" fill="{t["text_sub"]}">{esc(spec["line1"])}</text>
  <text x="22" y="82" font-family="{FONT_SANS}" font-size="12.5" fill="{t["text_sub"]}">{esc(spec["line2"])}</text>

  <!-- Divider + footer meta -->
  <line x1="22" y1="99" x2="390" y2="99" stroke="{t["border_soft"]}" stroke-width="1"/>
  <circle cx="26" cy="115" r="3.5" fill="{dot_color}"/>
  <text x="35" y="118.5" font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_sub"]}">{esc(lang_label)}</text>
  {"".join(metric_svg)}
</svg>'''


def render_stack(theme_name: str) -> str:
    t = THEMES[theme_name]
    groups = [
        ("01", "NATIVE &amp; DESKTOP", "Rust · Tauri 2", "Windows UI · Acrylic · Hotkeys"),
        ("02", "MOBILE &amp; SYSTEMS", "Kotlin · Android 17", "LSPosed · BLE · ATT / AACP"),
        ("03", "WEB &amp; AUTOMATION", "TypeScript · Python", "React · Astro · FastAPI · Playwright"),
        ("04", "TRAFFIC &amp; REVERSE", "Shadowrocket · MITM", "Yaklang · Yakit · Frida"),
    ]
    cols = []
    col_w = 210
    for i, (num, title, primary, secondary) in enumerate(groups):
        x = i * col_w
        if i > 0:
            cols.append(f'<line x1="{x}" y1="22" x2="{x}" y2="98" stroke="{t["border_soft"]}" stroke-width="1"/>')
        cols.append(
            f'<text x="{x + 24}" y="34" font-family="{FONT_MONO}" font-size="9.5" fill="{t["accent_warm"]}" letter-spacing="0.1em">{num}</text>'
            f'<text x="{x + 42}" y="34" font-family="{FONT_MONO}" font-size="9.5" fill="{t["text_muted"]}" letter-spacing="0.1em">{title}</text>'
            f'<text x="{x + 24}" y="66" font-family="{FONT_SANS}" font-size="14" font-weight="600" fill="{t["text"]}" letter-spacing="-0.015em">{esc(primary)}</text>'
            f'<text x="{x + 24}" y="87" font-family="{FONT_SANS}" font-size="11.2" fill="{t["text_sub"]}">{esc(secondary)}</text>'
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="118" viewBox="0 0 840 118" role="img" aria-label="Technical stack and focus areas">
  <rect x="0.5" y="0.5" width="839" height="117" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1"/>
  {"".join(cols)}
</svg>'''


def render_footer(theme_name: str) -> str:
    t = THEMES[theme_name]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="52" viewBox="0 0 840 52" role="img" aria-label="Footer">
  <line x1="0" y1="8" x2="840" y2="8" stroke="{t["border_soft"]}" stroke-width="1"/>
  <text x="0" y="34" font-family="{FONT_SANS}" font-size="12" font-style="italic" fill="{t["text_muted"]}">"Let life be beautiful like summer flowers and death like autumn leaves."  — R. Tagore</text>
  <text x="840" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_muted"]}" letter-spacing="0.08em">SHERRY77.ME  ·  2026</text>
</svg>'''


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", help="Path to JSON file containing viewer object")
    parser.add_argument("--owner", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "SherryBX"))
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    parser.add_argument("--out", default="assets")
    args = parser.parse_args()

    if args.input:
        raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
        viewer = raw.get("viewer", raw)
    elif args.token:
        viewer = fetch_viewer(args.owner, args.token)
    else:
        print("Provide either --input or --token", file=sys.stderr)
        return 2

    repos = [r for r in viewer["repositories"]["nodes"]]
    active = [r for r in repos if not r.get("isArchived")]
    active_orig = [r for r in active if not r.get("isFork")]
    by_name = {r["name"]: r for r in repos}
    langs = compute_languages(active_orig)
    updated = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    for theme_name in ("dark", "light"):
        (out_dir / f"hero-{theme_name}.svg").write_text(render_hero(viewer, theme_name, updated), encoding="utf-8")
        (out_dir / f"overview-{theme_name}.svg").write_text(render_overview(viewer, active, langs, theme_name, updated), encoding="utf-8")
        (out_dir / f"stack-{theme_name}.svg").write_text(render_stack(theme_name), encoding="utf-8")
        (out_dir / f"footer-{theme_name}.svg").write_text(render_footer(theme_name), encoding="utf-8")
        (out_dir / f"nav-blog-{theme_name}.svg").write_text(render_nav_pill("sherry77.me", ICON_GLOBE, 128, theme_name, accent=True), encoding="utf-8")
        (out_dir / f"nav-repos-{theme_name}.svg").write_text(render_nav_pill("Repositories", ICON_REPO, 136, theme_name), encoding="utf-8")
        (out_dir / f"nav-profile-{theme_name}.svg").write_text(render_nav_pill(f"@{viewer['login']}", ICON_USER, 118, theme_name), encoding="utf-8")

        for spec in FEATURED:
            repo = by_name.get(spec["name"], {})
            (out_dir / f"card-{spec['name']}-{theme_name}.svg").write_text(
                render_card(spec, repo, theme_name), encoding="utf-8"
            )

    print(f"Generated {len(list(out_dir.glob('*.svg')))} SVG files in {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
