#!/usr/bin/env python3
"""Generate animated Swiss-editorial SVG Bento cards for Aleix Bertran's GitHub profile.

Zero third-party dependencies (Python 3 stdlib only).
Reads live GitHub GraphQL data when GITHUB_TOKEN is set, or accepts --data <json>.
Embeds self-hosted WOFF2 fonts (Syne + IBM Plex Mono) as base64 data URIs so every
card renders with exact typography inside GitHub's sandboxed camo <img> proxy.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import math
import os
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = ROOT / "scripts" / "fonts"
CARDS_DIR = ROOT / "cards"

USERNAME = "aleixbertranandreu"

# ── Palette: Leica / Swiss Architectural Print ───────────────────────────────
PAPER = "#F5F3ED"
PAPER_BORDER = "#E1DCD0"
INK = "#111113"
INK_MID = "#4F4D47"
INK_MUTE = "#7C786F"
HAIRLINE = "#DFD9CC"

OBSIDIAN = "#111114"
OBSIDIAN_BORDER = "#24242A"
OBSIDIAN_INK = "#F5F3ED"
OBSIDIAN_MUTE = "#98968E"

VERMILION = "#D9381E"
VERMILION_DARK = "#8C1C0B"
VERMILION_SOFT = "#FAD6CC"

HEAT_COLORS = [
    "#E6E2D7",  # 0
    "#F2B9AA",  # 1
    "#E87C63",  # 2
    "#D9381E",  # 3
    "#8C1C0B",  # 4
]

MONTH_ABBR = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def load_font_b64(filename: str) -> str:
    data = (FONTS_DIR / filename).read_bytes()
    return base64.b64encode(data).decode("ascii")


def build_font_css(syne: bool = True, mono_reg: bool = True, mono_med: bool = False) -> str:
    parts: list[str] = []
    if syne:
        b64 = load_font_b64("syne_semibold.woff2")
        parts.append(
            "@font-face{font-family:'Syne';font-style:normal;font-weight:600;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
        )
    if mono_reg:
        b64 = load_font_b64("ibm_plex_mono_regular.woff2")
        parts.append(
            "@font-face{font-family:'IBM Plex Mono';font-style:normal;font-weight:400;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
        )
    if mono_med:
        b64 = load_font_b64("ibm_plex_mono_medium.woff2")
        parts.append(
            "@font-face{font-family:'IBM Plex Mono';font-style:normal;font-weight:500;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
        )
    return "".join(parts)


GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
  r1: repository(owner: "aleixbertranandreu", name: "monolith-cinema-os") {
    name nameWithOwner stargazerCount forkCount primaryLanguage { name color }
  }
  r2: repository(owner: "TrashUQ", name: "TrashUQ") {
    name nameWithOwner stargazerCount forkCount primaryLanguage { name color }
  }
  r3: repository(owner: "aleixbertranandreu", name: "inditex-visual-search") {
    name nameWithOwner stargazerCount forkCount primaryLanguage { name color }
  }
}
"""


def fetch_github_data(token: str) -> dict[str, Any]:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "aleix-profile-renderer",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if "errors" in body and not body.get("data"):
        raise RuntimeError(f"GraphQL error: {body['errors']}")
    return body["data"]


def compute_stats(cal: dict[str, Any]) -> dict[str, Any]:
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    total = int(cal["totalContributions"])

    monthly_totals: dict[str, int] = defaultdict(int)
    active_days = 0
    best_streak = 0
    cur_streak = 0
    peak_day_count = 0
    peak_day_date = ""
    nonzero_counts: list[int] = []

    for d in days:
        c = int(d["contributionCount"])
        date_str = d["date"]
        monthly_totals[date_str[:7]] += c
        if c > 0:
            active_days += 1
            cur_streak += 1
            nonzero_counts.append(c)
            if cur_streak > best_streak:
                best_streak = cur_streak
            if c > peak_day_count:
                peak_day_count = c
                peak_day_date = date_str
        else:
            cur_streak = 0

    # Last 12 calendar months
    sorted_months = sorted(monthly_totals.keys())[-12:]
    months = [(m, monthly_totals[m]) for m in sorted_months]
    peak_month_key, peak_month_val = max(months, key=lambda kv: kv[1]) if months else ("", 0)
    peak_month_label = MONTH_ABBR[int(peak_month_key.split("-")[1])] if peak_month_key else "—"

    peak_day_fmt = "—"
    if peak_day_date:
        _, mm, dd = peak_day_date.split("-")
        peak_day_fmt = f"{MONTH_ABBR[int(mm)]} {int(dd)}"

    # Quantiles for heatmap levels (robust even with spiky hackathon days)
    if nonzero_counts:
        s = sorted(nonzero_counts)
        q1 = max(1, s[int(len(s) * 0.25)])
        q2 = max(q1 + 1, s[int(len(s) * 0.55)])
        q3 = max(q2 + 1, s[int(len(s) * 0.82)])
    else:
        q1, q2, q3 = 1, 3, 8

    def level(count: int) -> int:
        if count <= 0:
            return 0
        if count <= q1:
            return 1
        if count <= q2:
            return 2
        if count <= q3:
            return 3
        return 4

    return {
        "total": total,
        "weeks": weeks,
        "months": months,
        "active_days": active_days,
        "best_streak": best_streak,
        "peak_day_count": peak_day_count,
        "peak_day_fmt": peak_day_fmt,
        "peak_month_key": peak_month_key,
        "peak_month_label": peak_month_label,
        "peak_month_val": peak_month_val,
        "level_fn": level,
    }


def esc(text: str) -> str:
    return html.escape(text, quote=True)


