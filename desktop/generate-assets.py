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
VERSION = "1.0.0-rc.3"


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


def frame(prefix: str = "", opacity: float = .88, mask: bool = False,
          offset: int = 0, radius: int = 16) -> str:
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
            edge_opacity = .23 if key.startswith("top") else .10
            border = (f'<g class="ColorScheme-Text" fill="currentColor" '
                      f'opacity="{edge_opacity}">{borders[key]}</g>')
        out.append(f'<g id="{p}{key}" transform="translate({offset},0)">'
                   f'<g {background} opacity="{1 if mask else opacity}">{shape}</g>{border}</g>')
    for direction in ("top", "bottom", "left", "right"):
        # A compact padding leaves 40px panels usable without reducing radius.
        margin = 6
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
    metadata(f"{root}/metadata.json", "aether-glass", "Aether Glass",
             "Glass surfaces with native compositor blur and static highlights",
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
               + frame(opacity=1 if opaque else .88) + "\n"
               + frame("mask", mask=True, offset=100) + "\n"
               + frame("floating", opacity=1 if opaque else .88, offset=200) + "\n"
               + shadows() + '\n<rect id="hint-stretch-borders" x="500" y="0" width="1" height="1"/>\n</svg>')
        prefixes = ("opaque/", "solid/") if opaque else ("",)
        for prefix in prefixes:
            for path in ("widgets/panel-background.svg", "widgets/background.svg",
                         "dialogs/background.svg", "widgets/tooltip.svg"):
                write(f"{root}/{prefix}{path}", svg)


def make_wallpaper() -> None:
    metadata("wallpapers/Aether/metadata.json", "Aether", "Aether — Stillwater",
             "Original static abstract wallpaper; no animation, timer or network activity",
             "Wallpaper/Images", "preferences-desktop-wallpaper")
    write("wallpapers/Aether/contents/images/3840x2160.svg", """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
<!-- Stillwater. Original Aether OS artwork. GPL-3.0-or-later. -->
<defs>
 <linearGradient id="sky" x1="0" y1="0" x2="1" y2="1">
  <stop stop-color="#091222"/><stop offset=".45" stop-color="#11243c"/>
  <stop offset="1" stop-color="#170f2b"/>
 </linearGradient>
 <radialGradient id="glow" cx=".3" cy=".24" r=".77">
  <stop stop-color="#4d7896" stop-opacity=".65"/><stop offset=".6" stop-color="#234367" stop-opacity=".15"/>
  <stop offset="1" stop-color="#0c1424" stop-opacity="0"/>
 </radialGradient>
 <linearGradient id="ribbon-back" x1=".2" y1="0" x2=".8" y2="1">
  <stop stop-color="#91aebc"/><stop offset=".25" stop-color="#5e8a9e"/>
  <stop offset=".58" stop-color="#254b67"/><stop offset="1" stop-color="#141b33"/>
 </linearGradient>
 <linearGradient id="ribbon-front" x1=".22" y1=".08" x2=".8" y2=".96">
  <stop stop-color="#b5c3c6"/><stop offset=".25" stop-color="#8d9fbb"/>
  <stop offset=".52" stop-color="#706a9e"/><stop offset=".76" stop-color="#393252"/>
  <stop offset="1" stop-color="#191a30"/>
 </linearGradient>
 <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1">
  <stop stop-color="#dcefff" stop-opacity=".7"/><stop offset=".48" stop-color="#b4cdf3" stop-opacity=".32"/>
  <stop offset="1" stop-color="#7e75a3" stop-opacity="0"/>
 </linearGradient>
 <linearGradient id="silk" x1="0" y1="0" x2="1" y2="1">
  <stop stop-color="#526b8b" stop-opacity="0"/><stop offset=".48" stop-color="#c6d6e0" stop-opacity=".32"/>
  <stop offset="1" stop-color="#1c263f" stop-opacity="0"/>
 </linearGradient>
 <radialGradient id="shade" cx=".52" cy=".42" r=".77">
  <stop offset=".35" stop-color="#02040b" stop-opacity="0"/>
  <stop offset="1" stop-color="#02040b" stop-opacity=".58"/>
 </radialGradient>
</defs>
<rect width="3840" height="2160" fill="url(#sky)"/>
<rect width="3840" height="2160" fill="url(#glow)"/>
<path d="M -300,1720 C 480,1940 260,530 1310,355 C 1970,245 1770,1620 2650,1520 C 3310,1440 3260,620 4160,560 L 4160,2300 L -300,2300 Z" fill="#050d1c" opacity=".4"/>
<path d="M -160,1650 C 510,1930 310,450 1300,300 C 1960,200 1840,1580 2710,1445 C 3310,1350 3260,490 4080,495 L 4080,2160 L -160,2160 Z" fill="url(#ribbon-back)"/>
<path d="M -160,1650 C 510,1930 310,450 1300,300 C 1960,200 1840,1580 2710,1445 C 3310,1350 3260,490 4080,495" fill="none" stroke="url(#edge)" stroke-width="3"/>
<path d="M -150,2100 C 630,2265 1200,820 2065,705 C 2780,610 2450,1800 3260,1700 C 3540,1665 3785,1515 4020,1510 L 4020,2260 L -150,2260 Z" fill="#12192b" opacity=".6"/>
<path d="M -150,2020 C 610,2220 1190,720 2035,640 C 2720,575 2500,1680 3260,1610 C 3540,1585 3785,1395 4020,1440 L 4020,2260 L -150,2260 Z" fill="url(#ribbon-front)"/>
<path d="M -150,2020 C 610,2220 1190,720 2035,640 C 2720,575 2500,1680 3260,1610 C 3540,1585 3785,1395 4020,1440" fill="none" stroke="url(#edge)" stroke-width="3"/>
<path d="M 400,2160 C 1175,1640 1470,710 2090,660 C 1880,770 1610,1370 1750,1790 C 1810,1970 1940,2080 2200,2160 Z" fill="url(#silk)"/>
<rect width="3840" height="2160" fill="url(#shade)"/>
</svg>
""")


