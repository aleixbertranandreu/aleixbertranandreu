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
OBSIDIAN_MUTE = "#96948C"
OBSIDIAN_LINE = "#23232A"

VERMILION = "#D9381E"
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
    nonzero = sorted(int(d["contributionCount"]) for d in days if int(d["contributionCount"]) > 0)

    if nonzero:
        q1 = max(1, nonzero[int(len(nonzero) * 0.25)])
        q2 = max(q1 + 1, nonzero[int(len(nonzero) * 0.55)])
        q3 = max(q2 + 1, nonzero[int(len(nonzero) * 0.82)])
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
        "level_fn": level,
    }


def esc(text: str) -> str:
    return html.escape(text, quote=True)


# ── 3D SDF Raymarched Halftone Torus Sculpture (Swiss Risograph Style) ───────
def _rot_xyz(x: float, y: float, z: float, ax: float, ay: float, az: float) -> tuple[float, float, float]:
    # Rotate around X
    cx, sx = math.cos(ax), math.sin(ax)
    y, z = y * cx - z * sx, y * sx + z * cx
    # Rotate around Y
    cy, sy = math.cos(ay), math.sin(ay)
    x, z = x * cy + z * sy, -x * sy + z * cy
    # Rotate around Z
    cz, sz = math.cos(az), math.sin(az)
    x, y = x * cz - y * sz, x * sz + y * cz
    return x, y, z


def _sd_sculpted_torus(px: float, py: float, pz: float) -> float:
    # Tilt torus cleanly for dramatic 3/4 architectural silhouette
    x, y, z = _rot_xyz(px, py, pz, 0.72, -0.46, 0.28)
    R = 0.96
    r = 0.39
    q_x = math.hypot(x, z) - R
    # Subtle sculptural harmonic fluting along the ring
    ang = math.atan2(z, x)
    tube_ang = math.atan2(y, q_x)
    flute = 0.022 * math.sin(3.0 * ang + 2.0 * tube_ang)
    return math.hypot(q_x, y) - (r + flute)


def _norm(px: float, py: float, pz: float) -> tuple[float, float, float]:
    e = 0.002
    dx = _sd_sculpted_torus(px + e, py, pz) - _sd_sculpted_torus(px - e, py, pz)
    dy = _sd_sculpted_torus(px, py + e, pz) - _sd_sculpted_torus(px, py - e, pz)
    dz = _sd_sculpted_torus(px, py, pz + e) - _sd_sculpted_torus(px, py, pz - e)
    l = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    return dx / l, dy / l, dz / l