# ── Card 1: HERO (880 x 380 + 12 gutter = 880 x 392) ─────────────────────────
def render_hero(stats: dict[str, Any]) -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)

    # Generate volumetric ASCII / halftone optical beam inside obsidian frame
    # Lens exit around (612, 190); expands toward monolith screen x=734..824, y=114..266
    beam_chars: list[str] = []
    cols = 11
    rows = 13
    x_start, x_end = 616.0, 728.0
    y_center = 190.0
    glyphs = "·:+*#"

    for r in range(rows):
        for c in range(cols):
            t = c / (cols - 1)  # 0 at lens, 1 at projected frame
            x = x_start + t * (x_end - x_start)
            half_h = 18.0 + t * 56.0
            norm_y = (r / (rows - 1)) * 2.0 - 1.0  # -1..1
            y = y_center + norm_y * 74.0
            if abs(y - y_center) > half_h + 2.0:
                continue
            radial = abs(y - y_center) / max(half_h, 1.0)
            # Density higher near lens & along optical axis
            intensity = max(0.0, (1.0 - 0.55 * t) * (1.0 - 0.72 * radial * radial))
            idx = min(len(glyphs) - 1, int(intensity * len(glyphs)))
            ch = glyphs[idx]
            if radial < 0.24 and c % 2 == 0:
                fill = VERMILION
                base_op = 0.92
            elif intensity > 0.58:
                fill = "#ECEAE2"
                base_op = 0.78
            else:
                fill = "#6D6C76"
                base_op = 0.48
            delay = 0.15 + c * 0.11 + abs(norm_y) * 0.25
            dur = 2.8 + (c % 3) * 0.6
            beam_chars.append(
                f'<text class="b" x="{x:.1f}" y="{y:.1f}" fill="{fill}" '
                f'style="opacity:{base_op:.2f};animation-duration:{dur:.1f}s;animation-delay:{delay:.2f}s">{ch}</text>'
            )

    # Lens precision calibration ticks around (558, 190)
    ticks: list[str] = []
    lcx, lcy = 558.0, 190.0
    for deg in range(0, 360, 15):
        rad = math.radians(deg)
        r_in = 44.0 if deg % 45 == 0 else 47.0
        r_out = 52.0
        x1, y1 = lcx + r_in * math.cos(rad), lcy + r_in * math.sin(rad)
        x2, y2 = lcx + r_out * math.cos(rad), lcy + r_out * math.sin(rad)
        stroke = VERMILION if deg in (0, 90, 180, 270) else "#383842"
        sw = "1.4" if deg % 90 == 0 else "0.9"
        ticks.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{sw}"/>')

    # Subtle background architectural grid inside obsidian frame (488..850, 28..352)
    grid_lines: list[str] = []
    for gx in range(512, 850, 36):
        grid_lines.append(f'<line x1="{gx}" y1="28" x2="{gx}" y2="352" stroke="#1A1A20" stroke-width="1"/>')
    for gy in range(56, 352, 36):
        grid_lines.append(f'<line x1="488" y1="{gy}" x2="850" y2="{gy}" stroke="#1A1A20" stroke-width="1"/>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="392" viewBox="0 0 880 392" role="img" aria-label="Aleix Bertran — Software and AI engineering at Eurecat. Hardware limits, edge ML, and obsessive design.">
<title>Aleix Bertran</title>
<style>
{fonts}
.sans{{font-family:-apple-system,BlinkMacSystemFont,'Inter','Helvetica Neue',sans-serif}}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',ui-monospace,SFMono-Regular,monospace}}
.b{{font-family:'IBM Plex Mono',monospace;font-size:11px;text-anchor:middle;dominant-baseline:central;animation:beamPulse 3s ease-in-out infinite}}
.rise{{animation:rise .65s cubic-bezier(.16,1,.3,1) both}}
.r1{{animation-delay:.05s}}.r2{{animation-delay:.14s}}.r3{{animation-delay:.24s}}.r4{{animation-delay:.34s}}
.live{{animation:livePulse 2.2s ease-in-out infinite}}
.spin{{transform-origin:558px 190px;animation:spin 26s linear infinite}}
.spinRev{{transform-origin:558px 190px;animation:spinRev 18s linear infinite}}
.core{{transform-origin:558px 190px;animation:coreBreath 3.2s ease-in-out infinite}}
.scan{{animation:scanMove 4.2s ease-in-out infinite}}
.sheen{{animation:sheenMove 7.5s ease-in-out infinite}}
@keyframes rise{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:translateY(0)}}}}
@keyframes livePulse{{0%,100%{{opacity:1}}50%{{opacity:.52}}}}
@keyframes beamPulse{{0%,100%{{opacity:.85}}50%{{opacity:.22}}}}
@keyframes spin{{from{{transform:rotate(0deg)}}to{{transform:rotate(360deg)}}}}
@keyframes spinRev{{from{{transform:rotate(360deg)}}to{{transform:rotate(0deg)}}}}
@keyframes coreBreath{{0%,100%{{transform:scale(1);opacity:.95}}50%{{transform:scale(1.24);opacity:.55}}}}
@keyframes scanMove{{0%,100%{{transform:translateY(0px);opacity:.75}}50%{{transform:translateY(112px);opacity:.35}}}}
@keyframes sheenMove{{0%,68%{{transform:translateX(-460px)}}100%{{transform:translateX(520px)}}}}
</style>
<defs>
  <clipPath id="vpClip"><rect x="488" y="28" width="362" height="324" rx="12"/></clipPath>
  <clipPath id="scrClip"><rect x="742" y="114" width="84" height="152" rx="6"/></clipPath>
  <linearGradient id="sheenGrad" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
    <stop offset="50%" stop-color="#ffffff" stop-opacity="0.06"/>
    <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
  </linearGradient>
  <radialGradient id="lensGlow" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{VERMILION}" stop-opacity="0.34"/>
    <stop offset="65%" stop-color="{VERMILION}" stop-opacity="0.06"/>
    <stop offset="100%" stop-color="{VERMILION}" stop-opacity="0"/>
  </radialGradient>
