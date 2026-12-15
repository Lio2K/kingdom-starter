#!/usr/bin/env python3
"""Draws every image of the repo with code, in the Lio2K kit language: black, dot matrix, 7-segment LEDs, one red LED.

    python3 assets/make_assets.py                # runs the test suite first: the header shows the real count
    python3 assets/make_assets.py --tests 92/92  # skip the run (only if you have just run the suite)
    python3 assets/make_assets.py --no-raster    # only the SVGs (no Chrome or ffmpeg needed)

The README images (header, cards, steps, demo, signature) are WEBP/PNG made by raster.py with headless Chrome and
ffmpeg from the drawings below: GitHub's mobile app shows a broken image for an SVG header inside <picture>.

No chrome, no stickers, no drawings: dots, segments, bars and one hand-written signature.
Outputs (es/en where there is text):
  banner[-still][.es].svg         header 1280x400: "kingdom-starter" in dots, LED panel (tests, version, deps),
                                  an inventory label with a real Code 128 and the only red LED ("running")
  banner-mobile[-still][.es].svg  the same at 720x600 for narrow screens (<picture> in the README)
  badge-*.svg                     monochrome kit badges (label in mono, value in LED or dot matrix)
  steps.{en,es}.svg, demo.{en,es}.svg
  sticker-signature.svg           "Lio" by hand, drawn in 1.5 s (the name stays: the web serves it)
Animations are CSS inside the SVG (GitHub runs no JS); every animated file stops under prefers-reduced-motion and has
a still twin. It also puts Archivo and the dot-matrix logo into web/index.html. Deterministic, stdlib only.
"""
import base64
import random
import re
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FONTS = HERE / "fonts"
VERSION = "0.1.0"
NEGRO, CARBON, LINEA, GRIS, BLANCO, ROJO = "#000000", "#0C0C0C", "#1F1F1F", "#9A9A9A", "#F2F2EF", "#FF2A1F"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"
SANS = "system-ui,-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
EASE = "cubic-bezier(.2,.8,.2,1)"
FACES = {"archivo-400": ("Archivo", 400), "archivo-600": ("Archivo", 600)}

# ---------------------------------------------------------------- dot matrix 5x7 (+1 descender row), the kit's font
F = {
    "a": "00000 00000 01110 00001 01111 10001 01111", "b": "10000 10000 10110 11001 10001 10001 11110",
    "c": "00000 00000 01110 10000 10000 10001 01110", "d": "00001 00001 01101 10011 10001 10001 01111",
    "e": "00000 00000 01110 10001 11111 10000 01110", "f": "00110 01001 01000 11100 01000 01000 01000",
    "g": "00000 00000 01111 10001 10001 01111 00001 01110", "h": "10000 10000 10110 11001 10001 10001 10001",
    "i": "00100 00000 01100 00100 00100 00100 01110", "k": "10000 10000 10010 10100 11000 10100 10010",
    "l": "01100 00100 00100 00100 00100 00100 01110", "m": "00000 00000 11010 10101 10101 10001 10001",
    "n": "00000 00000 10110 11001 10001 10001 10001", "o": "00000 00000 01110 10001 10001 10001 01110",
    "p": "00000 00000 11110 10001 10001 11110 10000 10000", "r": "00000 00000 10110 11001 10000 10000 10000",
    "s": "00000 00000 01111 10000 01110 00001 11110", "t": "01000 01000 11100 01000 01000 01001 00110",
    "u": "00000 00000 10001 10001 10001 10011 01101", "w": "00000 00000 10001 10001 10101 10101 01010",
    "y": "00000 00000 10001 10001 10001 01111 00001 01110",
    "C": "01110 10001 10000 10000 10000 10001 01110", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "T": "11111 00100 00100 00100 00100 00100 00100",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111", "3": "11111 00010 00100 00010 00001 10001 01110",
    " ": "000 000 000 000 000 000 000", ".": "0 0 0 0 0 0 1", "-": "0000 0000 0000 0110 0000 0000 0000",
    "+": "000 000 010 111 010 000 000", "?": "01110 10001 00001 00010 00100 00000 00100",
}