def _build_halftone_torus() -> str:
    """Raymarch a 3D sculpted torus onto a crisp halftone dot matrix directly on archival paper."""
    cx, cy = 678.0, 186.0
    scale = 112.0  # pixels per world unit
    step = 7.4

    # Key light (upper-left-front) + Rim light (right-back)
    lx, ly, lz = -0.56, -0.62, 0.55
    ll = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ll, ly / ll, lz / ll

    rx, ry, rz = 0.78, 0.24, -0.58
    rl = math.sqrt(rx * rx + ry * ry + rz * rz)
    rx, ry, rz = rx / rl, ry / rl, rz / rl

    dots: list[str] = []
    # Minimal Swiss gallery corner registration crosshairs (pure negative space around torus)
    for rx_c, ry_c in [(512, 46), (838, 46), (512, 326)]:
        dots.append(
            f'<path d="M{rx_c-4} {ry_c}h8M{rx_c} {ry_c-4}v8" stroke="#D7D2C5" stroke-width="1"/>'
        )

    y_min, y_max = 36.0, 336.0
    x_min, x_max = 516.0, 840.0

    row = 0
    gy = y_min
    while gy <= y_max:
        # Staggered hexagonal halftone screen (Swiss offset lithography)
        x_off = (step * 0.5) if (row % 2 == 1) else 0.0
        gx = x_min + x_off
        while gx <= x_max:
            ux = (gx - cx) / scale
            uy = (gy - cy) / scale
            ox, oy, oz = ux * 0.92, uy * 0.92, 3.4
            dx, dy, dz = ux * 0.08, uy * 0.08, -1.0
            dl = math.sqrt(dx * dx + dy * dy + dz * dz)
            dx, dy, dz = dx / dl, dy / dl, dz / dl

            t = 0.0
            hit = False
            for _ in range(44):
                px = ox + dx * t
                py = oy + dy * t
                pz = oz + dz * t
                d = _sd_sculpted_torus(px, py, pz)
                if d < 0.004:
                    hit = True
                    break
                if t > 6.5:
                    break
                t += d

            if hit:
                nx, ny, nz = _norm(px, py, pz)
                diff = max(0.0, nx * lx + ny * ly + nz * lz)
                ndotv = max(0.0, -dx * nx - dy * ny - dz * nz)
                fresnel = (1.0 - ndotv) ** 2.2
                hx, hy, hz = lx - dx, ly - dy, lz - dz
                hl = math.sqrt(hx * hx + hy * hy + hz * hz) or 1.0
                spec = max(0.0, (nx * hx + ny * hy + nz * hz) / hl) ** 10.0
                # Cohesive Leica Vermilion specular highlight & rim ribbon
                vermilion_energy = 0.85 * spec + 0.52 * fresnel * max(0.0, nx * rx + ny * ry + nz * rz)

                darkness = 1.0 - (0.76 * diff + 0.24 * (1.0 - fresnel))
                darkness = max(0.08, min(1.0, darkness))

                phase = (math.atan2(gy - cy, gx - cx) + math.pi) / (2.0 * math.pi)
                delay = phase * 3.8

                if vermilion_energy > 0.36:
                    rad = 1.45 + min(1.75, (vermilion_energy - 0.36) * 3.1)
                    fill = VERMILION
                    cls = "dv"
                elif darkness > 0.56:
                    rad = 1.65 + (darkness - 0.56) * 3.45
                    fill = INK
                    cls = "dk"
                elif darkness > 0.30:
                    rad = 1.18 + (darkness - 0.30) * 1.95
                    fill = "#383632"
                    cls = "dm"
                else:
                    rad = 0.96 + darkness * 1.25
                    fill = "#8A8579"
                    cls = "dl"

                rad = min(3.15, rad)
                dots.append(
                    f'<circle class="{cls}" cx="{gx:.1f}" cy="{gy:.1f}" r="{rad:.2f}" fill="{fill}" '
                    f'style="animation-delay:{delay:.2f}s"/>'
                )
            gx += step
        gy += step * 0.866
        row += 1

    return "".join(dots)


# ── Card 1: HERO (880 x 380 + 12 gutter = 880 x 392) ─────────────────────────
def render_hero(stats: dict[str, Any]) -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    sculpture = _build_halftone_torus()

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="392" viewBox="0 0 880 392" role="img" aria-label="Aleix Bertran — Hardware, Edge AI, and minimalist software.">
<title>Aleix Bertran</title>
<style>
{fonts}
.sans{{font-family:-apple-system,BlinkMacSystemFont,'Inter','Helvetica Neue',sans-serif}}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',ui-monospace,SFMono-Regular,monospace}}
.rise{{animation:rise .62s cubic-bezier(.16,1,.3,1) both}}
.r1{{animation-delay:.04s}}.r2{{animation-delay:.12s}}.r3{{animation-delay:.20s}}.r4{{animation-delay:.28s}}
.live{{animation:livePulse 2.4s ease-in-out infinite}}
.dk{{animation:inkBreathe 5.2s ease-in-out infinite}}
.dm{{animation:midBreathe 5.2s ease-in-out infinite}}
.dl{{animation:litBreathe 5.2s ease-in-out infinite}}
.dv{{animation:rimPulse 4.2s ease-in-out infinite}}
@keyframes rise{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:translateY(0)}}}}
@keyframes livePulse{{0%,100%{{opacity:1}}50%{{opacity:.72}}}}
@keyframes inkBreathe{{0%,100%{{opacity:1}}50%{{opacity:.78}}}}
@keyframes midBreathe{{0%,100%{{opacity:.94}}50%{{opacity:.62}}}}
@keyframes litBreathe{{0%,100%{{opacity:.88}}50%{{opacity:.52}}}}
@keyframes rimPulse{{0%,100%{{opacity:1}}50%{{opacity:.58}}}}
</style>

<!-- Archival paper card -->
<rect x="0.5" y="0.5" width="879" height="379" rx="16" fill="{PAPER}" stroke="{PAPER_BORDER}" stroke-width="1"/>

<!-- Seamless 3D raymarched halftone torus directly on paper -->
<g>{sculpture}</g>
<text class="mono" x="838" y="352" font-size="8.5" font-weight="500" letter-spacing="1.4" text-anchor="end" fill="#A29D90">SDF TORUS · 41.62°N 0.62°E</text>