</defs>

<!-- Outer archival paper card -->
<rect x="0.5" y="0.5" width="879" height="379" rx="16" fill="{PAPER}" stroke="{PAPER_BORDER}" stroke-width="1"/>

<!-- Top eyebrow -->
<g class="rise r1">
  <rect class="live" x="42" y="42" width="8" height="8" rx="2" fill="{VERMILION}"/>
  <text class="mono" x="59" y="50" font-size="10.5" font-weight="500" letter-spacing="1.9" fill="{INK_MUTE}">EURECAT · LLEIDAHACK · UDL</text>
</g>

<!-- Sculptural display name -->
<g class="rise r2">
  <text class="syne" x="40" y="146" font-size="76" letter-spacing="-3" fill="{INK}">Aleix</text>
  <text class="syne" x="40" y="214" font-size="76" letter-spacing="-3" fill="{INK}">Bertr<tspan fill="{VERMILION}">an</tspan></text>
</g>

<!-- Sharp 2-line manifesto -->
<g class="rise r3">
  <text class="sans" x="42" y="259" font-size="15.5" fill="{INK_MID}">Software &amp; AI engineering at <tspan fill="{INK}" font-weight="600">Eurecat</tspan>.</text>
  <text class="sans" x="42" y="283" font-size="15.5" fill="{INK_MID}">Hardware limits, edge ML, and obsessive design.</text>
</g>

<!-- Hairline + bottom ledger -->
<g class="rise r4">
  <line x1="42" y1="314" x2="454" y2="314" stroke="{HAIRLINE}" stroke-width="1"/>
  <text class="mono" x="42" y="340" font-size="10" font-weight="500" letter-spacing="1.1" fill="{INK_MUTE}">LLEIDA, ES<tspan fill="#B6B0A2">  ·  </tspan><tspan fill="{INK}">CCIA '26 1ST AUTHOR</tspan><tspan fill="#B6B0A2">  ·  </tspan><tspan fill="{VERMILION}">{stats['total']} COMMITS/YR</tspan></text>
</g>

<!-- Right kinetic architectural viewport -->
<rect x="488" y="28" width="362" height="324" rx="12" fill="{OBSIDIAN}" stroke="{OBSIDIAN_BORDER}" stroke-width="1"/>
<g clip-path="url(#vpClip)">
  {''.join(grid_lines)}

  <!-- Soft ambient glow behind optical barrel -->
  <circle cx="558" cy="190" r="88" fill="url(#lensGlow)"/>

  <!-- Top viewport header -->
  <text class="mono" x="508" y="54" font-size="9.5" font-weight="500" letter-spacing="1.8" fill="#767682">MONOLITH // OPTICS</text>
  <circle class="live" cx="801" cy="50.5" r="3" fill="{VERMILION}"/>
  <text class="mono" x="810" y="54" font-size="9.5" font-weight="500" letter-spacing="1.4" fill="#A2A2AE">LIVE</text>
  <line x1="508" y1="68" x2="830" y2="68" stroke="#222229" stroke-width="1"/>

  <!-- Precision optical barrel -->
  <circle cx="558" cy="190" r="52" fill="#15151A" stroke="#2D2D36" stroke-width="1.2"/>
  {''.join(ticks)}
  <circle class="spin" cx="558" cy="190" r="36" fill="none" stroke="#454552" stroke-width="1.2" stroke-dasharray="10 6 2 6"/>
  <circle class="spinRev" cx="558" cy="190" r="24" fill="#101014" stroke="{VERMILION}" stroke-width="1.1" stroke-dasharray="22 10"/>
  <circle class="core" cx="558" cy="190" r="9" fill="{VERMILION}"/>
  <circle cx="555" cy="187" r="2.2" fill="#FFF4F0" opacity="0.85"/>
  <text class="mono" x="558" y="264" font-size="8.5" text-anchor="middle" letter-spacing="1.4" fill="#686874">f/1.4 · T950S</text>

  <!-- Subtle optical boundary rays -->
  <line x1="606" y1="172" x2="742" y2="116" stroke="#2B2B34" stroke-width="1" stroke-dasharray="3 4"/>
  <line x1="606" y1="208" x2="742" y2="264" stroke="#2B2B34" stroke-width="1" stroke-dasharray="3 4"/>

  <!-- Halftone volumetric light beam -->
  <g>{''.join(beam_chars)}</g>

  <!-- Projected 1080p monolith display -->
  <rect x="742" y="114" width="84" height="152" rx="6" fill="#17171D" stroke="#363642" stroke-width="1.2"/>
  <g clip-path="url(#scrClip)">
    <rect x="752" y="128" width="24" height="3" rx="1.5" fill="{VERMILION}"/>
    <rect x="752" y="138" width="64" height="30" rx="4" fill="#F5F3ED"/>
    <rect x="758" y="146" width="20" height="3" rx="1.5" fill="{OBSIDIAN}"/>
    <rect x="758" y="154" width="44" height="2.5" rx="1.2" fill="#8C8A82"/>
    <rect x="752" y="176" width="64" height="24" rx="4" fill="#23232C"/>
    <rect x="758" y="186" width="32" height="2.5" rx="1.2" fill="#646472"/>
    <rect x="752" y="208" width="64" height="24" rx="4" fill="#23232C"/>
    <rect x="758" y="218" width="26" height="2.5" rx="1.2" fill="#646472"/>
    <text class="mono" x="784" y="253" font-size="8.5" text-anchor="middle" letter-spacing="1.2" fill="#9E9EA8">1080P</text>
    <!-- Animated scanline -->
    <rect class="scan" x="742" y="122" width="84" height="14" fill="url(#sheenGrad)"/>
    <line class="scan" x1="742" y1="129" x2="826" y2="129" stroke="{VERMILION}" stroke-width="0.9" opacity="0.65"/>
  </g>

  <!-- Bottom telemetry bar -->
  <line x1="508" y1="310" x2="830" y2="310" stroke="#222229" stroke-width="1"/>
  <text class="mono" x="508" y="332" font-size="9" font-weight="500" letter-spacing="1.2" fill="#8C8C98">33.5 MB PSS</text>
  <text class="mono" x="633" y="332" font-size="9" font-weight="500" letter-spacing="1.2" fill="#8C8C98" text-anchor="middle">SR-6BIT</text>
  <text class="mono" x="830" y="332" font-size="9" font-weight="500" letter-spacing="1.2" fill="{VERMILION}" text-anchor="end">&lt; 10 MS</text>

  <!-- Periodic diagonal glass sheen -->
  <polygon class="sheen" points="488,28 578,28 518,352 428,352" fill="url(#sheenGrad)"/>