def icon(name: str, color_a: str, color_b: str, glyph: str) -> None:
    write(f"icons/hicolor/scalable/apps/{name}.svg", f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
 <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{color_a}"/><stop offset="1" stop-color="{color_b}"/></linearGradient>
 <linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#ffffff" stop-opacity=".36"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient></defs>
 <rect x="8" y="10" width="112" height="112" rx="27" fill="#050b16" opacity=".22"/>
 <rect x="8" y="6" width="112" height="112" rx="27" fill="url(#g)"/>
 <rect x="9" y="7" width="110" height="110" rx="26" fill="none" stroke="url(#s)" stroke-width="2"/>
 <g fill="none" stroke="#ffffff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round">{glyph}</g>
</svg>''')


def make_icons() -> None:
    icon("aether", "#7bbaff", "#4968b2",
         '<path d="M 31,88 63,33 96,88 M 44,71 H 83"/><path d="M 52,88 H 75" stroke-opacity=".5"/>')
    icon("aether-control", "#90bce9", "#416b9a",
         '<path d="M 34,40 H 94 M 34,64 H 94 M 34,88 H 94" stroke-opacity=".55"/>'
         '<circle cx="53" cy="40" r="9" fill="#8bb6e3"/><circle cx="78" cy="64" r="9" fill="#6b96c5"/>'
         '<circle cx="47" cy="88" r="9" fill="#5b86b5"/>')
    icon("aether-power", "#57b99a", "#207064",
         '<rect x="29" y="43" width="65" height="42" rx="11"/><path d="M 102,56 V 72"/>'
         '<path d="M 65,48 52,66 H 67 L 59,81" stroke-width="5"/>')
    icon("aether-files", "#6db9ed", "#3c71bd",
         '<path d="M 29,50 V 42 Q 29,36 36,36 H 53 L 64,47 H 94 Q 100,47 100,55 V 86 Q 100,93 93,93 H 35 Q 28,93 28,86 V 56 Q 28,50 34,50 H 94"/>')
    icon("aether-monitor", "#78bcba", "#3b738d",
         '<rect x="25" y="30" width="78" height="60" rx="10"/><path d="M 40,65 H 50 L 59,48 69,74 78,59 H 88" stroke-width="5"/><path d="M 64,92 V 102 M 48,103 H 80"/>')
    icon("aether-store", "#948bcf", "#555a9b",
         '<path d="M 32,48 H 96 L 91,98 H 37 Z"/><path d="M 48,49 V 38 Q 48,22 64,22 Q 80,22 80,38 V 49"/><path d="M 51,71 62,82 79,63" stroke-width="5"/>')
    icon("aether-terminal", "#65717f", "#212c3c",
         '<path d="M 35,42 55,62 35,82 M 64,84 H 93"/>')
    icon("aether-gallery", "#d594bc", "#8d568c",
         '<rect x="28" y="29" width="72" height="70" rx="11"/><path d="M 30,87 52,65 66,78 80,61 98,80" stroke-width="5"/><circle cx="52" cy="48" r="7" fill="white" stroke="none"/>')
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


def make_aurorae() -> None:
    # An optional small native SVG decoration. Breeze remains the initial
    # decoration until the build's graphical smoke test enables this variant.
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


def main() -> None:
    make_color_schemes()
    make_glass()
    make_wallpaper()
    make_icons()
    make_icon_theme()
    make_aurorae()


if __name__ == "__main__":
    main()