<!-- Top eyebrow -->
<g class="rise r1">
  <rect class="live" x="42" y="42" width="8" height="8" rx="2" fill="{VERMILION}"/>
  <text class="mono" x="59" y="50" font-size="10.5" font-weight="500" letter-spacing="1.9" fill="{INK_MUTE}">LLEIDA, ES · HARDWARE · AI · DESIGN</text>
</g>

<!-- Sculptural display name -->
<g class="rise r2">
  <text class="syne" x="40" y="148" font-size="78" letter-spacing="-3" fill="{INK}">Aleix</text>
  <text class="syne" x="40" y="216" font-size="78" letter-spacing="-3" fill="{INK}">Bertr<tspan fill="{VERMILION}">an</tspan></text>
</g>

<!-- Sharp personal 2-line manifesto -->
<g class="rise r3">
  <text class="sans" x="42" y="262" font-size="15.5" fill="{INK_MID}">Turning cheap silicon into <tspan fill="{INK}" font-weight="600">quiet software</tspan>.</text>
  <text class="sans" x="42" y="286" font-size="15.5" fill="{INK_MID}">Edge AI, hardware hacks, and obsessive craft.</text>
</g>

<!-- Hairline + clean personal ledger -->
<g class="rise r4">
  <line x1="42" y1="316" x2="462" y2="316" stroke="{HAIRLINE}" stroke-width="1"/>
  <text class="mono" x="42" y="342" font-size="10" font-weight="500" letter-spacing="1.2" fill="{INK_MUTE}">LLEIDAHACK<tspan fill="#B6B0A2">  ·  </tspan><tspan fill="{INK}">OPEN SOURCE</tspan><tspan fill="#B6B0A2">  ·  </tspan><tspan fill="{VERMILION}">{stats['total']} COMMITS / YR</tspan></text>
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

  <text class="mono" x="{ox+24}" y="34" font-size="10" font-weight="500" letter-spacing="1.7" fill="{VERMILION_SOFT}">01 / HARDWARE</text>
  <text class="mono arr" x="{ox+258}" y="35" font-size="14" text-anchor="end" fill="#FFFFFF">↗</text>

  <text class="syne" x="{ox+23}" y="94" font-size="42" letter-spacing="-1.6" fill="#FFFFFF">1080p</text>
  <text class="sans" x="{ox+24}" y="121" font-size="13.5" fill="#FFF3EF">Unlocked on <tspan font-weight="600" fill="#FFFFFF">1 GB RAM</tspan>.</text>
  <text class="sans" x="{ox+24}" y="140" font-size="13.5" fill="{VERMILION_SOFT}">33.5 MB home-cinema OS.</text>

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


def render_pillar_edge() -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    ox = pillar_x_offset(1)
    w, h = 285.333, 214
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="293.333" height="226" viewBox="0 0 293.333 226" role="img" aria-label="02 Edge AI: SR-6bit quantized federated learning on microcontrollers.">
<title>02 / Edge AI — TrashUQ</title>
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

<text class="mono" x="{ox+24}" y="34" font-size="10" font-weight="500" letter-spacing="1.7" fill="{INK_MUTE}">02 / EDGE AI</text>
<text class="mono arr" x="{ox+258}" y="35" font-size="14" text-anchor="end" fill="{INK}">↗</text>

<text class="syne" x="{ox+23}" y="94" font-size="38" letter-spacing="-1.6" fill="{INK}">SR-<tspan fill="{VERMILION}">6bit</tspan></text>
<text class="sans" x="{ox+24}" y="121" font-size="13.5" fill="{INK_MID}">Federated ML <tspan font-weight="600" fill="{INK}">squeezed</tspan></text>
<text class="sans" x="{ox+24}" y="140" font-size="13.5" fill="{INK_MID}">onto microcontrollers.</text>