</g>
</svg>
"""


# ── Row 2: 3x FLUSH PILLAR CARDS (293.333 x 214 + 12 gutter = 293.333 x 226) ─
def pillar_x_offset(col: int) -> float:
    return {0: 0.0, 1: 4.0, 2: 8.0}[col]


def render_pillar_hardware() -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    ox = pillar_x_offset(0)
    w, h = 285.333, 214
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="293.333" height="226" viewBox="0 0 293.333 226" role="img" aria-label="01 Hardware: 1080p unlocked on 1 GB RAM. 33.5 MB home-cinema OS.">
<title>01 / Hardware — Monolith Cinema OS</title>
<style>
{fonts}
.sans{{font-family:-apple-system,BlinkMacSystemFont,'Inter','Helvetica Neue',sans-serif}}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',monospace}}
.arr{{animation:nudge 2.8s ease-in-out infinite}}
.sheen{{animation:sheen 6.5s ease-in-out infinite}}
.focusTile{{animation:slideFocus 6s cubic-bezier(.65,0,.35,1) infinite}}
@keyframes nudge{{0%,100%{{transform:translate(0,0)}}50%{{transform:translate(2px,-2px)}}}}
@keyframes sheen{{0%,65%{{transform:translateX(-340px)}}100%{{transform:translateX(380px)}}}}
@keyframes slideFocus{{0%,16%{{transform:translateX(0px)}}25%,41%{{transform:translateX(47px)}}50%,66%{{transform:translateX(94px)}}75%,91%{{transform:translateX(141px)}}100%{{transform:translateX(0px)}}}}
</style>
<defs>
  <clipPath id="c0"><rect x="{ox}" y="0" width="{w:.3f}" height="{h}" rx="16"/></clipPath>
  <linearGradient id="sh0" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0%" stop-color="#fff" stop-opacity="0"/>
    <stop offset="50%" stop-color="#fff" stop-opacity="0.16"/>
    <stop offset="100%" stop-color="#fff" stop-opacity="0"/>
  </linearGradient>
</defs>
<g clip-path="url(#c0)">
  <rect x="{ox}" y="0" width="{w:.3f}" height="{h}" rx="16" fill="{VERMILION}"/>
  <polygon class="sheen" points="{ox},0 {ox+78},0 {ox+36},{h} {ox-42},{h}" fill="url(#sh0)"/>

  <!-- Top eyebrow + arrow -->
  <text class="mono" x="{ox+24}" y="34" font-size="10" font-weight="500" letter-spacing="1.7" fill="{VERMILION_SOFT}">01 / HARDWARE</text>
  <text class="mono arr" x="{ox+258}" y="35" font-size="14" text-anchor="end" fill="#FFFFFF">↗</text>

  <!-- Big stat -->
  <text class="syne" x="{ox+23}" y="94" font-size="42" letter-spacing="-1.6" fill="#FFFFFF">1080p</text>
  <text class="sans" x="{ox+24}" y="121" font-size="13.5" fill="#FFF3EF">Unlocked on <tspan font-weight="600" fill="#FFFFFF">1 GB RAM</tspan>.</text>
  <text class="sans" x="{ox+24}" y="140" font-size="13.5" fill="{VERMILION_SOFT}">33.5 MB home-cinema OS.</text>

  <!-- Animated 5-tile monolith focus rail -->
  <g transform="translate({ox+24}, 162)">
    <rect x="0" y="0" width="41" height="28" rx="5" fill="#B52B15"/>
    <rect x="47" y="0" width="41" height="28" rx="5" fill="#B52B15"/>
    <rect x="94" y="0" width="41" height="28" rx="5" fill="#B52B15"/>
    <rect x="141" y="0" width="41" height="28" rx="5" fill="#B52B15"/>
    <rect x="188" y="0" width="49" height="28" rx="5" fill="#B52B15"/>
    <g class="focusTile">
      <rect x="0" y="0" width="41" height="28" rx="5" fill="#FFFFFF"/>
      <rect x="8" y="12" width="18" height="3" rx="1.5" fill="{VERMILION}"/>
    </g>
    <text class="mono" x="212.5" y="17.5" font-size="8.5" text-anchor="middle" fill="{VERMILION_SOFT}">:8080</text>
  </g>
</g>
</svg>
"""