def matrix(text):
    """Dots of a text: ([(x, y)], cols, rows). Same spacing as the kit (one dark column between glyphs)."""
    glyphs = [F.get(c, F["?"]).split() for c in text]
    rows = 8 if any(len(g) > 7 for g in glyphs) else 7
    pts, x = [], 0
    for i, g in enumerate(glyphs):
        w = len(g[0])
        pts += [(x + k, r) for r in range(len(g)) for k in range(w) if g[r][k] == "1"]
        x += w + (1 if i < len(glyphs) - 1 else 0)
    return pts, x, rows


def dots(text, x0, y0, p, grid=.17, cls=None, pid="g"):
    """A dot-matrix word: a dim grid (one <pattern>) and the lit dots. With cls, dots are grouped by column so CSS can
    light them left to right (cls="c" -> class c and a --i delay index)."""
    pts, cols, rows = matrix(text)
    out = (f'<pattern id="{pid}" x="{x0:g}" y="{y0:g}" width="{p:g}" height="{p:g}" patternUnits="userSpaceOnUse">'
           f'<circle cx="{p / 2:g}" cy="{p / 2:g}" r="{p * .3:.2f}" fill="#fff"/></pattern>'
           f'<rect x="{x0:g}" y="{y0:g}" width="{cols * p:g}" height="{rows * p:g}" fill="url(#{pid})" opacity="{grid}"/>'
           if grid else "")
    by_col = {}
    for cx, cy in pts:
        by_col.setdefault(cx, []).append(cy)
    r = f"{p * .4:.2f}"
    body = ""
    for cx in sorted(by_col):
        circles = "".join(f'<circle cx="{x0 + (cx + .5) * p:.1f}" cy="{y0 + (cy + .5) * p:.1f}" r="{r}"/>'
                          for cy in by_col[cx])
        body += f'<g class="{cls}" style="animation-duration:{300 + cx * 22}ms">{circles}</g>' if cls else circles
    return out + f'<g fill="{BLANCO}">{body}</g>', cols * p, rows * p


# ---------------------------------------------------------------- 7-segment LED, the kit's geometry (cell 13.4 x 19.2)
SEG = {"0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg", "6": "acdefg", "7": "abc",
       "8": "abcdefg", "9": "abcdfg", "-": "g", " ": "", "/": "beg"}


def _h(y):
    return f"1.4,{y} 2.4,{y - 1} 7.6,{y - 1} 8.6,{y} 7.6,{y + 1} 2.4,{y + 1}"


def _v(x, y0, y1):
    return f"{x},{y0} {x + 1},{y0 + 1} {x + 1},{y1 - 1} {x},{y1} {x - 1},{y1 - 1} {x - 1},{y0 + 1}"


GEO = {"a": _h(1), "b": _v(9, 1.4, 8.6), "c": _v(9, 9.4, 16.6), "d": _h(17), "e": _v(1, 9.4, 16.6),
       "f": _v(1, 1.4, 8.6), "g": _h(9)}
LED_DEFS = ("".join(f'<polygon id="s{k}" points="{v}"/>' for k, v in GEO.items())
            + '<circle id="sp" cx="11" cy="17" r="1.35"/><polygon id="sl" points="0.4,17.6 7.4,0.4 8.8,1 1.8,18.2"/>'
            + '<g id="s8">' + "".join(f'<use href="#s{k}"/>' for k in GEO) + "</g>")


def cells(text):
    """Text -> [(char, decimal point)]: a dot sticks to the digit before it, as in the kit."""
    out = []
    for c in text:
        if c == "." and out and not out[-1][1]:
            out[-1] = (out[-1][0], True)
        else:
            out.append((c, False))
    return out


def cell_w(c):
    """A slash gets its own narrow cell with a real diagonal: with segments it read as an r."""
    return 9.4 if c == "/" else 13.4


def led_width(text, h):
    return (sum(cell_w(c) for c, _ in cells(text)) + .4) * h / 19.2