<!-- Animated federated learning 4-node quantized aggregation -->
<g>
  <line class="flow" x1="{ox+38}" y1="172" x2="{ox+134}" y2="172" stroke="{INK_MUTE}" stroke-width="1.3"/>
  <line class="flow" x1="{ox+247}" y1="172" x2="{ox+151}" y2="172" stroke="{INK_MUTE}" stroke-width="1.3"/>
  <line class="flow" x1="{ox+84}" y1="159" x2="{ox+135}" y2="170" stroke="#B7B2A6" stroke-width="1.1"/>
  <line class="flow" x1="{ox+201}" y1="185" x2="{ox+150}" y2="174" stroke="#B7B2A6" stroke-width="1.1"/>

  <rect x="{ox+24}" y="164" width="16" height="16" rx="4" fill="{INK}"/>
  <rect x="{ox+76}" y="153" width="12" height="12" rx="3" fill="#B7B2A6"/>
  <rect x="{ox+197}" y="179" width="12" height="12" rx="3" fill="#B7B2A6"/>
  <rect x="{ox+245}" y="164" width="16" height="16" rx="4" fill="{INK}"/>

  <circle class="ring" cx="{ox+142.6:.1f}" cy="172" r="10" fill="none" stroke="{VERMILION}" stroke-width="1.4"/>
  <circle cx="{ox+142.6:.1f}" cy="172" r="9" fill="{VERMILION}"/>
  <circle cx="{ox+142.6:.1f}" cy="172" r="3" fill="{PAPER}"/>
  <text class="mono" x="{ox+142.6:.1f}" y="198" font-size="8.5" text-anchor="middle" letter-spacing="1.2" fill="{INK_MUTE}">4×–16× COMPRESSED</text>
</g>
</svg>
"""


def render_pillar_vision() -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    ox = pillar_x_offset(2)
    w, h = 285.333, 214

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

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="293.333" height="226" viewBox="0 0 293.333 226" role="img" aria-label="03 Vision: under 10 ms multimodal visual search with CLIP, YOLOv8, and FAISS.">
<title>03 / Vision — Sub-10ms Retrieval</title>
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

<text class="mono" x="{ox+24}" y="34" font-size="10" font-weight="500" letter-spacing="1.7" fill="{OBSIDIAN_MUTE}">03 / VISION</text>
<text class="mono arr" x="{ox+258}" y="35" font-size="14" text-anchor="end" fill="{OBSIDIAN_INK}">↗</text>

<text class="syne" x="{ox+23}" y="94" font-size="38" letter-spacing="-1.6" fill="{OBSIDIAN_INK}">&lt; 10 <tspan fill="{VERMILION}">ms</tspan></text>
<text class="sans" x="{ox+24}" y="121" font-size="13.5" fill="{OBSIDIAN_MUTE}"><tspan font-weight="600" fill="{OBSIDIAN_INK}">CLIP + YOLOv8</tspan> + FAISS.</text>
<text class="sans" x="{ox+24}" y="140" font-size="13.5" fill="{OBSIDIAN_MUTE}">Multimodal visual search.</text>

<g>{''.join(bars)}</g>
</svg>
"""


