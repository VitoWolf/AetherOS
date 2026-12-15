#!/usr/bin/env python3
"""Generate Aether's original, resolution-independent desktop artwork.

No external artwork, fonts or runtime image-generation service is used.  The
result is static SVG, so wallpaper and glass highlights never run animation
loops.  Re-running the generator produces identical files.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape

BASE = Path(__file__).resolve().parent / "share"
PROJECT = BASE.parents[1]
VERSION = (PROJECT / "VERSION").read_text(encoding="utf-8").strip()
VDS = json.loads((PROJECT / "design/vds-aether.json").read_text(encoding="utf-8"))


def channels(value: str) -> tuple[int, int, int]:
    return tuple(int(value[index:index + 2], 16) for index in (1, 3, 5))


def write(path: str, data: str) -> None:
    dest = BASE / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(data.rstrip() + "\n", encoding="utf-8")


def metadata(path: str, plugin_id: str, name: str, description: str,
             structure: str, icon: str = "aether") -> None:
    write(path, json.dumps({
        "KPackageStructure": structure,
        "KPlugin": {
            "Id": plugin_id, "Name": name, "Description": description,
            "Version": VERSION, "License": "GPL-3.0-or-later",
            "Authors": [{"Name": "Aether OS contributors"}], "Icon": icon,
        },
        "X-Plasma-API-Minimum-Version": "6.0",
    }, ensure_ascii=False, indent=2))


PALETTES = {
    # Native adaptation of Vito Design System's Aether preset. Selection uses
    # dark text on the pale Aether blue; light mode uses a deeper link colour
    # so small text remains readable on white.
    "Dark": {"name": "Aether · Midnight", "window": (25, 27, 35),
             "base": (16, 17, 22), "alternate": (30, 32, 42),
             "header": (25, 27, 35), "text": (245, 246, 250),
             "muted": (168, 173, 191), "button": (40, 43, 55),
             "accent": (123, 186, 255), "selection": (123, 186, 255),
             "selected": (16, 17, 22)},
    "Light": {"name": "Aether · Pearl", "window": (240, 242, 247),
              "base": (255, 255, 255), "alternate": (233, 236, 244),
              "header": (245, 246, 250), "text": (23, 26, 37),
              "muted": (80, 88, 107), "button": (230, 234, 243),
              "accent": (38, 99, 174), "selection": (38, 99, 174),
              "selected": (255, 255, 255)},
    "OLED": {"name": "Aether · OLED", "window": (4, 6, 9),
             "base": (0, 0, 0), "alternate": (12, 16, 22),
             "header": (8, 10, 15), "text": (245, 246, 250),
             "muted": (168, 173, 191), "button": (23, 26, 35),
             "accent": (123, 186, 255), "selection": (123, 186, 255),
             "selected": (16, 17, 22)},
}

# The versioned semantic token file is shared with the native applications.
# Header/alternate surfaces below are native Qt adaptations, not a second VDS
# palette that can drift independently from Control and Files.
for _key, _palette in PALETTES.items():
    _tokens = VDS["palettes"][_key.lower()]
    _palette.update({"base": channels(_tokens["background"]),
                     "window": channels(_tokens["surface"]),
                     "header": channels(_tokens["surface"]),
                     "text": channels(_tokens["text"]),
                     "muted": channels(_tokens["muted"]),
                     "accent": channels(VDS["accent_action_light"] if _key == "Light" else VDS["accent"]),
                     "selection": channels(VDS["accent_action_light"] if _key == "Light" else VDS["accent"])})


def rgb(value: tuple[int, int, int]) -> str:
    return ",".join(str(v) for v in value)


def make_color_schemes() -> None:
    for key, p in PALETTES.items():
        parts = ["# SPDX-License-Identifier: GPL-3.0-or-later\n",
                 f"[General]\nName={p['name']}\nColorScheme=Aether{key}\n",
                 "[KDE]\ncontrast=4\n",
                 "[ColorEffects:Disabled]\nColor=56,56,56\nColorAmount=0\n"
                 "ColorEffect=0\nContrastAmount=0.55\nContrastEffect=1\n"
                 "IntensityAmount=0.1\nIntensityEffect=0\n",
                 "[ColorEffects:Inactive]\nChangeSelectionColor=true\nColor=112,111,110\n"
                 "ColorAmount=0.025\nColorEffect=0\nContrastAmount=0.1\nContrastEffect=2\n"
                 "Enable=false\nIntensityAmount=0\nIntensityEffect=0\n"]
        groups = {
            "Window": (p["window"], p["alternate"], p["text"]),
            "View": (p["base"], p["alternate"], p["text"]),
            "Button": (p["button"], p["header"], p["text"]),
            "Selection": (p["selection"], p["selection"], p["selected"]),
            "Tooltip": (p["window"], p["alternate"], p["text"]),
            "Complementary": (PALETTES["Dark"]["window"], PALETTES["Dark"]["alternate"],
                              PALETTES["Dark"]["text"]),
            "Header": (p["header"], p["window"], p["text"]),
            "Header][Inactive": (p["window"], p["alternate"], p["muted"]),
        }
        for group, (bg, alt, fg) in groups.items():
            parts.append(f"[Colors:{group}]\n"
                         f"BackgroundNormal={rgb(bg)}\nBackgroundAlternate={rgb(alt)}\n"
                         f"ForegroundNormal={rgb(fg)}\nForegroundInactive={rgb(p['muted'])}\n"
                         f"ForegroundActive={rgb(p['accent'])}\nForegroundLink={rgb(p['accent'])}\n"
                         "ForegroundVisited=168,145,226\nForegroundNegative=239,99,114\n"
                         "ForegroundNeutral=224,167,74\nForegroundPositive=61,179,133\n"
                         f"DecorationFocus={rgb(p['accent'])}\nDecorationHover={rgb(p['accent'])}\n")
        parts.append(f"[WM]\nactiveBackground={rgb(p['header'])}\n"
                     f"activeForeground={rgb(p['text'])}\n"
                     f"inactiveBackground={rgb(p['window'])}\n"
                     f"inactiveForeground={rgb(p['muted'])}\n"
                     f"activeBlend={rgb(p['header'])}\ninactiveBlend={rgb(p['window'])}\n")
        write(f"color-schemes/Aether{key}.colors", "\n".join(parts))


STYLE = """<defs>
 <style id="current-color-scheme" type="text/css">
  .ColorScheme-Background { color:#191b23; }
  .ColorScheme-Text { color:#f5f6fa; }
  .ColorScheme-Highlight { color:#7bbaff; }
 </style>
 <linearGradient id="edge-top" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff" stop-opacity=".32"/>
  <stop offset="1" stop-color="#ffffff" stop-opacity=".08"/>
 </linearGradient>
 <radialGradient id="shadow-corner" cx="1" cy="1" r="1">
  <stop offset=".40" stop-color="#000000" stop-opacity=".24"/>
  <stop offset=".7" stop-color="#000000" stop-opacity=".10"/>
  <stop offset="1" stop-color="#000000" stop-opacity="0"/>
 </radialGradient>
 <linearGradient id="shadow-edge" x1="0" y1="1" x2="0" y2="0">
  <stop offset="0" stop-color="#000000" stop-opacity=".24"/>
  <stop offset=".55" stop-color="#000000" stop-opacity=".08"/>
  <stop offset="1" stop-color="#000000" stop-opacity="0"/>
 </linearGradient>
</defs>"""


def frame(prefix: str = "", opacity: float = .78, mask: bool = False,
          offset: int = 0, radius: int = 20, margin: int = 6) -> str:
    # All geometry is local to the same 64px frame. KSVG extracts named pieces.
    p = prefix + "-" if prefix else ""
    background = 'fill="#000000"' if mask else 'class="ColorScheme-Background" fill="currentColor"'
    r = radius
    c = 64 - r
    shapes = {
        "center": f'<rect x="{r}" y="{r}" width="{64 - 2*r}" height="{64 - 2*r}"/>',
        "top": f'<rect x="{r}" y="0" width="{64-2*r}" height="{r}"/>',
        "bottom": f'<rect x="{r}" y="{c}" width="{64-2*r}" height="{r}"/>',
        "left": f'<rect x="0" y="{r}" width="{r}" height="{64-2*r}"/>',
        "right": f'<rect x="{c}" y="{r}" width="{r}" height="{64-2*r}"/>',
        "topleft": f'<path d="M {r},0 A {r},{r} 0 0 0 0,{r} H {r} Z"/>',
        "topright": f'<path d="M {c},0 A {r},{r} 0 0 1 64,{r} H {c} Z"/>',
        "bottomleft": f'<path d="M 0,{c} A {r},{r} 0 0 0 {r},64 V {c} Z"/>',
        "bottomright": f'<path d="M 64,{c} A {r},{r} 0 0 1 {c},64 V {c} Z"/>',
    }
    # Filled one-pixel borders keep the same exact bounds as each slice. Qt's
    # stroked-path bounds include a half-pixel beyond a line's endpoint; when
    # KSVG stretches a 32px edge across a panel, that transparent fringe becomes
    # a visible multi-pixel gap at either end of the edge.
    borders = {
        "top": f'<rect x="{r}" y="0" width="{64-2*r}" height="1"/>',
        "bottom": f'<rect x="{r}" y="63" width="{64-2*r}" height="1"/>',
        "left": f'<rect x="0" y="{r}" width="1" height="{64-2*r}"/>',
        "right": f'<rect x="63" y="{r}" width="1" height="{64-2*r}"/>',
        "topleft": f'<path d="M {r},0 A {r},{r} 0 0 0 0,{r} H 1 A {r-1},{r-1} 0 0 1 {r},1 Z"/>',
        "topright": f'<path d="M {c},0 A {r},{r} 0 0 1 64,{r} H 63 A {r-1},{r-1} 0 0 0 {c},1 Z"/>',
        "bottomleft": f'<path d="M 0,{c} A {r},{r} 0 0 0 {r},64 V 63 A {r-1},{r-1} 0 0 1 1,{c} Z"/>',
        "bottomright": f'<path d="M 64,{c} A {r},{r} 0 0 1 {c},64 V 63 A {r-1},{r-1} 0 0 0 63,{c} Z"/>',
    }
    out = []
    for key, shape in shapes.items():
        border = ""
        if not mask and key in borders:
            edge_opacity = .18 if key.startswith("top") else .08
            border = (f'<g class="ColorScheme-Text" fill="currentColor" '
                      f'opacity="{edge_opacity}">{borders[key]}</g>')
        out.append(f'<g id="{p}{key}" transform="translate({offset},0)">'
                   f'<g {background} opacity="{1 if mask else opacity}">{shape}</g>{border}</g>')
    for direction in ("top", "bottom", "left", "right"):
        # A compact padding leaves 40px panels usable without reducing radius.
        out.append(f'<rect id="{p}hint-{direction}-margin" x="{offset}" y="80" '
                   f'width="{margin}" height="{margin}" fill="#ff00ff"/>')
    return "\n".join(out)


def shadows() -> str:
    out = []
    # Artwork bounds differ from those of the foreground deliberately: shadow
    # margins are requested below, without continuous blur shaders in SVG.
    shapes = {
        "topleft": '<rect x="0" y="0" width="24" height="24" fill="url(#shadow-corner)"/>',
        "topright": '<rect x="0" y="0" width="24" height="24" fill="url(#shadow-corner)" transform="translate(96,0) scale(-1,1)"/>',
        "bottomleft": '<rect x="0" y="0" width="24" height="24" fill="url(#shadow-corner)" transform="translate(0,96) scale(1,-1)"/>',
        "bottomright": '<rect x="0" y="0" width="24" height="24" fill="url(#shadow-corner)" transform="translate(96,96) scale(-1,-1)"/>',
        "top": '<rect x="24" y="0" width="48" height="24" fill="url(#shadow-edge)"/>',
        "bottom": '<rect x="24" y="0" width="48" height="24" fill="url(#shadow-edge)" transform="translate(0,96) scale(1,-1)"/>',
        "left": '<rect x="24" y="0" width="48" height="24" fill="url(#shadow-edge)" transform="translate(0,96) rotate(-90)"/>',
        "right": '<rect x="24" y="0" width="48" height="24" fill="url(#shadow-edge)" transform="translate(96,0) rotate(90)"/>',
        "center": '<rect x="24" y="24" width="48" height="48" fill="#000000" fill-opacity=".24"/>',
    }
    for key, shape in shapes.items():
        out.append(f'<g id="shadow-{key}" transform="translate(400,0)">{shape}</g>')
    for direction in ("top", "bottom", "left", "right"):
        out.append(f'<rect id="shadow-hint-{direction}-margin" x="400" y="110" '
                   'width="12" height="12" fill="#ff00ff"/>')
        out.append(f'<rect id="hint-{direction}-shadow" x="420" y="110" '
                   'width="12" height="12" fill="#ff00ff"/>')
    return "\n".join(out)


def make_glass() -> None:
    root = "plasma/desktoptheme/aether-glass"
    metadata(f"{root}/metadata.json", "aether-glass", "Aether · Crystal",
             "VITO DESIGN SYSTEM glass, native blur and an opaque low-power fallback",
             "Plasma/Theme")
    write(f"{root}/plasmarc", """[Settings]
FallbackTheme=default

[ContrastEffect]
enabled=false

[BlurBehindEffect]
enabled=true
""")
    for opaque in (False, True):
        svg = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<svg xmlns="http://www.w3.org/2000/svg" width="520" height="150" viewBox="0 0 520 150">\n'
               '<!-- Aether OS original nine-slice artwork. GPL-3.0-or-later. -->\n' + STYLE + "\n"
               + frame(opacity=1 if opaque else .78) + "\n"
               + frame("mask", mask=True, offset=100) + "\n"
               + frame("floating", opacity=1 if opaque else .78, offset=200) + "\n"
               + frame("mask-floating", mask=True, offset=300) + "\n"
               + shadows() + '\n<rect id="hint-stretch-borders" x="500" y="0" width="1" height="1"/>\n</svg>')
        prefixes = ("opaque/", "solid/") if opaque else ("",)
        for prefix in prefixes:
            for path in ("widgets/panel-background.svg", "widgets/background.svg",
                         "dialogs/background.svg", "widgets/tooltip.svg"):
                if path == "widgets/panel-background.svg":
                    # Attached menu bars have a compact flat edge. Floating
                    # docks retain one larger rounded material, not per-icon
                    # highlights layered over a second blurred frame.
                    panel_svg = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                        '<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="150" viewBox="0 0 1600 150">\n'
                        + STYLE + "\n" + frame(opacity=1 if opaque else .72, radius=6, margin=2) + "\n"
                        + frame("mask", mask=True, offset=100, radius=6, margin=2) + "\n"
                        + frame("floating", opacity=1 if opaque else .72, offset=200, radius=24, margin=10) + "\n"
                        + frame("mask-floating", mask=True, offset=300, radius=24, margin=10) + "\n"
                        # Plasma 6 uses directional prefixes for the real
                        # painted panel. Its floating prefix supplies margins.
                        + frame("north", opacity=1 if opaque else .64, offset=600, radius=6, margin=2) + "\n"
                        + frame("mask-north", mask=True, offset=700, radius=6, margin=2) + "\n"
                        + frame("south", opacity=1 if opaque else .72, offset=800, radius=24) + "\n"
                        + frame("mask-south", mask=True, offset=900, radius=24) + "\n"
                        + frame("west", opacity=1 if opaque else .72, offset=1000, radius=22) + "\n"
                        + frame("mask-west", mask=True, offset=1100, radius=22) + "\n"
                        + frame("east", opacity=1 if opaque else .72, offset=1200, radius=22) + "\n"
                        + frame("mask-east", mask=True, offset=1300, radius=22) + "\n"
                        + shadows() + '\n<rect id="hint-stretch-borders" x="500" y="0" width="1" height="1"/>\n</svg>')
                    write(f"{root}/{prefix}{path}", panel_svg)
                else:
                    write(f"{root}/{prefix}{path}", svg)
    solid = "plasma/desktoptheme/aether-solid"
    metadata(f"{solid}/metadata.json", "aether-solid", "Aether · Crystal Solid",
             "Opaque VITO DESIGN SYSTEM surfaces for reduced transparency and Ultra Endurance", "Plasma/Theme")
    write(f"{solid}/plasmarc", "[Settings]\nFallbackTheme=default\n\n[BlurBehindEffect]\nenabled=false\n\n[ContrastEffect]\nenabled=false\n")
    for path in ("widgets/panel-background.svg", "widgets/background.svg", "dialogs/background.svg", "widgets/tooltip.svg"):
        write(f"{solid}/{path}", (BASE / root / "opaque" / path).read_text(encoding="utf-8"))


def make_wallpaper() -> None:
    metadata("wallpapers/Aether/metadata.json", "Aether", "Aether — Prism",
             "Original static prism landscape. Resolution independent; no animated background.",
             "Wallpaper/Images", "preferences-desktop-wallpaper")
    write("wallpapers/Aether/contents/images/3840x2160.svg", '''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
<!-- Prism. Original Aether / VITO DESIGN SYSTEM artwork. GPL-3.0-or-later. -->
<defs>
 <linearGradient id="sky" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#b6c8ed"/><stop offset=".42" stop-color="#ebdcec"/><stop offset="1" stop-color="#d5e8ff"/></linearGradient>
 <radialGradient id="horizon" cx=".77" cy=".07" r=".77"><stop stop-color="#fff5da"/><stop offset=".45" stop-color="#f9decf" stop-opacity=".5"/><stop offset="1" stop-color="#e4daf5" stop-opacity="0"/></radialGradient>
 <linearGradient id="violet" x1=".2" y1="0" x2=".8" y2="1"><stop stop-color="#f5d1f6"/><stop offset=".16" stop-color="#bcb1ef"/><stop offset=".52" stop-color="#6c7ad9"/><stop offset="1" stop-color="#303f9b"/></linearGradient>
 <linearGradient id="blue" x1=".1" y1="0" x2=".9" y2="1"><stop stop-color="#d0e9fb"/><stop offset=".17" stop-color="#83b7e9"/><stop offset=".52" stop-color="#337bcc"/><stop offset="1" stop-color="#163e88"/></linearGradient>
 <linearGradient id="ice" x1="0" y1=".2" x2="1" y2=".7"><stop stop-color="#e1f4ff"/><stop offset=".22" stop-color="#c6e1f4"/><stop offset=".57" stop-color="#88badd"/><stop offset="1" stop-color="#3376b8"/></linearGradient>
 <linearGradient id="pearl" x1="0" y1="0" x2=".9" y2=".9"><stop stop-color="#ffebd4"/><stop offset=".27" stop-color="#efdaf5"/><stop offset=".56" stop-color="#c5bfef"/><stop offset="1" stop-color="#859bda"/></linearGradient>
 <linearGradient id="pearl-edge" x1=".15" y1="0" x2=".8" y2="1"><stop stop-color="#fffaf3" stop-opacity=".95"/><stop offset=".6" stop-color="#e0e9ff" stop-opacity=".4"/><stop offset="1" stop-color="#d6e5ff" stop-opacity=".05"/></linearGradient>
 <linearGradient id="peach" x1=".2" y1="0" x2=".7" y2="1"><stop stop-color="#fff1dc"/><stop offset=".28" stop-color="#f6cfca"/><stop offset=".58" stop-color="#d994b8"/><stop offset="1" stop-color="#826ab1"/></linearGradient>
 <radialGradient id="bloom" cx=".9" cy=".08" r=".75"><stop stop-color="#fff8e9" stop-opacity=".7"/><stop offset=".55" stop-color="#fff8f4" stop-opacity=".04"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>
</defs>
<rect width="3840" height="2160" fill="url(#sky)"/>
<rect width="3840" height="2160" fill="url(#horizon)"/>
<path d="M -300,1680 C 300,1550 360,1370 820,600 C 1040,230 1340,120 1610,430 C 1930,800 1760,1090 2170,1500 C 2470,1800 3260,1810 4100,1450 L 4100,2300 H -300 Z" fill="url(#violet)"/>
<path d="M -300,1680 C 300,1550 360,1370 820,600 C 1040,230 1340,120 1610,430 C 1930,800 1760,1090 2170,1500" fill="none" stroke="url(#pearl-edge)" stroke-width="3"/>
<path d="M -200,1970 C 660,2070 1060,1790 1620,1010 C 2120,310 2430,90 2960,370 C 3470,640 3330,1180 4060,1350 L 4060,2300 H -200 Z" fill="#344c9e" opacity=".1"/>
<path d="M -200,1900 C 660,2000 1060,1720 1620,940 C 2120,240 2430,20 2960,300 C 3470,570 3330,1110 4060,1280 L 4060,2300 H -200 Z" fill="url(#ice)"/>
<path d="M -200,1900 C 660,2000 1060,1720 1620,940 C 2120,240 2430,20 2960,300 C 3470,570 3330,1110 4060,1280" fill="none" stroke="url(#pearl-edge)" stroke-width="4"/>
<path d="M 400,2300 C 1160,1740 1330,1890 2060,1460 C 2510,1200 2700,430 3170,340 C 3420,290 3780,480 4060,550 L 4060,2300 Z" fill="url(#blue)"/>
<path d="M 400,2300 C 1160,1740 1330,1890 2060,1460 C 2510,1200 2700,430 3170,340 C 3420,290 3780,480 4060,550" fill="none" stroke="url(#pearl-edge)" stroke-width="3"/>
<path d="M -120,2200 C 870,2120 1330,1660 1830,990 C 2110,620 2330,470 2610,570 C 2900,680 2810,1200 3320,1560 C 3510,1695 3810,1730 4060,1680 L 4060,2300 Z" fill="url(#pearl)"/>
<path d="M -120,2200 C 870,2120 1330,1660 1830,990 C 2110,620 2330,470 2610,570 C 2900,680 2810,1200 3320,1560 C 3510,1695 3810,1730 4060,1680" fill="none" stroke="url(#pearl-edge)" stroke-width="4"/>
<path d="M 1320,2300 C 1620,1920 1950,1900 2400,1560 C 2750,1300 2930,970 3280,1030 C 3580,1085 3710,1400 4060,1470 L 4060,2300 Z" fill="url(#peach)"/>
<path d="M 1320,2300 C 1620,1920 1950,1900 2400,1560 C 2750,1300 2930,970 3280,1030 C 3580,1085 3710,1400 4060,1470" fill="none" stroke="url(#pearl-edge)" stroke-width="4"/>
<rect width="3840" height="2160" fill="url(#bloom)"/>
</svg>''')


def icon(name: str, color_a: str, color_b: str, glyph: str) -> None:
    write(f"icons/hicolor/scalable/apps/{name}.svg", f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
 <defs><linearGradient id="g" x1=".2" y1="0" x2=".8" y2="1"><stop stop-color="{color_a}"/><stop offset="1" stop-color="{color_b}"/></linearGradient>
 <linearGradient id="s" x1="0" y1="0" x2=".2" y2="1"><stop stop-color="#ffffff" stop-opacity=".85"/><stop offset=".48" stop-color="#ffffff" stop-opacity=".13"/><stop offset="1" stop-color="#ffffff" stop-opacity=".28"/></linearGradient>
 <radialGradient id="light" cx=".25" cy="0" r=".92"><stop stop-color="#ffffff" stop-opacity=".42"/><stop offset=".55" stop-color="#ffffff" stop-opacity=".02"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient></defs>
 <rect x="9" y="12" width="110" height="110" rx="28" fill="#17223e" opacity=".12"/>
 <rect x="9" y="8" width="110" height="110" rx="28" fill="url(#g)"/>
 <rect x="9" y="8" width="110" height="110" rx="28" fill="url(#light)"/>
 <rect x="10" y="9" width="108" height="108" rx="27" fill="none" stroke="url(#s)" stroke-width="1.5"/>
 <g fill="none" stroke="#ffffff" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">{glyph}</g>
</svg>''')


def make_icons() -> None:
    icon("aether", "#a5d7ff", "#4a68dc",
         '<path d="M 29,91 58,35 Q 64,24 70,35 L 99,91 H 82 L 64,54 45,91 Z" fill="#ffffff" stroke="none"/>'
         '<path d="M 56,78 H 73 L 80,91 H 49 Z" fill="#ffffff" fill-opacity=".55" stroke="none"/>')
    icon("aether-control", "#d8e2f2", "#788eac",
         '<rect x="29" y="34" width="70" height="12" rx="6" fill="#405673" stroke="none"/>'
         '<rect x="29" y="58" width="70" height="12" rx="6" fill="#405673" stroke="none"/>'
         '<rect x="29" y="82" width="70" height="12" rx="6" fill="#405673" stroke="none"/>'
         '<circle cx="52" cy="40" r="11" fill="#f3f8ff" stroke-width="1"/>'
         '<circle cx="79" cy="64" r="11" fill="#f3f8ff" stroke-width="1"/>'
         '<circle cx="48" cy="88" r="11" fill="#f3f8ff" stroke-width="1"/>')
    icon("aether-power", "#8ee0bb", "#1c9a7c",
         '<rect x="29" y="43" width="65" height="42" rx="11"/><path d="M 102,56 V 72"/>'
         '<path d="M 65,48 52,66 H 67 L 59,81" stroke-width="5"/>')
    icon("aether-files", "#9bddff", "#2d7ddd",
         '<path d="M 28,46 V 39 Q 28,33 35,33 H 53 L 64,44 H 95 Q 101,44 101,51 V 86 Q 101,94 93,94 H 35 Q 27,94 27,86 Z" fill="#f6fbff" stroke="none" fill-opacity=".95"/>'
         '<rect x="27" y="50" width="74" height="44" rx="8" fill="#b9e8ff" stroke="none"/>'
         '<path d="M 37,59 H 92" stroke="#ffffff" stroke-opacity=".65" stroke-width="2"/>'
         '<path d="M 55,75 H 73" stroke="#5d9bd0" stroke-width="4"/>')
    icon("aether-monitor", "#8ce9d3", "#3296a7",
         '<rect x="25" y="30" width="78" height="60" rx="10"/><path d="M 40,65 H 50 L 59,48 69,74 78,59 H 88" stroke-width="5"/><path d="M 64,92 V 102 M 48,103 H 80"/>')
    icon("aether-store", "#a6bdff", "#655cce",
         '<path d="M 32,48 H 96 L 91,98 H 37 Z"/><path d="M 48,49 V 38 Q 48,22 64,22 Q 80,22 80,38 V 49"/><path d="M 51,71 62,82 79,63" stroke-width="5"/>')
    icon("aether-terminal", "#7c8b9b", "#26364d",
         '<path d="M 35,42 55,62 35,82 M 64,84 H 93"/>')
    icon("aether-gallery", "#f7b8d7", "#b36bb2",
         '<rect x="27" y="31" width="74" height="65" rx="10" fill="#fcf3fc" stroke="none"/>'
         '<path d="M 29,87 50,64 Q 53,61 56,65 L 68,78 82,61 Q 85,58 89,63 L 99,77 V 86 Q 99,94 91,94 H 36 Q 29,94 29,87 Z" fill="#8d64ad" stroke="none"/>'
         '<circle cx="49" cy="49" r="7" fill="#e9bb75" stroke="none"/>')
    icon("aether-storage", "#9baac0", "#586a85",
         '<rect x="29" y="29" width="70" height="73" rx="12"/><circle cx="64" cy="57" r="17"/><path d="M 64,57 81,70 M 44,89 H 65 M 84,89 H 85" stroke-width="5"/>')
    icon("aether-search", "#80bacb", "#52699f",
         '<circle cx="56" cy="54" r="23"/><path d="M 74,73 96,95"/>')
    icon("aether-update", "#80b4d7", "#446c9d",
         '<path d="M 94,51 A 32,32 0 0 0 39,39 L 29,51 M 29,51 V 31 M 29,51 H 49 M 34,77 A 32,32 0 0 0 89,89 L 99,77 M 99,77 V 97 M 99,77 H 79" stroke-width="6"/>')
    icon("aether-appearance", "#a69bdf", "#6661ab",
         '<circle cx="64" cy="64" r="32"/><path d="M 64,32 A 32,32 0 0 1 64,96 Z" fill="#ffffff" fill-opacity=".4" stroke-width="4"/>')
    icon("aether-recovery", "#70b5c7", "#3e6f98",
         '<path d="M 30,55 A 35,35 0 1 1 31,81 M 30,55 V 32 M 30,55 H 52" stroke-width="6"/>'
         '<path d="M 65,44 V 65 L 80,76" stroke-width="6"/>')
    icon("aether-gaming", "#a796ed", "#6265a9",
         '<path d="M 44,44 H 84 Q 94,44 98,58 L 105,84 Q 109,101 94,92 L 79,81 H 49 L 34,92 Q 19,101 23,84 L 30,58 Q 34,44 44,44 Z" stroke-width="5"/>'
         '<path d="M 43,55 V 74 M 34,64 H 52" stroke-width="5"/><circle cx="83" cy="58" r="3" fill="white"/><circle cx="92" cy="69" r="3" fill="white"/>')
    icon("aether-launchpad", "#edf1ff", "#aebbd7",
         ''.join(f'<rect x="{x}" y="{y}" width="18" height="18" rx="5" fill="{color}" stroke="none"/>'
                 for x, y, color in [(31,31,'#598ce3'),(55,31,'#84bcdb'),(79,31,'#7ebd9c'),
                                     (31,55,'#ac91db'),(55,55,'#dc9ec8'),(79,55,'#e2b38b'),
                                     (31,79,'#75a4c4'),(55,79,'#8294c9'),(79,79,'#88bdaf')]))


def make_aurorae() -> None:
    # Lightweight native SVG window chrome; no script or animation loop.
    for variant, palette in PALETTES.items():
        name = f"Aether{variant}"
        folder = f"aurorae/themes/{name}"
        write(f"{folder}/metadata.desktop", f"""[Desktop Entry]
Name=Aether · {variant}
Comment=Original rounded Aether decoration
X-KDE-PluginInfo-Name={name}
X-KDE-PluginInfo-Author=Aether OS contributors
X-KDE-PluginInfo-Version={VERSION}
X-KDE-PluginInfo-License=GPL-3.0-or-later
""")
        write(f"{folder}/{name}rc", f"""[General]
TitleAlignment=Center
TitleVerticalAlignment=Center
Animation=0
ActiveTextColor={rgb(palette['text'])},255
InactiveTextColor={rgb(palette['muted'])},255
UseTextShadow=false
LeftButtons=XIA
RightButtons=
Shadow=false

[Layout]
BorderLeft=1
BorderRight=1
BorderBottom=5
TitleEdgeTop=6
TitleEdgeBottom=5
TitleEdgeLeft=12
TitleEdgeRight=12
TitleEdgeTopMaximized=0
TitleEdgeBottomMaximized=0
TitleEdgeLeftMaximized=6
TitleEdgeRightMaximized=6
TitleBorderLeft=10
TitleBorderRight=10
TitleHeight=24
ButtonWidth=18
ButtonHeight=18
ButtonSpacing=7
ButtonMarginTop=3
PaddingTop=0
PaddingBottom=0
PaddingLeft=0
PaddingRight=0
""")
        bg = "#" + "".join(f"{v:02x}" for v in palette["header"])
        style = STYLE.replace("#191b23", bg)
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="280" height="100">' + style
               + frame("decoration", opacity=1, radius=12)
               + frame("decoration-inactive", opacity=1, offset=100, radius=12)
               + f'<rect id="decoration-maximized-center" x="200" y="0" width="64" height="64" fill="{bg}"/>'
               + '</svg>')
        write(f"{folder}/decoration.svg", svg)
        for button, color, shape in (
            ("close", "#ec6a6b", '<path d="M 6,6 12,12 M 6,12 12,6"/>'),
            ("minimize", "#e5b459", '<path d="M 5,9 H 13"/>'),
            ("maximize", "#6eb98b", '<path d="M 5,9 H 13 M 9,5 V 13"/>'),
            ("restore", "#6eb98b", '<path d="M 5,8 H 10 V 13 M 13,10 V 5 H 8"/>'),
            ("alldesktops", "#8da8cb", '<path d="M 5,5 H 13 V 13 H 5 Z"/>'),
            ("keepabove", "#8da8cb", '<path d="M 5,11 9,7 13,11"/>'),
            ("keepbelow", "#8da8cb", '<path d="M 5,7 9,11 13,7"/>'),
            ("shade", "#8da8cb", '<path d="M 5,7 H 13 M 5,11 H 13"/>'),
            ("help", "#8da8cb", '<path d="M 7,6 Q 11,4 11,7 Q 11,9 9,9 V 10 M 9,13 H 9.1"/>'),
            ("appmenu", "#8da8cb", '<path d="M 5,5 H 13 M 5,9 H 13 M 5,13 H 13"/>'),
        ):
            groups = []
            for i, state in enumerate(("active", "inactive", "hover", "hover-inactive",
                                      "pressed", "pressed-inactive", "deactivated", "deactivated-inactive")):
                fill = "#7b8390" if state in ("inactive", "deactivated", "deactivated-inactive") else color
                glyph_opacity = "0" if state == "active" else ".65"
                opacity = ".45" if state.startswith("deactivated") else "1"
                groups.append(f'<g id="{state}-center" transform="translate({i*20},0)" opacity="{opacity}">'
                              '<rect x="0" y="0" width="18" height="18" fill="#000000" fill-opacity="0"/>'
                              f'<circle cx="9" cy="9" r="7" fill="{fill}"/>'
                              f'<g stroke="#162030" stroke-width="1.4" fill="none" stroke-linecap="round" '
                              f'stroke-linejoin="round" opacity="{glyph_opacity}">{shape}</g></g>')
            write(f"{folder}/{button}.svg", '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="18">'
                  + "".join(groups) + "</svg>")


def make_icon_theme() -> None:
    """A small native icon overlay; Breeze supplies the remaining thousands.

    Existing upstream desktop IDs remain intact, so task grouping and file
    associations are not replaced with duplicate application launchers.
    """
    write("icons/Aether/index.theme", """[Icon Theme]
Name=Aether
Comment=Aether application icons with the complete Breeze fallback
Inherits=breeze,hicolor
FollowsColorScheme=true
Directories=scalable/apps

[scalable/apps]
Size=48
MinSize=16
MaxSize=512
Type=Scalable
Context=Applications
""")
    aliases = {
        "aether-files": ("org.kde.dolphin", "system-file-manager"),
        "aether-gallery": ("org.kde.gwenview",),
        "aether-terminal": ("org.kde.konsole", "utilities-terminal"),
        "aether-store": ("plasmadiscover", "org.kde.discover"),
        "aether-monitor": ("org.kde.plasma-systemmonitor",),
    }
    for source, names in aliases.items():
        artwork = (BASE / f"icons/hicolor/scalable/apps/{source}.svg").read_text(encoding="utf-8")
        for name in names:
            write(f"icons/Aether/scalable/apps/{name}.svg", artwork)


def make_greeter_tokens() -> None:
    light = VDS["palettes"]["light"]
    write("sddm/themes/aether/VdsColors.qml", """/* SPDX-License-Identifier: GPL-3.0-or-later
 * Generated from design/vds-aether.json; no duplicate editable palette.
 */
import QtQuick
QtObject {
""" + "\n".join(f'    readonly property color {name}: "{color}"'
                       for name, color in {"background": light["background"], "surface": light["surface"],
                                           "text": light["text"], "muted": light["muted"],
                                           "accent": VDS["accent_action_light"]}.items()) + "\n}\n")


def main() -> None:
    make_color_schemes()
    make_glass()
    make_wallpaper()
    make_icons()
    make_icon_theme()
    make_aurorae()
    make_greeter_tokens()


if __name__ == "__main__":
    main()