def led(text, x, y, h, count=None, seed=0):
    """A LED readout h px tall at (x, y). Unlit segments stay visible. With count=(start_ms, dur_ms) each cell
    runs through random digits every 110 ms and settles left to right (the kit's count, in CSS). Unlit segments and the
    dim dot grid sit at 16-17 % (about #2C2C2C): at 10 % they vanish when GitHub shrinks the image to a phone."""
    k, cs, has_dp = h / 19.2, cells(text), "." in text
    rnd = random.Random(seed)
    off, on = "", ""
    n = sum(c not in " /" for c, _ in cs) or 1
    j = 0
    cx = 2.6
    for c, dp in cs:
        x_c, cx = cx, cx + cell_w(c)
        if c == "/":
            on += f'<use href="#sl" x="{x_c:.1f}"/>'
            continue
        off += f'<use href="#s8" x="{x_c:.1f}"/>' + (f'<use href="#sp" x="{x_c:.1f}"/>' if has_dp else "")
        final = "".join(f'<use href="#s{s}" x="{x_c:.1f}"/>' for s in SEG.get(c, "adg")) + (
            f'<use href="#sp" x="{x_c:.1f}"/>' if dp else "")
        if not count or c == " ":
            on += final
            continue
        start, dur = count
        settle = start + dur * (.3 + .7 * (j + 1) / n)
        t = start
        while t < settle - 1:
            d = str(rnd.randrange(10))
            on += (f'<g class="f" style="animation-delay:{t:.0f}ms">'
                   + "".join(f'<use href="#s{s}" x="{x_c:.1f}"/>' for s in SEG[d]) + "</g>")
            t += 110
        on += f'<g class="z" style="animation-duration:{settle:.0f}ms">{final}</g>'
        j += 1
    return (f'<g transform="translate({x:.1f} {y + .6 * k:.1f}) scale({k:.4f}) skewX(-7)">'
            f'<g fill="#fff" opacity=".16">{off}</g><g fill="{BLANCO}">{on}</g></g>')


# Every piece sits in its final state; an animation only hides it while it runs (no fill-mode), so a viewer that does
# not animate, or prefers-reduced-motion, shows the last frame. .f = a passing digit, .z = the settled one.
LED_CSS = (".f{opacity:0;animation:show .11s linear}@keyframes show{from,to{opacity:1}}"
           ".z{animation:hide 1s linear}@keyframes hide{from,to{opacity:0}}")


# ---------------------------------------------------------------- Code 128 B (the kit's table), for the inventory label
C128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 "
        "123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 "
        "232121 111323 131123 131321 112313 132113 132311 211313 231113 231311 112133 112331 132131 113123 113321 133121 "
        "313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 314111 221411 431111 111224 "
        "111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 "
        "111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 "
        "114311 411113 411311 113141 114131 311141 411131 211412 211214 211232 2331112").split()


def code128(text):
    """Modules (1 bar, 0 space) of a Code 128 B symbol: start B, data, check digit, stop."""
    vals = [104] + [ord(c) - 32 for c in text]
    vals.append(sum(v * max(i, 1) for i, v in enumerate(vals)) % 103)
    vals.append(106)
    return "".join(("1" if i % 2 == 0 else "0") * int(w) for v in vals for i, w in enumerate(C128[v]))


def bars(text, x, y, m, h):
    mods, d, i = code128(text), "", 0
    while i < len(mods):
        if mods[i] == "1":
            j = i
            while j < len(mods) and mods[j] == "1":
                j += 1
            d += f"M{x + i * m:g} {y:g}h{(j - i) * m:g}v{h:g}h-{(j - i) * m:g}z"
            i = j
        else:
            i += 1
    return f'<path d="{d}" fill="{NEGRO}" shape-rendering="crispEdges"/>', len(mods) * m