def render_pillar_research() -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    ox = pillar_x_offset(1)
    w, h = 285.333, 214
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="293.333" height="226" viewBox="0 0 293.333 226" role="img" aria-label="02 Research: CCIA 2026 1st Author, IOS Press. Federated Edge AI on MCU.">
<title>02 / Research — CCIA 2026 Paper</title>
<style>
{fonts}
.sans{{font-family:-apple-system,BlinkMacSystemFont,'Inter','Helvetica Neue',sans-serif}}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',monospace}}
.arr{{animation:nudge 2.8s ease-in-out infinite;animation-delay:.3s}}
.flow{{stroke-dasharray:4 4;animation:dash 2.2s linear infinite}}
.ring{{transform-origin:{ox+142.6:.1f}px 172px;animation:ringPulse 2.6s ease-out infinite}}
@keyframes nudge{{0%,100%{{transform:translate(0,0)}}50%{{transform:translate(2px,-2px)}}}}
@keyframes dash{{to{{stroke-dashoffset:-16}}}}
@keyframes ringPulse{{0%{{transform:scale(.6);opacity:.85}}100%{{transform:scale(2.1);opacity:0}}}}
</style>
<rect x="{ox+0.5:.1f}" y="0.5" width="{w-1:.3f}" height="{h-1}" rx="16" fill="{PAPER}" stroke="{PAPER_BORDER}" stroke-width="1"/>

<text class="mono" x="{ox+24}" y="34" font-size="10" font-weight="500" letter-spacing="1.7" fill="{INK_MUTE}">02 / RESEARCH</text>
<text class="mono arr" x="{ox+258}" y="35" font-size="14" text-anchor="end" fill="{INK}">↗</text>

<text class="syne" x="{ox+23}" y="94" font-size="38" letter-spacing="-1.6" fill="{INK}">CCIA <tspan fill="{VERMILION}">'26</tspan></text>
<text class="sans" x="{ox+24}" y="121" font-size="13.5" fill="{INK_MID}"><tspan font-weight="600" fill="{INK}">1st Author</tspan> · IOS Press.</text>
<text class="sans" x="{ox+24}" y="140" font-size="13.5" fill="{INK_MID}">Federated Edge AI on MCU.</text>

<!-- Animated federated learning 4-node quantized aggregation -->
<g>
  <line class="flow" x1="{ox+38}" y1="172" x2="{ox+134}" y2="172" stroke="{INK_MUTE}" stroke-width="1.3"/>
  <line class="flow" x1="{ox+247}" y1="172" x2="{ox+151}" y2="172" stroke="{INK_MUTE}" stroke-width="1.3"/>
  <line class="flow" x1="{ox+84}" y1="159" x2="{ox+135}" y2="170" stroke="#B7B2A6" stroke-width="1.1"/>
  <line class="flow" x1="{ox+201}" y1="185" x2="{ox+150}" y2="174" stroke="#B7B2A6" stroke-width="1.1"/>

  <!-- Edge MCU nodes -->
  <rect x="{ox+24}" y="164" width="16" height="16" rx="4" fill="{INK}"/>
  <rect x="{ox+76}" y="153" width="12" height="12" rx="3" fill="#B7B2A6"/>
  <rect x="{ox+197}" y="179" width="12" height="12" rx="3" fill="#B7B2A6"/>
  <rect x="{ox+245}" y="164" width="16" height="16" rx="4" fill="{INK}"/>

  <!-- Central vermilion aggregator -->
  <circle class="ring" cx="{ox+142.6:.1f}" cy="172" r="10" fill="none" stroke="{VERMILION}" stroke-width="1.4"/>
  <circle cx="{ox+142.6:.1f}" cy="172" r="9" fill="{VERMILION}"/>
  <circle cx="{ox+142.6:.1f}" cy="172" r="3" fill="{PAPER}"/>
  <text class="mono" x="{ox+142.6:.1f}" y="198" font-size="8.5" text-anchor="middle" letter-spacing="1.2" fill="{INK_MUTE}">SR-6BIT · 4×–16×</text>
</g>
</svg>
"""


def render_pillar_systems() -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    ox = pillar_x_offset(2)
    w, h = 285.333, 214

    # 16-bar animated vector retrieval / latency spectrum
    heights = [10, 18, 13, 26, 20, 32, 16, 24, 34, 22, 15, 29, 19, 12, 23, 14]
    bars: list[str] = []
    for i, bh in enumerate(heights):
        bx = ox + 24 + i * 15
        by = 194 - bh
        fill = VERMILION if i in (5, 8, 11) else "#383842"
        if i in (3, 14):
            fill = "#D6D3CB"
        delay = i * 0.12
        dur = 1.8 + (i % 4) * 0.35
        bars.append(
            f'<rect class="eq" x="{bx:.1f}" y="{by}" width="9" height="{bh}" rx="2.5" fill="{fill}" '
            f'style="transform-origin:{bx+4.5:.1f}px 194px;animation-duration:{dur:.2f}s;animation-delay:{delay:.2f}s"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="293.333" height="226" viewBox="0 0 293.333 226" role="img" aria-label="03 Vision and IoT: under 10 ms. HackUDC 5th, HackUPC. CLIP plus FAISS and Edge CV.">
<title>03 / Vision &amp; IoT — Sub-10ms Retrieval</title>
<style>
{fonts}
.sans{{font-family:-apple-system,BlinkMacSystemFont,'Inter','Helvetica Neue',sans-serif}}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',monospace}}
.arr{{animation:nudge 2.8s ease-in-out infinite;animation-delay:.6s}}
.eq{{animation:eqBounce 2.2s ease-in-out infinite}}
@keyframes nudge{{0%,100%{{transform:translate(0,0)}}50%{{transform:translate(2px,-2px)}}}}
@keyframes eqBounce{{0%,100%{{transform:scaleY(1)}}50%{{transform:scaleY(.38)}}}}
</style>
<rect x="{ox+0.5:.1f}" y="0.5" width="{w-1:.3f}" height="{h-1}" rx="16" fill="{OBSIDIAN}" stroke="{OBSIDIAN_BORDER}" stroke-width="1"/>

<text class="mono" x="{ox+24}" y="34" font-size="10" font-weight="500" letter-spacing="1.7" fill="{OBSIDIAN_MUTE}">03 / VISION &amp; IOT</text>
<text class="mono arr" x="{ox+258}" y="35" font-size="14" text-anchor="end" fill="{OBSIDIAN_INK}">↗</text>

<text class="syne" x="{ox+23}" y="94" font-size="38" letter-spacing="-1.6" fill="{OBSIDIAN_INK}">&lt; 10 <tspan fill="{VERMILION}">ms</tspan></text>
<text class="sans" x="{ox+24}" y="121" font-size="13.5" fill="{OBSIDIAN_MUTE}"><tspan font-weight="600" fill="{OBSIDIAN_INK}">HackUDC 5th</tspan> · HackUPC.</text>
<text class="sans" x="{ox+24}" y="140" font-size="13.5" fill="{OBSIDIAN_MUTE}">CLIP + FAISS &amp; Edge CV.</text>

<!-- Animated vector similarity / latency spectrum -->
<g>{''.join(bars)}</g>
</svg>
"""