# ── Row 3: PERSONAL ASYMMETRIC BENTO (60% Obsidian Craft + 40% Paper Now) ────
def render_craft_card() -> str:
    """528 x 248 (card 522 x 236, 6px right gutter, 12px bottom gutter) -> width='60%'."""
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    rows = [
        ("01", "SILICON", "Android Internals · Linux · ESP32 · Arduino"),
        ("02", "MODELS", "PyTorch · CLIP · YOLO · Edge ML · FAISS"),
        ("03", "STACK", "Java · Python · TypeScript · Next.js · FastAPI"),
        ("04", "CREW", "LleidaHack · Hackathons · Late-Night Builds"),
    ]
    rows_svg: list[str] = []
    for idx, (num, key, val) in enumerate(rows):
        y = 92 + idx * 38
        if idx > 0:
            rows_svg.append(f'<line x1="32" y1="{y - 23}" x2="490" y2="{y - 23}" stroke="{OBSIDIAN_LINE}" stroke-width="1"/>')
        rows_svg.append(
            f'<text class="mono" x="32" y="{y}" font-size="10" font-weight="500" fill="{VERMILION}">{num}</text>'
            f'<text class="mono" x="62" y="{y}" font-size="10.5" font-weight="500" letter-spacing="1.4" fill="{OBSIDIAN_INK}">{key}</text>'
            f'<text class="sans" x="156" y="{y}" font-size="13" fill="{OBSIDIAN_MUTE}">{esc(val)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="528" height="248" viewBox="0 0 528 248" role="img" aria-label="Toolkit and Playground: Silicon, Models, Stack, Crew.">
<title>Toolkit &amp; Playground</title>
<style>
{fonts}
.sans{{font-family:-apple-system,BlinkMacSystemFont,'Inter','Helvetica Neue',sans-serif}}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',monospace}}
.sweep{{animation:sweep 5.5s ease-in-out infinite}}
@keyframes sweep{{0%,100%{{transform:translateX(0px);opacity:.35}}50%{{transform:translateX(398px);opacity:1}}}}
</style>
<rect x="0.5" y="0.5" width="521" height="235" rx="16" fill="{OBSIDIAN}" stroke="{OBSIDIAN_BORDER}" stroke-width="1"/>

<!-- Header -->
<text class="mono" x="32" y="38" font-size="10" font-weight="500" letter-spacing="1.8" fill="{OBSIDIAN_MUTE}">PLAYGROUND · TOOLKIT</text>
<text class="mono" x="490" y="38" font-size="9.5" font-weight="500" letter-spacing="1.4" text-anchor="end" fill="#686874">NO BLOAT</text>

<!-- Animated vermilion accent scanner along header rule -->
<line x1="32" y1="54" x2="490" y2="54" stroke="{OBSIDIAN_LINE}" stroke-width="1"/>
<rect class="sweep" x="32" y="53" width="60" height="2" rx="1" fill="{VERMILION}"/>

<!-- Spec rows -->
<g>{''.join(rows_svg)}</g>
</svg>
"""


def render_now_card() -> str:
    """352 x 248 (card 346 x 236 at x=6, 6px left gutter, 12px bottom gutter) -> width='40%'."""
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    ox = 6.0
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="352" height="248" viewBox="0 0 352 248" role="img" aria-label="Now in Lleida: Small silicon, sharp craft.">
<title>Now — Small silicon, sharp craft</title>
<style>
{fonts}
.sans{{font-family:-apple-system,BlinkMacSystemFont,'Inter','Helvetica Neue',sans-serif}}
.syne{{font-family:'Syne',-apple-system,sans-serif;font-weight:600}}
.mono{{font-family:'IBM Plex Mono',monospace}}
.live{{animation:livePulse 2.4s ease-in-out infinite}}
@keyframes livePulse{{0%,100%{{opacity:1}}50%{{opacity:.72}}}}
</style>
<rect x="{ox+0.5:.1f}" y="0.5" width="345" height="235" rx="16" fill="{PAPER}" stroke="{PAPER_BORDER}" stroke-width="1"/>

<!-- Header -->
<rect class="live" x="{ox+26}" y="30" width="7" height="7" rx="1.8" fill="{VERMILION}"/>
<text class="mono" x="{ox+41}" y="37" font-size="10" font-weight="500" letter-spacing="1.7" fill="{INK_MUTE}">NOW · LLEIDA</text>

<!-- Personal ethos headline -->
<text class="syne" x="{ox+26}" y="82" font-size="27" letter-spacing="-1.0" fill="{INK}">Small silicon,</text>
<text class="syne" x="{ox+26}" y="112" font-size="27" letter-spacing="-1.0" fill="{INK}">sharp <tspan fill="{VERMILION}">craft.</tspan></text>

<line x1="{ox+26}" y1="132" x2="{ox+320}" y2="132" stroke="{HAIRLINE}" stroke-width="1"/>

<!-- Personal quick signals -->
<text class="mono" x="{ox+26}" y="158" font-size="9.5" font-weight="500" letter-spacing="1.3" fill="{INK_MUTE}">BUILDING</text>
<text class="sans" x="{ox+108}" y="158" font-size="13" font-weight="600" fill="{INK}">Monolith Cinema OS</text>

<text class="mono" x="{ox+26}" y="185" font-size="9.5" font-weight="500" letter-spacing="1.3" fill="{INK_MUTE}">CREW</text>
<text class="sans" x="{ox+108}" y="185" font-size="13" fill="{INK_MID}">LleidaHack TechMeetings</text>

<text class="mono" x="{ox+26}" y="212" font-size="9.5" font-weight="500" letter-spacing="1.3" fill="{INK_MUTE}">INTO</text>
<text class="sans" x="{ox+108}" y="212" font-size="13" fill="{INK_MID}">1 GB limits · Edge AI · Type</text>
</svg>
"""


# ── Row 4: HEATMAP (880 x 266 + 12 gutter = 880 x 278) ───────────────────────
def render_heatmap(stats: dict[str, Any]) -> str:
    fonts = build_font_css(syne=True, mono_reg=True, mono_med=True)
    weeks = stats["weeks"]
    level_fn = stats["level_fn"]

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

    legend: list[str] = [
        f'<text class="mono" x="44" y="246" font-size="9" font-weight="500" letter-spacing="1.2" fill="#9E998E">GITHUB GRAPHQL · AUTO-SYNCED DAILY</text>',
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

<text class="mono" x="44" y="38" font-size="10" font-weight="500" letter-spacing="1.8" fill="{INK_MUTE}">COMMIT LEDGER · 52 WEEKS</text>
<text class="syne" x="44" y="72" font-size="25" letter-spacing="-0.8" fill="{INK}">Every ship, <tspan fill="{VERMILION}">in vermilion</tspan></text>

<text class="syne" x="836" y="64" font-size="28" letter-spacing="-1" text-anchor="end" fill="{INK}">{stats['total']:,}</text>
<text class="mono" x="836" y="79" font-size="9.5" font-weight="500" letter-spacing="1.4" text-anchor="end" fill="{INK_MUTE}">CONTRIBUTIONS / YR</text>

<g>{''.join(cells)}</g>
<g>{''.join(month_labels)}</g>

<line x1="44" y1="229" x2="836" y2="229" stroke="{HAIRLINE}" stroke-width="1"/>
<g>{''.join(legend)}</g>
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

<rect x="{ox+22}" y="24" width="7" height="7" rx="1.8" fill="{VERMILION}"/>
<text class="mono" x="{ox+36}" y="31" font-size="9.5" font-weight="500" letter-spacing="1.5" fill="{INK_MUTE}">{esc(tag)}</text>
<text class="mono arr" x="{ox+262}" y="32" font-size="14" text-anchor="end" fill="{INK}">↗</text>

<text class="syne" x="{ox+22}" y="70" font-size="18.5" letter-spacing="-0.5" fill="{INK}">{esc(title)}</text>

<text class="sans" x="{ox+22}" y="97" font-size="12.8" fill="{INK_MID}">{esc(line1)}</text>
<text class="sans" x="{ox+22}" y="115" font-size="12.8" fill="{INK_MID}">{esc(line2)}</text>

<line x1="{ox+22}" y1="138" x2="{ox+262}" y2="138" stroke="{HAIRLINE}" stroke-width="1"/>
<circle cx="{ox+26.5}" cy="156.5" r="4" fill="{lang_color}"/>
<text class="mono" x="{ox+37}" y="160" font-size="10" font-weight="500" fill="{INK_MID}">{esc(lang)}</text>
<text class="mono" x="{ox+262}" y="160" font-size="10" font-weight="500" letter-spacing="0.6" text-anchor="end" fill="{VERMILION if stars > 0 else INK_MUTE}">{esc(metric)}</text>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, help="Optional cached GraphQL JSON file")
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
    (CARDS_DIR / "pillar-edge.svg").write_text(render_pillar_edge(), encoding="utf-8")
    (CARDS_DIR / "pillar-vision.svg").write_text(render_pillar_vision(), encoding="utf-8")
    (CARDS_DIR / "craft.svg").write_text(render_craft_card(), encoding="utf-8")
    (CARDS_DIR / "now.svg").write_text(render_now_card(), encoding="utf-8")
    (CARDS_DIR / "heatmap.svg").write_text(render_heatmap(stats), encoding="utf-8")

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
            tag="EDGE AI · MCU",
            title="TrashUQ",
            line1="Quantized federated learning on",
            line2="Arduino UNO Q · MQTT & gRPC.",
            lang=(r2.get("primaryLanguage") or {}).get("name", "Python"),
            lang_color=(r2.get("primaryLanguage") or {}).get("color", "#3572A5"),
            stars=int(r2.get("stargazerCount") or 0),
            fallback_badge="EDGE ML",
        ),
        encoding="utf-8",
    )
    (CARDS_DIR / "repo-visual.svg").write_text(
        render_repo_card(
            col=2,
            tag="VISION · RETRIEVAL",
            title="inditex-visual-search",
            line1="Sub-10ms Fashion-CLIP + YOLOv8",
            line2="+ FAISS multimodal search.",
            lang="PyTorch",
            lang_color="#EE4C2C",
            stars=int(r3.get("stargazerCount") or 0),
            fallback_badge="TOP 5",
        ),
        encoding="utf-8",
    )

    print(
        f"Rendered 10 SVG cards -> {CARDS_DIR} "
        f"(total={stats['total']}, updated={dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')})"
    )


if __name__ == "__main__":
    main()