# ---------------------------------------------------------------- shared bits
def font_css(*names):
    out = []
    for name in names:
        family, weight = FACES[name]
        data = base64.b64encode((FONTS / f"{name}.woff2").read_bytes()).decode()
        out.append(f"@font-face{{font-family:{family};font-style:normal;font-weight:{weight};"
                   f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return "".join(out)


def svg(w, h, body, label, css="", defs="", still=""):
    """A black card. Animated pieces stop under prefers-reduced-motion and show their last frame."""
    style = (f"<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}"
             f"{still}}}</style>" if css else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{escape(label, {chr(34): "&quot;"})}"><title>{escape(label)}</title>{style}'
            f'<defs>{defs}<filter id="halo" x="-2" y="-2" width="5" height="5"><feGaussianBlur stdDeviation="3"/>'
            f'</filter></defs><rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="22" fill="{NEGRO}" '
            f'stroke="{LINEA}"/>{body}</svg>\n')


def mono(x, y, text, size, fill=GRIS, anchor="start", spacing=".1em", extra=""):
    return (f'<text x="{x:g}" y="{y:g}" font-family="{MONO}" font-size="{size}" fill="{fill}" letter-spacing="{spacing}"'
            f' text-anchor="{anchor}"{extra}>{escape(text)}</text>')


def red_led(cx, cy, r, cls=""):
    """The only red light: a dot with a 6 px halo at 55 %, as the brand book asks."""
    c = f' class="{cls}"' if cls else ""
    return (f'<g{c}><circle cx="{cx}" cy="{cy}" r="{r + 2}" fill="{ROJO}" opacity=".55" filter="url(#halo)"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{ROJO}"/></g>')


TXT = {
    "en": {"kicker": "TEMPLATE · CLAUDE CODE AGENTS", "live": "RUNNING",
           "line": "A crazy-ideas factory that corrects itself.", "line_m": ["A crazy-ideas factory", "that corrects itself."],
           "panel": ["TESTS", "VERSION", "DEPENDENCIES"], "panel_m": ["TESTS", "VERSION", "DEPS"],
           "steps": [("Double click", "instalar.bat · instalar.sh"), ("4 questions", "name · what for · tokens · signature"),
                     ("Talk to the king", "the web opens by itself")],
           "demo": "SIMULATED · NO TOKENS"},
    "es": {"kicker": "PLANTILLA · AGENTES DE CLAUDE CODE", "live": "EN MARCHA",
           "line": "Una fábrica de ideas locas que se autocorrige.",
           "line_m": ["Una fábrica de ideas locas", "que se autocorrige."],
           "panel": ["PRUEBAS", "VERSIÓN", "DEPENDENCIAS"], "panel_m": ["PRUEBAS", "VERSIÓN", "DEPEND."],
           "steps": [("Doble clic", "instalar.bat · instalar.sh"), ("4 preguntas", "nombre · para qué · tokens · firma"),
                     ("Habla con el rey", "la web se abre sola")],
           "demo": "SIMULADO · SIN TOKENS"},
}
BANNER_CSS = (".c{animation:hide 1s linear}"
              f".in{{animation:up .9s {EASE} backwards}}@keyframes up{{from{{opacity:0;transform:translateY(8px)}}"
              "to{opacity:1;transform:none}}"
              ".br{animation:br 2.4s ease-in-out 2.6s infinite}@keyframes br{50%{opacity:.35}}" + LED_CSS)


IN = ' class="in" style="animation-delay:{}s"'


def banner(tests, lang="en", animated=True, mobile=False):
    """The header. Wide: 1280x400. Mobile: 720x600, the name on two lines and bigger labels (>=12 px at 360)."""
    L, (passed, total) = TXT[lang], tests
    values = [f"{passed}/{total}", VERSION, "0"]
    w, h = (720, 600) if mobile else (1280, 400)
    m, top, small = (48, 64, 27) if mobile else (64, 60, 15)
    a = animated
    body = mono(m, top, L["kicker"] if not mobile else L["kicker"].split(" · ")[1], small,
                spacing=".06em" if mobile else ".1em", extra=IN.format(.1) if a else "")
    body += mono(w - m - (34 if mobile else 26), top, L["live"], small, BLANCO, "end", ".06em" if mobile else ".1em")
    body += red_led(w - m - 9 if mobile else w - m - 7, top - small * .34, 9 if mobile else 7, "br" if a else "")
    if mobile:
        p = (w - 2 * m) / 45
        d1, _, h1 = dots("kingdom-", m, 98, p, cls="c" if a else None, pid="g1")
        d2, _, _ = dots("starter", m, 98 + h1 + p * 1.2, p, cls="c" if a else None, pid="g2")
        body += d1 + d2
        y = 98 + h1 + p * 1.2 + 7 * p + 58
        for k, line in enumerate(L["line_m"]):
            body += (f'<text x="{m}" y="{y + k * 38:.0f}" font-family="{SANS}" font-weight="600" font-size="30" '
                     f'fill="{BLANCO}" letter-spacing="-.01em"{IN.format(1.4) if a else ""}>{escape(line)}</text>')
        y += 38 + 34
        labels, lh, gap, ly = L["panel_m"], 52, 44, y + 40
    else:
        p = (w - 2 * m) / 87
        d, _, dh = dots("kingdom-starter", m, 92, p, cls="c" if a else None)
        body += d
        body += (f'<text x="{m}" y="{92 + dh + 48:.0f}" font-family="{SANS}" font-weight="600" font-size="27" '
                 f'fill="{BLANCO}" letter-spacing="-.01em"{IN.format(1.6) if a else ""}>{escape(L["line"])}</text>')
        y = 92 + dh + 76
        labels, lh, gap, ly = L["panel"], 44, 56, y + 34
    body += f'<path d="M{m} {y:.0f}H{w - m}" stroke="{LINEA}"/>'
    x = m
    for i, (lab, val) in enumerate(zip(labels, values)):
        body += mono(x, ly, lab, small - (2 if mobile else 2), GRIS)
        body += led(val, x - 2, ly + 14, lh, count=(900 + i * 250, 1100) if a else None, seed=i + 1)
        x += max(led_width(val, lh), len(lab) * (small - 2) * .7) + gap
    if passed == total:
        body += f'<circle cx="{m + len(labels[0]) * (small - 2) * .7 + 12:.0f}" cy="{ly - (small - 2) * .36:.1f}" ' \
                f'r="3.5" fill="{BLANCO}"/>'
    if not mobile:   # the one kit label: an inventory tag with a real Code 128 of the version
        code = f"KS-{VERSION}"
        b, bw = bars(code, 0, 0, 2, 32)
        lw, lx, lyy = bw + 40, w - m - (bw + 40), y + 16
        body += (f'<g transform="translate({lx:.0f} {lyy:.0f})"><g{IN.format(2.2) if a else ""}>'
                 f'<rect width="{lw}" height="78" rx="6" fill="{BLANCO}"/>'
                 + mono(14, 18, "Lio2K | ASSET INVENTORY", 11, NEGRO, spacing=".08em")
                 + f'<g transform="translate(20 25)">{b}</g>'
                 + mono(14, 70, f"SN {code}", 11, NEGRO, spacing=".08em")
                 + mono(lw - 14, 70, "MIT", 11, NEGRO, "end", ".08em") + "</g></g>")
    ok = "ok" if passed == total else ("fail" if lang == "en" else "fallan")
    alt = (f"kingdom-starter en matriz de puntos. Pruebas {passed}/{total} ({ok}), versión {VERSION}, 0 dependencias."
           if lang == "es" else
           f"kingdom-starter in dot matrix. Tests {passed}/{total} ({ok}), version {VERSION}, 0 dependencies.")
    return svg(w, h, body, alt, BANNER_CSS if a else "", LED_DEFS)


# ---------------------------------------------------------------- badges: the kit's l2k-badge (32 px, black, mono label)
def badge(label, value, mode="led", state=None, h=40):
    """40 px tall (it was 32): next to a 100%-wide header the small ones looked lost."""
    et, fs = label.upper(), 15
    etw, pad, gap, vh = round(len(et) * 9 + len(et) * 1.1), 15, 14, 23
    if mode == "dm":
        pts, cols, rows = matrix(value)
        p = vh / rows
        vw = cols * p
    else:
        vw = led_width(value, vh)
    dot = 15 if state else 0
    x1 = pad + etw + gap
    xv = x1 + gap + dot
    w = round(xv + vw + pad)
    if mode == "dm":
        val, _, _ = dots(value, xv, (h - vh) / 2, p, grid=.12, pid="b")
    else:
        val = led(value, xv - 2.6 * vh / 19.2, (h - vh) / 2 - .6 * vh / 19.2, vh)
    color = ROJO if state == "fail" else BLANCO
    title = f"{label}: {value}" + (" (failing)" if state == "fail" else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{escape(title)}"><title>{escape(title)}</title><defs>{LED_DEFS if mode == "led" else ""}</defs>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="8" fill="{NEGRO}" stroke="#2A2A2A"/>'
            f'<text x="{pad}" y="{h / 2 + 5.2}" fill="#B8B8B8" font-family="{MONO}" font-size="{fs}" letter-spacing="1.1" '
            f'textLength="{etw}" lengthAdjust="spacingAndGlyphs">{escape(et)}</text>'
            f'<path d="M{x1} 10v{h - 20}" stroke="#3A3A3A"/>'
            + (f'<circle cx="{x1 + gap + 4}" cy="{h / 2}" r="4" fill="{color}"/>' if state else "")
            + val + "</svg>\n")


def badges(tests):
    passed, total = tests
    return {"license": badge("License", "MIT", "dm"), "python": badge("Python", "3.10+", "dm"),
            "deps": badge("Deps", "0"),
            "tests": badge("Tests", f"{passed}/{total}", state="ok" if passed == total else "fail")}


# ---------------------------------------------------------------- steps and demo
def steps(lang):
    """Three rows: the step number in dots, the step in Archivo 600, the detail in mono. A dotted wire joins them."""
    L, w, h = TXT[lang], 960, 420
    out = ""
    for i, (title, sub) in enumerate(L["steps"]):
        y = 44 + i * 124
        d, dw, dh = dots(f"0{i + 1}", 48, y, 8, pid=f"g{i}")
        out += d
        if i < 2:
            out += f'<path d="M{48 + dw / 2:.0f} {y + dh + 14}V{y + 110}" stroke="#3A3A3A" stroke-dasharray="2 6"/>'
        out += (f'<text x="168" y="{y + 30}" font-family="Archivo,{SANS}" font-weight="600" font-size="40" '
                f'letter-spacing="-.02em" fill="{BLANCO}">{escape(title)}</text>'
                + mono(170, y + 66, sub, 20, GRIS, spacing=".02em"))
        if i < 2:
            out += f'<path d="M168 {y + 96}H{w - 48}" stroke="{LINEA}"/>'
    label = " → ".join(t for t, _ in L["steps"])
    return svg(w, h, out, label, font_css("archivo-600"))


DEMO = {
    "en": [("$ bash instalar.sh", BLANCO), ("✓ All set: Python, git, Claude Code", BLANCO),
           ("Easy mode · What is your kingdom called? Ann's Workshop", GRIS),
           ("What do you want it for?  1. crazy-ideas factory", GRIS),
           ("How many tokens per week, in API USD? [20]: 15", GRIS),
           ("✓ Kingdom 'Ann's Workshop' is ready.", BLANCO),
           ("#1 running  app/researcher   Is there demand?", "run"),
           ("#2 done     app/guard        VERDICT: OK: cite sources", BLANCO),
           ("#3 done     app/guard        VERDICT: FAIL → lesson", BLANCO),
           ("#4 queued   kingdom/king     plan the next step", GRIS),
           ("night mode until 08:00 · summary in the morning", BLANCO)],
    "es": [("$ bash instalar.sh", BLANCO), ("✓ Todo listo: Python, git, Claude Code", BLANCO),
           ("Modo fácil · ¿Cómo se llama tu reino? Taller de Ana", GRIS),
           ("¿Para qué lo quieres?  1. fábrica de ideas locas", GRIS),
           ("¿Cuántos tokens a la semana, en USD? [20]: 15", GRIS),
           ("✓ Reino «Taller de Ana» listo.", BLANCO),
           ("#1 running  app/investigador  ¿Hay demanda?", "run"),
           ("#2 done     app/guardia       VEREDICTO: OK: cita fuentes", BLANCO),
           ("#3 done     app/guardia       VEREDICTO: FALLA → lección", BLANCO),
           ("#4 queued   reino/rey         siguiente paso", GRIS),
           ("modo noche hasta las 08:00 · resumen por la mañana", BLANCO)],
}


def demo(lang):
    """A terminal on black: lines appear one by one (18 s loop); the running task carries the red LED."""
    total, step, lines = 18.0, 1.2, DEMO[lang]
    css = ["@keyframes br{50%{opacity:.35}}.br{animation:br 1.6s ease-in-out infinite}"]
    body = []
    d, _, _ = dots("kingdom-starter", 40, 30, 2.6, pid="g")
    for i, (text, color) in enumerate(lines):
        start = (0.6 + i * step) / total * 100
        css.append(f"@keyframes l{i}{{0%,{start:.1f}%{{opacity:0}}{start + 2:.1f}%,94%{{opacity:1}}100%{{opacity:0}}}}"
                   f".l{i}{{animation:l{i} {total}s linear infinite}}")
        y = 122 + i * 38
        run = color == "run"
        body.append(f'<g class="l{i}">'
                    + (red_led(46, y - 7, 5, "br") if run else "")
                    + f'<text x="64" y="{y}" font-family="{MONO}" font-size="20" fill="{BLANCO if run else color}" '
                    f'xml:space="preserve">{escape(text)}</text></g>')
    frame = (d + mono(920, 52, TXT[lang]["demo"], 14, GRIS, "end")
             + f'<path d="M24 76H936" stroke="{LINEA}"/>')
    label = ("Demo animada: instalador, cuatro preguntas, la cola trabajando, la lección de un guardia y el modo noche"
             if lang == "es" else
             "Animated demo: installer, four questions, the queue at work, a guard's lesson and night mode")
    return svg(960, 560, frame + "".join(body), label, "".join(css), still="g[class^=l]{opacity:1!important}")


# ---------------------------------------------------------------- signature: "Lio" by hand, the stroke of the brand book
FIRMA = ("M98 40 L114 8 L58 84 L118 62 L134 32 L124 70 L160 32 C170 26 174 46 152 66 C140 76 136 56 168 44 L198 20 "
         "L182 62 C150 100 40 104 16 86 C0 72 14 50 52 40 C120 18 240 -2 282 12 C304 20 300 50 262 64 C220 80 140 92 "
         "104 86 C84 82 90 60 120 56 L252 46 C264 45 268 53 257 57")


def signature():
    """Small, at the foot: white pen on a black tile (readable in GitHub's light and dark themes), drawn once."""
    css = ("path{fill:none;stroke:#F2F2EF;stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round;"
           "stroke-dasharray:1;stroke-dashoffset:0;animation:s 1.5s cubic-bezier(.45,.05,.3,1) .4s both}"
           "@keyframes s{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
           "@media (prefers-reduced-motion:reduce){path{animation:none}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="96" viewBox="0 0 240 96" role="img" '
            f'aria-label="Lio"><title>Lio</title><style>{css}</style>'
            f'<rect x=".5" y=".5" width="239" height="95" rx="16" fill="{NEGRO}" stroke="{LINEA}"/>'
            f'<svg x="24" y="12" width="192" height="72" viewBox="-4 -4 308 104">'
            f'<path pathLength="1" d="{FIRMA}"/></svg></svg>\n')


# ---------------------------------------------------------------- the local web
def inject_web():
    """Puts Archivo and the dot-matrix logo into web/index.html (the local web serves only images, so they travel
    inline), between the fonts:start/end and logo:start/end markers."""
    page = ROOT / "web" / "index.html"
    text = page.read_text(encoding="utf-8")
    logo, lw, lh = dots("kingdom-starter", 0, 0, 4, grid=.12, pid="lg")
    logo = (f'<svg class="logo" viewBox="0 0 {lw:g} {lh:g}" width="{lw * .65:g}" height="{lh * .65:g}" role="img" '
            f'aria-label="kingdom-starter">{logo}</svg>')
    new = re.sub(r"/\* fonts:start \*/.*?/\* fonts:end \*/",
                 lambda _: "/* fonts:start */" + font_css("archivo-400", "archivo-600") + "/* fonts:end */", text, flags=re.S)
    new = re.sub(r"<!-- logo:start -->.*?<!-- logo:end -->", lambda _: f"<!-- logo:start -->{logo}<!-- logo:end -->",
                 new, flags=re.S)
    if new != text:
        page.write_text(new, encoding="utf-8")


def run_tests():
    """Runs the whole suite and returns (passed, total): the header never shows a number nobody measured."""
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=ROOT,
                       capture_output=True, text=True)
    total = int(re.search(r"Ran (\d+) test", r.stderr).group(1))
    bad = sum(int(n) for n in re.findall(r"(?:failures|errors)=(\d+)", r.stderr))
    return total - bad, total


def write_all(tests):
    files = {"sticker-signature.svg": signature()}
    # The header, the cards, the steps, the demo and the signature go to the README as WEBP/PNG (raster.py):
    # GitHub's mobile app does not show SVG headers inside <picture>. banner(), steps() and demo() stay as their source.
    for key, text in badges(tests).items():
        files[f"badge-{key}.svg"] = text
    for name, text in files.items():
        (HERE / name).write_text(text, encoding="utf-8")
    inject_web()
    return sorted(files)


if __name__ == "__main__":
    arg = sys.argv[sys.argv.index("--tests") + 1] if "--tests" in sys.argv else None
    tests = tuple(int(n) for n in arg.split("/")) if arg else run_tests()
    print(f"tests {tests[0]}/{tests[1]}")
    print("\n".join(write_all(tests)))
    if "--no-raster" not in sys.argv:
        import raster
        print("\n".join(raster.write_all(tests)))