# ── Row 3: HEATMAP (880 x 244 + 12 gutter = 880 x 256) ───────────────────────
def render_heatmap(stats: dict[str, Any]) -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    weeks = stats["weeks"]
    level_fn = stats["level_fn"]

    # 53 weeks * 15px - 3px = 792px -> x0 = 44 (44px margin left & right)
    x0 = 44
    y0 = 96
    step = 15
    size = 12

    cells: list[str] = []
    month_labels: list[str] = []
    seen_months: set[str] = set()
    last_label_x = -100

    for wi, w in enumerate(weeks):
        x = x0 + wi * step
        days = w["contributionDays"]
        if days:
            ym = days[0]["date"][:7]
            if ym not in seen_months and x - last_label_x >= 46:
                seen_months.add(ym)
                m_idx = int(ym.split("-")[1])
                month_labels.append(
                    f'<text class="mono" x="{x}" y="218" font-size="9.5" font-weight="500" letter-spacing="1" fill="{INK_MUTE}">{MONTH_ABBR[m_idx]}</text>'
                )
                last_label_x = x
        for di, d in enumerate(days):
            c = int(d["contributionCount"])
            y = y0 + di * step
            fill = HEAT_COLORS[level_fn(c)]
            delay = 0.03 + wi * 0.010 + di * 0.008
            if c > 0:
                cells.append(
                    f'<rect class="cell" style="animation-delay:{delay:.2f}s" x="{x}" y="{y}" width="{size}" height="{size}" rx="2.8" fill="{fill}">'
                    f'<title>{d["date"]}: {c} contributions</title></rect>'
                )
            else:
                cells.append(
                    f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="2.8" fill="{fill}"/>'
                )

    # Legend cleanly on dedicated footer row (zero overlap with month labels!)
    legend: list[str] = [
        f'<text class="mono" x="44" y="246" font-size="9" font-weight="500" letter-spacing="1.2" fill="#9E998E">GITHUB GRAPHQL · AUTO-SYNCED AT 04:00 UTC</text>',
        f'<text class="mono" x="724" y="246" font-size="9.5" text-anchor="end" letter-spacing="1" fill="{INK_MUTE}">LESS</text>',
    ]
    for i, col in enumerate(HEAT_COLORS):
        lx = 732 + i * 14
        legend.append(f'<rect x="{lx}" y="236.5" width="10" height="10" rx="2.2" fill="{col}"/>')
    legend.append(
        f'<text class="mono" x="808" y="246" font-size="9.5" letter-spacing="1" fill="{INK_MUTE}">MORE</text>'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="278" viewBox="0 0 880 278" role="img" aria-label="Contribution graph: {stats['total']} contributions in the last year">
<title>Commit Ledger — {stats['total']} contributions</title>
<style>
{fonts}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',monospace}}
.cell{{transform-box:fill-box;transform-origin:center;animation:pop .36s cubic-bezier(.16,1,.3,1) both}}
@keyframes pop{{from{{opacity:.22;transform:scale(.76)}}to{{opacity:1;transform:scale(1)}}}}
</style>
<rect x="0.5" y="0.5" width="879" height="265" rx="16" fill="{PAPER}" stroke="{PAPER_BORDER}" stroke-width="1"/>

<!-- Header -->
<text class="mono" x="44" y="38" font-size="10" font-weight="500" letter-spacing="1.8" fill="{INK_MUTE}">COMMIT LEDGER · 52 WEEKS · REFRESHED DAILY</text>
<text class="syne" x="44" y="72" font-size="25" letter-spacing="-0.8" fill="{INK}">Every ship, <tspan fill="{VERMILION}">in vermilion</tspan></text>

<text class="syne" x="836" y="64" font-size="28" letter-spacing="-1" text-anchor="end" fill="{INK}">{stats['total']:,}</text>
<text class="mono" x="836" y="79" font-size="9.5" font-weight="500" letter-spacing="1.4" text-anchor="end" fill="{INK_MUTE}">CONTRIBUTIONS / YR</text>

<!-- Heatmap cells -->
<g>{''.join(cells)}</g>

<!-- Month axis -->
<g>{''.join(month_labels)}</g>

<!-- Footer divider & legend -->
<line x1="44" y1="229" x2="836" y2="229" stroke="{HAIRLINE}" stroke-width="1"/>
<g>{''.join(legend)}</g>
</svg>
"""


# ── Row 4: ACTIVITY BAR CHART + KPI STRIP (880 x 264 + 12 = 880 x 276) ───────
def render_activity(stats: dict[str, Any]) -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    months = stats["months"]
    max_val = max((v for _, v in months), default=1) or 1

    # 12 bars across x=44..836 (width 792): bar_w=44, gap=24 -> 12*44 + 11*24 = 792
    x0 = 44
    bar_w = 44
    gap = 24
    baseline_y = 222
    max_h = 84

    bars_svg: list[str] = []
    for i, (ym, val) in enumerate(months):
        bx = x0 + i * (bar_w + gap)
        m_lbl = MONTH_ABBR[int(ym.split("-")[1])]
        is_peak = ym == stats["peak_month_key"] and val > 0
        delay = 0.04 + i * 0.032

        if val > 0:
            bh = max(7, round((val / max_val) * max_h))
            by = baseline_y - bh
            fill = VERMILION if is_peak else "#19191E"
            val_fill = VERMILION if is_peak else INK_MID
            bars_svg.append(
                f'<rect class="bar" x="{bx}" y="{by}" width="{bar_w}" height="{bh}" rx="5" fill="{fill}" '
                f'style="transform-origin:{bx + bar_w/2:.1f}px {baseline_y}px;animation-delay:{delay:.2f}s">'
                f'<title>{ym}: {val} contributions</title></rect>'
            )
            bars_svg.append(
                f'<text class="mono fade" x="{bx + bar_w/2:.1f}" y="{by - 7}" font-size="10" font-weight="500" '
                f'text-anchor="middle" fill="{val_fill}" style="animation-delay:{delay + 0.08:.2f}s">{val}</text>'
            )
        else:
            bars_svg.append(
                f'<rect x="{bx}" y="{baseline_y - 3}" width="{bar_w}" height="3" rx="1.5" fill="#DDD8CB"/>'
            )

        lbl_fill = VERMILION if is_peak else INK_MUTE
        bars_svg.append(
            f'<text class="mono" x="{bx + bar_w/2:.1f}" y="{baseline_y + 20}" font-size="9.5" font-weight="500" '
            f'letter-spacing="0.8" text-anchor="middle" fill="{lbl_fill}">{m_lbl}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="276" viewBox="0 0 880 276" role="img" aria-label="12-month shipping cadence: {stats['total']} total contributions, peak month {stats['peak_month_label']} with {stats['peak_month_val']}">
<title>Shipping Cadence — 12-Month Velocity</title>
<style>
{fonts}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',monospace}}
.bar{{animation:barGrow .65s cubic-bezier(.16,1,.3,1) both}}
.fade{{animation:fadeIn .45s ease both}}
@keyframes barGrow{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}
@keyframes fadeIn{{from{{opacity:0}}to{{opacity:1}}}}
</style>
<rect x="0.5" y="0.5" width="879" height="263" rx="16" fill="{PAPER}" stroke="{PAPER_BORDER}" stroke-width="1"/>

<!-- Top 4-KPI Architectural Strip -->
<g>
  <text class="mono" x="44" y="38" font-size="9.5" font-weight="500" letter-spacing="1.6" fill="{INK_MUTE}">TOTAL / 12M</text>
  <text class="syne" x="44" y="76" font-size="32" letter-spacing="-1.2" fill="{INK}">{stats['total']:,}</text>

  <line x1="238" y1="28" x2="238" y2="82" stroke="{HAIRLINE}" stroke-width="1"/>
  <text class="mono" x="262" y="38" font-size="9.5" font-weight="500" letter-spacing="1.6" fill="{INK_MUTE}">PEAK MONTH</text>
  <text class="syne" x="262" y="76" font-size="32" letter-spacing="-1.2" fill="{VERMILION}">{stats['peak_month_label']} · {stats['peak_month_val']}</text>

  <line x1="494" y1="28" x2="494" y2="82" stroke="{HAIRLINE}" stroke-width="1"/>
  <text class="mono" x="518" y="38" font-size="9.5" font-weight="500" letter-spacing="1.6" fill="{INK_MUTE}">PEAK DAY</text>
  <text class="syne" x="518" y="76" font-size="32" letter-spacing="-1.2" fill="{INK}">{stats['peak_day_count']}</text>
  <text class="mono" x="572" y="74" font-size="10" font-weight="500" letter-spacing="1" fill="{INK_MUTE}">{stats['peak_day_fmt']}</text>

  <line x1="678" y1="28" x2="678" y2="82" stroke="{HAIRLINE}" stroke-width="1"/>
  <text class="mono" x="702" y="38" font-size="9.5" font-weight="500" letter-spacing="1.6" fill="{INK_MUTE}">ACTIVE / STREAK</text>
  <text class="syne" x="702" y="76" font-size="32" letter-spacing="-1.2" fill="{INK}">{stats['active_days']}<tspan font-size="18" fill="{INK_MUTE}">d</tspan></text>
  <text class="mono" x="782" y="74" font-size="10" font-weight="500" letter-spacing="0.8" fill="{INK_MUTE}">{stats['best_streak']}d RUN</text>
</g>

<line x1="44" y1="100" x2="836" y2="100" stroke="{HAIRLINE}" stroke-width="1"/>

<!-- Baseline + 12 monthly bars -->
<line x1="44" y1="{baseline_y}" x2="836" y2="{baseline_y}" stroke="#DDD8CB" stroke-width="1"/>
<g>{''.join(bars_svg)}</g>
</svg>
"""


# ── Row 5: 3x FLUSH REPO CARDS (293.333 x 176 + 12 gutter = 293.333 x 188) ───
def render_repo_card(
    col: int,
    tag: str,
    title: str,
    line1: str,
    line2: str,
    lang: str,
    lang_color: str,
    stars: int,
    fallback_badge: str,
) -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    ox = pillar_x_offset(col)
    w, h = 285.333, 176
    metric = f"★ {stars}" if stars > 0 else fallback_badge
    delay = col * 0.25

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="293.333" height="188" viewBox="0 0 293.333 188" role="img" aria-label="{esc(title)}: {esc(line1)} {esc(line2)}">
<title>{esc(title)}</title>
<style>
{fonts}
.sans{{font-family:-apple-system,BlinkMacSystemFont,'Inter','Helvetica Neue',sans-serif}}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',monospace}}
.arr{{animation:nudge 2.8s ease-in-out infinite;animation-delay:{delay:.2f}s}}
@keyframes nudge{{0%,100%{{transform:translate(0,0)}}50%{{transform:translate(2px,-2px)}}}}
</style>
<rect x="{ox+0.5:.1f}" y="0.5" width="{w-1:.3f}" height="{h-1}" rx="16" fill="{PAPER}" stroke="{PAPER_BORDER}" stroke-width="1"/>

<!-- Tag + corner arrow -->
<rect x="{ox+22}" y="24" width="7" height="7" rx="1.8" fill="{VERMILION}"/>
<text class="mono" x="{ox+36}" y="31" font-size="9.5" font-weight="500" letter-spacing="1.5" fill="{INK_MUTE}">{esc(tag)}</text>
<text class="mono arr" x="{ox+262}" y="32" font-size="14" text-anchor="end" fill="{INK}">↗</text>

<!-- Repo name -->
<text class="syne" x="{ox+22}" y="70" font-size="18.5" letter-spacing="-0.5" fill="{INK}">{esc(title)}</text>

<!-- Tight 2-line description -->
<text class="sans" x="{ox+22}" y="97" font-size="12.8" fill="{INK_MID}">{esc(line1)}</text>
<text class="sans" x="{ox+22}" y="115" font-size="12.8" fill="{INK_MID}">{esc(line2)}</text>

<!-- Footer divider + language & live stars/badge -->
<line x1="{ox+22}" y1="138" x2="{ox+262}" y2="138" stroke="{HAIRLINE}" stroke-width="1"/>
<circle cx="{ox+26.5}" cy="156.5" r="4" fill="{lang_color}"/>
<text class="mono" x="{ox+37}" y="160" font-size="10" font-weight="500" fill="{INK_MID}">{esc(lang)}</text>
<text class="mono" x="{ox+262}" y="160" font-size="10" font-weight="500" letter-spacing="0.6" text-anchor="end" fill="{VERMILION if stars > 0 else INK_MUTE}">{esc(metric)}</text>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, help="Optional cached GraphQL JSON file (for offline/local runs)")
    args = parser.parse_args()

    if args.data and args.data.exists():
        raw = json.loads(args.data.read_text(encoding="utf-8"))
        data = raw.get("data", raw)
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN is required (or pass --data <path>)")
        data = fetch_github_data(token)

    cal = data["user"]["contributionsCollection"]["contributionCalendar"]
    stats = compute_stats(cal)

    CARDS_DIR.mkdir(parents=True, exist_ok=True)

    (CARDS_DIR / "hero.svg").write_text(render_hero(stats), encoding="utf-8")
    (CARDS_DIR / "pillar-hardware.svg").write_text(render_pillar_hardware(), encoding="utf-8")
    (CARDS_DIR / "pillar-research.svg").write_text(render_pillar_research(), encoding="utf-8")
    (CARDS_DIR / "pillar-systems.svg").write_text(render_pillar_systems(), encoding="utf-8")
    (CARDS_DIR / "heatmap.svg").write_text(render_heatmap(stats), encoding="utf-8")
    (CARDS_DIR / "activity.svg").write_text(render_activity(stats), encoding="utf-8")

    r1 = data.get("r1") or {}
    r2 = data.get("r2") or {}
    r3 = data.get("r3") or {}

    (CARDS_DIR / "repo-monolith.svg").write_text(
        render_repo_card(
            col=0,
            tag="OS · HARDWARE",
            title="monolith-cinema-os",
            line1="1080p home-cinema OS, hw unlocker",
            line2="& :8080 PWA for 1 GB projectors.",
            lang=(r1.get("primaryLanguage") or {}).get("name", "Java"),
            lang_color=(r1.get("primaryLanguage") or {}).get("color", "#b07219"),
            stars=int(r1.get("stargazerCount") or 0),
            fallback_badge="v1.2.1",
        ),
        encoding="utf-8",
    )
    (CARDS_DIR / "repo-trashuq.svg").write_text(
        render_repo_card(
            col=1,
            tag="PAPER · EDGE AI",
            title="TrashUQ",
            line1="Quantized federated learning on",
            line2="Arduino UNO Q · CCIA 2026.",
            lang=(r2.get("primaryLanguage") or {}).get("name", "Python"),
            lang_color=(r2.get("primaryLanguage") or {}).get("color", "#3572A5"),
            stars=int(r2.get("stargazerCount") or 0),
            fallback_badge="IOS PRESS",
        ),
        encoding="utf-8",
    )
    (CARDS_DIR / "repo-visual.svg").write_text(
        render_repo_card(
            col=2,
            tag="VISION · RETRIEVAL",
            title="inditex-visual-search",
            line1="Sub-10ms Fashion-CLIP + YOLOv8",
            line2="+ FAISS search · HackUDC 5th.",
            lang="PyTorch",
            lang_color="#EE4C2C",
            stars=int(r3.get("stargazerCount") or 0),
            fallback_badge="TOP 5",
        ),
        encoding="utf-8",
    )

    print(
        f"Rendered 9 SVG cards -> {CARDS_DIR} "
        f"(total={stats['total']}, peak={stats['peak_month_label']}:{stats['peak_month_val']}, "
        f"active={stats['active_days']}d, streak={stats['best_streak']}d, "
        f"updated={dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')})"
    )


if __name__ == "__main__":
    main()
