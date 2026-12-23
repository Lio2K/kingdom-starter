#!/usr/bin/env python3
"""The README images in WEBP and PNG (GitHub's mobile app shows a broken image for SVG headers inside <picture>).

    python3 assets/raster.py --tests 119/119     # make_assets.py calls it after the suite, with the real count

Every frame is drawn here as an SVG, laid out on a sheet, photographed once by headless Chrome and cut into frames
with ffmpeg (untile), then packed with libwebp_anim. Needs Chrome (or Chromium) and ffmpeg; CHROME=<path> overrides.
Rules: frame 0 already shows the full name and the final numbers. The header animates as a light sweep across the lit
dots and LEDs, then the one red LED switches on: nothing ever counts through made-up numbers. One pass, it ends on the
still frame, which is also saved as PNG.
Outputs (es/en): header[-mobile][.es].webp, header[-mobile]-still[.es].png, card-{paths,pillars,night}[-mobile][.es].webp,
steps[-mobile][.es].webp, demo[-mobile][-still][.es].webp.
signature.webp and signature-light.webp are not made here: they come from the Lio2K brand files.
"""
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_assets as K  # noqa: E402

HERE = K.HERE
NEGRO, BLANCO, GRIS, ROJO, LINEA = K.NEGRO, K.BLANCO, K.GRIS, K.ROJO, K.LINEA
SUAVE, PAPEL = "#C8C8C4", "#EDEDEA"
SANS = f"Archivo,{K.SANS}"
K.F.update({"A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110"})
SWEEP, LED_ON, END = 1500, 1450, 2000          # ms: the light crosses, the red LED switches on, the still frame


# ---------------------------------------------------------------- texts
T = {
    "es": {"kicker": "PLANTILLA · AGENTES DE CLAUDE CODE", "kicker_m": "AGENTES DE CLAUDE CODE", "live": "EN MARCHA",
           "line": "Una fábrica de ideas locas que se autocorrige.",
           "line_m": ["Una fábrica de ideas locas", "que se autocorrige."],
           "panel": ["PRUEBAS", "VERSIÓN", "DEPENDENCIAS"],
           "paths_k": "DOS CAMINOS · LO PRIMERO QUE TE PREGUNTA EL INSTALADOR", "paths_k_m": "DOS CAMINOS",
           "paths_t": "¿Empiezas de cero o ya tienes agentes montados?",
           "paths_t_m": ["¿Empiezas de cero o ya", "tienes agentes montados?"],
           "paths": [("A", "De cero", "init · 4 preguntas", ["Te lo monta entero, con todo activado.",
                                                           "Con Enter aceptas lo que te sugiere."],
                      "$ python3 kingdom.py init"),
                     ("B", "Ya tengo algo", "integrar · a la carta", ["Te propone pieza a pieza qué añadir.",
                                                                      "Nada sin tu sí; «quitar» lo deshace."],
                      "$ python3 kingdom.py integrar <carpeta>")],
           "paths_f": "¿Hay hooks, .claude/agents o un CLAUDE.md en tu carpeta? Te recomienda el B.",
           "paths_f_m": ["¿Hooks, agentes o un CLAUDE.md", "en tu carpeta? Te recomienda el B."],
           "pill_k": "TRES PILARES · CADA UNO CON SU PRUEBA EN tests/test_pillars.py", "pill_k_m": "TRES PILARES",
           "pillars": [("Autocustomizable", ["El rey propone cambios", "en el propio reino;", "tú dices sí o no."],
                        ["El rey propone cambios en el reino;", "tú dices sí o no."]),
                       ("Autodidacta", ["Los errores se vuelven", "lecciones; lo que empeora", "se deshace solo."],
                        ["Los errores se vuelven lecciones;", "lo que empeora se deshace solo."]),
                       ("Autónomo", ["Decide su siguiente paso", "y trabaja de noche,", "dentro de un tope."],
                        ["Decide su siguiente paso y trabaja", "de noche, dentro de un tope."])],
           "night_k": "MODO NOCHE · MIENTRAS DUERMES", "night_k_m": "MODO NOCHE", "until": "TRABAJA HASTA LAS",
           "night": ["Como mucho, la mitad de lo que queda esta semana.",
                     "Por la mañana, un resumen en la web y en el móvil."],
           "night_m": ["Como mucho, la mitad de lo que", "queda esta semana. Por la mañana,",
                       "un resumen en la web y el móvil."],
           "ticket": "RESUMEN DE LA MAÑANA",
           "rows": ["QUÉ SE HIZO", "QUÉ ESTÁ BLOQUEADO", "LECCIONES APRENDIDAS", "TOKENS GASTADOS", "PROPUESTAS"],
           "printed": "IMPRESO 08:00"},
    "en": {"kicker": "TEMPLATE · CLAUDE CODE AGENTS", "kicker_m": "CLAUDE CODE AGENTS", "live": "RUNNING",
           "line": "A crazy-ideas factory that corrects itself.",
           "line_m": ["A crazy-ideas factory", "that corrects itself."],
           "panel": ["TESTS", "VERSION", "DEPENDENCIES"],
           "paths_k": "TWO PATHS · THE FIRST THING THE INSTALLER ASKS", "paths_k_m": "TWO PATHS",
           "paths_t": "Starting from scratch, or already running agents?",
           "paths_t_m": ["Starting from scratch, or", "already running agents?"],
           "paths": [("A", "From scratch", "init · 4 questions", ["It sets it all up, all switched on.",
                                                                 "Press Enter to take its suggestion."],
                      "$ python3 kingdom.py init"),
                     ("B", "I have a setup", "integrate · à la carte", ["It proposes each piece to add;",
                                                                       "nothing without your yes."],
                      "$ python3 kingdom.py integrate <folder>")],
           "paths_f": "Hooks, .claude/agents or a CLAUDE.md in your folder? It recommends B.",
           "paths_f_m": ["Hooks, agents or a CLAUDE.md in", "your folder? It recommends B."],
           "pill_k": "THREE PILLARS · EACH ONE WITH ITS TEST IN tests/test_pillars.py", "pill_k_m": "THREE PILLARS",
           "pillars": [("Self-customizing", ["The king proposes changes", "to the kingdom itself;", "you say yes or no."],
                        ["The king proposes changes to the", "kingdom itself; you say yes or no."]),
                       ("Self-teaching", ["Mistakes become lessons;", "whatever gets worse", "is undone by itself."],
                        ["Mistakes become lessons; whatever", "gets worse is undone by itself."]),
                       ("Autonomous", ["It picks its next step", "and works at night,", "within a token cap."],
                        ["It picks its next step and works", "at night, within a token cap."])],
           "night_k": "NIGHT MODE · WHILE YOU SLEEP", "night_k_m": "NIGHT MODE", "until": "WORKS UNTIL",
           "night": ["At most half of what is left of this week.", "In the morning, a summary on the web and your phone."],
           "night_m": ["At most half of what is left of", "this week. In the morning, a", "summary on the web and your phone."],
           "ticket": "MORNING SUMMARY",
           "rows": ["WHAT GOT DONE", "WHAT IS BLOCKED", "LESSONS LEARNED", "TOKENS SPENT", "PROPOSALS"],
           "printed": "PRINTED 08:00"},
}


# ---------------------------------------------------------------- shared pieces
def frame(w, h, body, defs=""):
    """A flat black card, rounded, transparent outside. Flat on purpose: a gradient or grain costs ~200 KB a frame."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<defs>{K.LED_DEFS}{defs}'
            f'<radialGradient id="sky" cx=".22" cy="0" r="1"><stop offset="0" stop-color="#151515"/>'
            f'<stop offset=".6" stop-color="#050505"/><stop offset="1" stop-color="#000"/></radialGradient>'
            f'<filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="7"/>'
            f'<feColorMatrix values="0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .05 0"/></filter>'
            f'<filter id="halo" x="-2" y="-2" width="5" height="5"><feGaussianBlur stdDeviation="5"/></filter>'
            f'<filter id="bloom" x="-10%" y="-30%" width="120%" height="160%"><feGaussianBlur stdDeviation="7"/></filter>'
            f'<clipPath id="card"><rect width="{w}" height="{h}" rx="28"/></clipPath></defs>'
            f'<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="#000"/>'
            f'{body}</g>'
            f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="27" fill="none" stroke="{LINEA}" stroke-width="2"/></svg>')


def mono(x, y, text, size, fill=GRIS, anchor="start", spacing=".12em", weight=400):
    return (f'<text x="{x:g}" y="{y:g}" font-family="{K.MONO}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'letter-spacing="{spacing}" text-anchor="{anchor}" xml:space="preserve">{escape(text)}</text>')


def sans(x, y, text, size, fill=BLANCO, weight=600, anchor="start", spacing="-.015em"):
    return (f'<text x="{x:g}" y="{y:g}" font-family="{SANS}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'letter-spacing="{spacing}" text-anchor="{anchor}">{escape(text)}</text>')


def red(cx, cy, r, t=None):
    """The one red LED. t=None: on. Before LED_ON it is off (dark glass); then a short flash that settles."""
    if t is not None and t < LED_ON:
        return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#2A0806"/>'
                f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#3A1512" stroke-width="1.5"/>')
    k = 0 if t is None else max(0.0, 1 - (t - LED_ON) / 400)
    return (f'<circle cx="{cx}" cy="{cy}" r="{r + 3 + 6 * k:.1f}" fill="{ROJO}" opacity="{.55 + .3 * k:.2f}" '
            f'filter="url(#halo)"/><circle cx="{cx}" cy="{cy}" r="{r}" fill="{ROJO}"/>'
            f'<circle cx="{cx - r * .3:.1f}" cy="{cy - r * .3:.1f}" r="{r * .3:.1f}" fill="#FFB3AC" opacity=".7"/>')


def bezel(x, y, w, h):
    """The LED window of the kit: a dark plate with four screws."""
    s = "".join(f'<circle cx="{sx}" cy="{sy}" r="5" fill="#0A0A0A" stroke="#3A3A3A" stroke-width="1.5"/>'
                for sx in (x + 18, x + w - 18) for sy in (y + 18, y + h - 18))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="#040404" stroke="#2B2B2B" stroke-width="2"/>'
            f'<rect x="{x + 6}" y="{y + 6}" width="{w - 12}" height="{h - 12}" rx="11" fill="none" stroke="#111"/>{s}')


def pill(x, y, w, h, text, size):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2:g}" fill="#0E0E0E" stroke="#2A2A2A" '
            f'stroke-width="1.5"/>' + mono(x + h / 2, y + h / 2 + size * .36, text, size, BLANCO, spacing=".02em"))


def holo(u, x, y, w, h, shift):
    """The pinch of holographic: a security strip whose colours slide with the sweep."""
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in
                    ((0, "#C9D6FF"), (.2, "#F3D1FF"), (.4, "#C6FFF0"), (.6, "#FFF1BF"), (.8, "#D7C9FF"), (1, "#C9D6FF")))
    return (f'<linearGradient id="hg{u}" gradientUnits="userSpaceOnUse" x1="{x}" y1="{y}" x2="{x + w + h * .6:.0f}" '
            f'y2="{y + h}" spreadMethod="repeat" gradientTransform="translate({shift:.1f} 0)">{stops}</linearGradient>',
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="url(#hg{u})"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="none" stroke="#9A9A9A" stroke-opacity=".5"/>')


def lio2k(x, y, size, fill=NEGRO):
    return (f'<text x="{x}" y="{y}" font-family="{SANS}" font-size="{size}" font-weight="600" fill="{fill}" '
            f'letter-spacing="-.03em">Lio2K<tspan font-size="{size * .36:.0f}" dy="{-size * .5:.0f}">TM</tspan></text>')


def inventory(u, x, y, w, h, shift, wide=True):
    """The one kit label: asset inventory with a real Code 128 of the version and a holographic strip."""
    code = f"KS-{K.VERSION}"
    if wide:
        hd, hb = holo(u, w - 46, 18, 24, h - 36, shift)
        b, bw = K.bars(code, 0, 0, 2.2, 60)
        inner = (lio2k(24, 54, 36) + mono(w - 62, 50, "MIT", 19, NEGRO, "end", ".06em", 700)
                 + mono(24, 90, "ASSET INVENTORY", 18, NEGRO, spacing=".08em", weight=700)
                 + f'<g transform="translate(24 104)">{b}</g>'
                 + sans(24, 194, f"SN {code}", 27, NEGRO))
    else:
        hd, hb = holo(u, w - 92, 26, 56, h - 52, shift)
        b, bw = K.bars(code, 0, 0, 3.0, 124)
        inner = (lio2k(32, 76, 58) + mono(32, 126, "ASSET INVENTORY", 28, NEGRO, spacing=".06em", weight=700)
                 + sans(32, 186, f"SN {code}", 40, NEGRO)
                 + f'<g transform="translate(430 30)">{b}</g>'
                 + mono(430, 194, "kingdom-starter · MIT", 25, NEGRO, spacing=".04em"))
    return hd, (f'<g transform="translate({x} {y})"><rect width="{w}" height="{h}" rx="12" fill="{PAPEL}"/>'
                f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="11" fill="none" stroke="#FFFFFF" stroke-opacity=".6"/>'
                f'{inner}{hb}</g>')


def ease(x):
    x = min(1.0, max(0.0, x))
    return .5 - .5 * math.cos(math.pi * x)


def sweep(u, w, h, t, lit):
    """The power-on: a band of light crosses left to right; ahead of it the card sits at ~60 %, what it touches blooms
    and stays at full brightness. Gone after SWEEP ms."""
    if t is None or t >= SWEEP:
        return "", ""
    bw = w * .16
    bx = -bw + (w + 2 * bw) * ease(t / SWEEP)
    defs = (f'<linearGradient id="bg{u}" gradientUnits="userSpaceOnUse" x1="{bx - bw:.0f}" x2="{bx + bw:.0f}" y1="0" y2="0">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<mask id="bm{u}" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}">'
            f'<rect width="{w}" height="{h}" fill="url(#bg{u})"/></mask>'
            f'<linearGradient id="ag{u}" gradientUnits="userSpaceOnUse" x1="{bx - bw * .2:.0f}" x2="{bx + bw * .6:.0f}" y1="0" y2="0">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>'
            f'<mask id="am{u}" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}">'
            f'<rect width="{w}" height="{h}" fill="url(#ag{u})"/></mask>')
    body = (f'<g mask="url(#bm{u})">'
            f'<g filter="url(#bloom)">{lit}</g><g filter="url(#bloom)">{lit}</g></g>'
            f'<rect x="{bx - 1:.0f}" y="0" width="2" height="{h}" fill="#fff" opacity=".10"/>'
            # not reached yet: everything readable but at ~60 %, so frame 0 already shows the name and the real figures
            f'<rect width="{w}" height="{h}" fill="#000" opacity=".42" mask="url(#am{u})"/>')
    return defs, body


# ---------------------------------------------------------------- header
def header(tests, lang, mobile, t=None, u="0"):
    L, (passed, total) = T[lang], tests
    values = [f"{passed}/{total}", K.VERSION, "0"]
    shift = 0 if t is None else -160 + 160 * ease(t / SWEEP)
    if not mobile:
        w, h, m = 1660, 760, 88
        body = mono(m, 116, L["kicker"], 30) + mono(w - m - 38, 116, L["live"], 30, BLANCO, "end")
        body += red(w - m - 10, 106, 10, t)
        p = (w - 2 * m) / 87
        name, _, _ = K.dots("kingdom-starter", m, 156, p, pid=f"g{u}")
        lit, _, _ = K.dots("kingdom-starter", m, 156, p, grid=0)
        body += name + sans(m, 380, L["line"], 54) + f'<path d="M{m} 434H{w - m}" stroke="{LINEA}" stroke-width="2"/>'
        lh, gap, py, ph, fs = 96, 48, 474, 216, 26
        widths = [max(K.led_width(v, lh), len(lab) * fs * .67) for lab, v in zip(L["panel"], values)]
        pw = sum(widths) + gap * 2 + 80
        panel = bezel(m, py, pw, ph)
        x = m + 40
        for lab, v, wd in zip(L["panel"], values, widths):
            panel += mono(x, py + 62, lab, fs)
            led = K.led(v, x - 2.6 * lh / 19.2, py + 86, lh)
            panel += led
            lit += led
            x += wd + gap
        panel += f'<circle cx="{m + 40 + len(L["panel"][0]) * fs * .67 + 12:.0f}" cy="{py + 53}" r="5" fill="{BLANCO}"/>'
        lx = m + pw + 32
        hd, label = inventory(u, lx, py, w - m - lx, ph, shift)
    else:
        w, h, m = 1080, 1564, 72
        body = mono(m, 124, L["kicker_m"], 40, spacing=".06em") + mono(w - m - 50, 124, L["live"], 40, BLANCO, "end", ".06em")
        body += red(w - m - 14, 110, 14, t)
        p = (w - 2 * m) / 46
        n1, _, h1 = K.dots("kingdom-", m, 180, p, pid=f"g{u}a")
        n2, _, _ = K.dots("starter", m, 180 + h1 + 26, p, pid=f"g{u}b")
        l1, _, _ = K.dots("kingdom-", m, 180, p, grid=0)
        l2, _, _ = K.dots("starter", m, 180 + h1 + 26, p, grid=0)
        lit = l1 + l2
        body += n1 + n2 + "".join(sans(m, 612 + i * 78, s, 64) for i, s in enumerate(L["line_m"]))
        body += f'<path d="M{m} 744H{w - m}" stroke="{LINEA}" stroke-width="2"/>'
        lh, py, rh, fs = 100, 784, 140, 42
        panel = bezel(m, py, w - 2 * m, rh * 3 + 40)
        for i, (lab, v) in enumerate(zip(L["panel"], values)):
            ry = py + 20 + i * rh
            if i:
                panel += f'<path d="M{m + 36} {ry}H{w - m - 36}" stroke="#1A1A1A" stroke-width="2"/>'
            panel += mono(m + 44, ry + rh / 2 + 15, lab, fs, spacing=".06em")
            led = K.led(v, w - m - 44 - K.led_width(v, lh), ry + (rh - lh) / 2, lh)
            panel += led
            lit += led
        panel += f'<circle cx="{m + 44 + len(L["panel"][0]) * fs * .66 + 18:.0f}" cy="{py + 20 + rh / 2:.0f}" r="7" fill="{BLANCO}"/>'
        hd, label = inventory(u, m, py + rh * 3 + 40 + 36, w - 2 * m, 220, shift, wide=False)
    sd, sb = sweep(u, w, h, t, lit)
    return frame(w, h, body + panel + label + sb, hd + sd), (w, h)


# ---------------------------------------------------------------- cards
def card_paths(lang, mobile):
    L = T[lang]
    if not mobile:
        w, h, m = 1660, 690, 88
        body = mono(m, 92, L["paths_k"], 28) + sans(m, 166, L["paths_t"], 54)
        pw, py, ph = (w - 2 * m - 40) / 2, 214, 360
        ys = (40, 88, 130, 210, 256, 290, 52, 48, 32, 25)
        boxes = [(m + i * (pw + 40), py) for i in range(2)]
        foot = red(m + 10, 632, 10) + mono(m + 38, 641, L["paths_f"], 25, BLANCO, spacing=".02em")
        p = 15
    else:
        w, h, m = 1080, 1520, 72
        body = mono(m, 112, L["paths_k_m"], 40, spacing=".08em")
        body += "".join(sans(m, 200 + i * 72, s, 60) for i, s in enumerate(L["paths_t_m"]))
        pw, ph = w - 2 * m, 490
        ys = (44, 110, 166, 276, 332, 384, 76, 60, 42, 34)
        boxes = [(m, 320), (m, 846)]
        foot = red(m + 14, 1404, 14) + "".join(mono(m + 48, 1418 + i * 54, s, 36, BLANCO, spacing=".02em")
                                               for i, s in enumerate(L["paths_f_m"]))
        p = 20
    for (bx, by), (letter, title, sub, lines, cmd) in zip(boxes, L["paths"]):
        yl, yt, ys_, y1, y2, yp, fh, ft, fl, fp = ys
        d, dw, _ = K.dots(letter, bx + 40, by + yl, p, grid=.08, pid=f"p{letter}")
        body += bezel(bx, by, pw, ph) + d
        body += sans(bx + 40 + dw + 36, by + yt, title, ft) + mono(bx + 40 + dw + 38, by + ys_, sub, fp, spacing=".06em")
        body += sans(bx + 40, by + y1, lines[0], fl, SUAVE, 400, spacing="0") + sans(bx + 40, by + y2, lines[1], fl, SUAVE, 400, spacing="0")
        body += pill(bx + 40, by + yp, pw - 80, fh, cmd, fp)
    return frame(w, h, body + foot), (w, h)


def card_pillars(lang, mobile):
    L = T[lang]
    body = ""
    if not mobile:
        w, h, m = 1660, 590, 88
        body += mono(m, 92, L["pill_k"], 28)
        cw = (w - 2 * m - 2 * 40) / 3
        for i, (name, lines, _) in enumerate(L["pillars"]):
            x = m + i * (cw + 40)
            d, _, _ = K.dots(f"0{i + 1}", x + 40, 136 + 40, 15, grid=.08, pid=f"n{i}")
            body += bezel(x, 136, cw, 390) + d + sans(x + 40, 136 + 214, name, 46)
            body += "".join(sans(x + 40, 136 + 262 + k * 42, s, 31, SUAVE, 400, spacing="0") for k, s in enumerate(lines))
    else:
        w, h, m = 1080, 1240, 72
        body += mono(m, 112, L["pill_k_m"], 40, spacing=".08em")
        for i, (name, _, lines) in enumerate(L["pillars"]):
            y = 160 + i * 350
            d, dw, _ = K.dots(f"0{i + 1}", m + 40, y + 44, 18, grid=.08, pid=f"n{i}")
            body += bezel(m, y, w - 2 * m, 320) + d + sans(m + 40 + dw + 40, y + 132, name, 60)
            body += "".join(sans(m + 40, y + 230 + k * 52, s, 42, SUAVE, 400, spacing="0") for k, s in enumerate(lines))
    return frame(w, h, body), (w, h)


def clock(x, y, lh):
    """08:00 in LED, the colon as two dots."""
    k = lh / 19.2
    a = K.led("08", x, y, lh)
    cx = x + K.led_width("08", lh) + 6 * k
    colon = "".join(f'<rect x="{cx - 1.3 * k:.0f}" y="{y + (yy - 1.3) * k:.0f}" width="{2.6 * k:.0f}" height="{2.6 * k:.0f}" '
                    f'fill="{BLANCO}" transform="skewX(-7)" transform-origin="{cx:.0f} {y + yy * k:.0f}"/>'
                    for yy in (6.4, 13.6))
    return a + colon + K.led("00", cx + 4 * k, y, lh)


def ticket(lang, x, y, w, h, s=1.0):
    """A thermal printer ticket: what the morning summary holds (field names only, no made-up figures)."""
    L = T[lang]
    paper =f'<path d="M{x} {y}H{x + w}V{y + h} ' + " ".join(
        f"L{x + w - i * 20 - 10} {y + h - 12} L{x + w - i * 20 - 20} {y + h}" for i in range(int(w // 20))) + f' L{x} {y + h}Z" fill="{PAPEL}"/>'
    out = paper + mono(x + 30, y + 46 * s, "Lio2K · kingdom-starter", 17 * s, NEGRO, spacing=".06em")
    out += sans(x + 30, y + 92 * s, L["ticket"], 30 * s, NEGRO)
    out += mono(x + 30, y + 122 * s, "state/morning-<fecha>.md" if lang == "es" else "state/morning-<date>.md",
                17 * s, "#444", spacing=".02em")
    out += f'<path d="M{x + 30} {y + 146 * s:.0f}H{x + w - 30}" stroke="{NEGRO}" stroke-dasharray="6 6" stroke-width="2"/>'
    for i, r in enumerate(L["rows"]):
        ry = y + (190 + i * 46) * s
        out += mono(x + 30, ry, r, 20 * s, NEGRO, spacing=".04em", weight=700)
        out += (f'<path d="M{x + 30 + len(r) * 20 * s * .6 + 14:.0f} {ry - 4:.0f}H{x + w - 66 * s:.0f}" stroke="#777" '
                f'stroke-dasharray="2 6" stroke-width="2"/>'
                f'<rect x="{x + w - 52 * s:.0f}" y="{ry - 18 * s:.0f}" width="{20 * s:.0f}" height="{20 * s:.0f}" fill="none" '
                f'stroke="{NEGRO}" stroke-width="2"/>')
    yb = y + (190 + 5 * 46) * s - 6
    out += f'<path d="M{x + 30} {yb:.0f}H{x + w - 30}" stroke="{NEGRO}" stroke-dasharray="6 6" stroke-width="2"/>'
    b, bw = K.bars("MORNING", 0, 0, 1.6 * s, 34 * s)
    out += f'<g transform="translate({x + 30} {yb + 18:.0f})">{b}</g>'
    out += mono(x + w - 30, yb + 44 * s, L["printed"], 17 * s, NEGRO, "end", ".06em")
    return out


def card_night(lang, mobile):
    L = T[lang]
    cmd = "$ python3 kingdom.py noche" if lang == "es" else "$ python3 kingdom.py night"
    if not mobile:
        w, h, m = 1660, 660, 88
        body = red(m + 10, 84, 10) + mono(m + 38, 92, L["night_k"], 28, BLANCO)
        body += mono(m, 176, L["until"], 26) + clock(m - 6, 200, 170)
        body += "".join(sans(m, 462 + i * 48, s, 34, SUAVE, 400, spacing="0") for i, s in enumerate(L["night"]))
        body += pill(m, 548, 480, 58, cmd, 25)
        body += ticket(lang, 1090, 48, 482, 566, 1.12)
    else:
        w, h, m = 1080, 1620, 72
        body = red(m + 14, 110, 14) + mono(m + 48, 124, L["night_k_m"], 40, BLANCO, spacing=".08em")
        body += mono(m, 222, L["until"], 38, spacing=".06em") + clock(m - 6, 252, 210)
        body += "".join(sans(m, 566 + i * 56, s, 44, SUAVE, 400, spacing="0") for i, s in enumerate(L["night_m"]))
        body += pill(m, 704, 640, 80, cmd, 36)
        body += ticket(lang, m, 840, w - 2 * m, 712, 1.45)
    return frame(w, h, body), (w, h)


def card_steps(lang, mobile):
    """The three no-terminal steps, in a kit panel (it was an SVG drawn for the desktop only)."""
    rows = K.TXT[lang]["steps"]
    kick = "TRES PASOS · SIN ABRIR LA TERMINAL" if lang == "es" else "THREE STEPS · NO TERMINAL"
    if not mobile:
        w, h, m, rh = 1660, 560, 88, 124
        body = mono(m, 92, kick, 28) + bezel(m, 132, w - 2 * m, rh * 3 + 24)
        for i, (title, sub) in enumerate(rows):
            y = 144 + i * rh
            if i:
                body += f'<path d="M{m + 36} {y}H{w - m - 36}" stroke="#1A1A1A" stroke-width="2"/>'
            d, _, _ = K.dots(f"0{i + 1}", m + 44, y + 28, 10, grid=.08, pid=f"s{i}")
            body += d + sans(m + 240, y + 78, title, 46) + mono(w - m - 44, y + 74, sub, 26, GRIS, "end", ".04em")
    else:
        w, h, m, rh = 1080, 900, 72, 230
        body = mono(m, 112, kick.split(" · ")[0], 40, spacing=".08em") + bezel(m, 152, w - 2 * m, rh * 3 + 24)
        for i, (title, sub) in enumerate(rows):
            y = 164 + i * rh
            if i:
                body += f'<path d="M{m + 36} {y}H{w - m - 36}" stroke="#1A1A1A" stroke-width="2"/>'
            d, _, _ = K.dots(f"0{i + 1}", m + 40, y + 52, 14, grid=.08, pid=f"s{i}")
            body += d + sans(m + 240, y + 104, title, 60) + mono(m + 242, y + 162, sub, 36, GRIS, spacing="0")
    return frame(w, h, body), (w, h)


def demo_mobile(lang, n):
    """The terminal for phones: 1080 wide, 28 px mono (about 9 px on a phone, the most a 57-character line allows)."""
    lines = K.DEMO[lang]
    d, _, _ = K.dots("kingdom-starter", 40, 40, 4, pid="g")
    body = d + mono(1040, 70, K.TXT[lang]["demo"], 24, GRIS, "end", ".06em") + f'<path d="M24 104H1056" stroke="{LINEA}" stroke-width="2"/>'
    for i, (text, color) in enumerate(lines[:n]):
        y, run = 168 + i * 50, color == "run"
        body += ((red(44, y - 9, 7) if run else "")
                 + f'<text x="64" y="{y}" font-family="{K.MONO}" font-size="28" fill="{BLANCO if run else color}" '
                 f'xml:space="preserve">{escape(text)}</text>')
    return frame(1080, 740, body)


# ---------------------------------------------------------------- steps, demo (the old SVG designs, in raster)
def zoomed(svg_text, k):
    w, h = (int(n) for n in __import__("re").search(r'width="(\d+)" height="(\d+)"', svg_text).groups())
    return svg_text.replace(f'width="{w}" height="{h}"', f'width="{w * k:g}" height="{h * k:g}"', 1), (int(w * k), int(h * k))


def demo_frame(lang, n):
    """The terminal with its first n lines (the running task carries the red LED)."""
    lines = K.DEMO[lang]
    d, _, _ = K.dots("kingdom-starter", 40, 30, 2.6, pid="g")
    body = d + K.mono(920, 52, K.TXT[lang]["demo"], 14, GRIS, "end") + f'<path d="M24 76H936" stroke="{LINEA}"/>'
    for i, (text, color) in enumerate(lines[:n]):
        y, run = 122 + i * 38, color == "run"
        body += ((K.red_led(46, y - 7, 5) if run else "")
                 + f'<text x="64" y="{y}" font-family="{K.MONO}" font-size="20" fill="{BLANCO if run else color}" '
                 f'xml:space="preserve">{escape(text)}</text>')
    return K.svg(960, 560, body, "demo")


# ---------------------------------------------------------------- the camera: Chrome + ffmpeg
def find_chrome():
    cands = [os.environ.get("CHROME"), "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe",
             "/mnt/c/Program Files (x86)/Google/Chrome/Application/chrome.exe",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    cands += [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")]
    return next((c for c in cands if c and Path(c).exists()), None)


def native(p, exe):
    if exe.endswith(".exe"):   # Windows Chrome from WSL
        return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()
    return str(p)


def shoot(exe, svgs, size, out_dir, tag, cols=4):
    """Photographs a list of SVG frames (same size) and returns their PNG paths, in order."""
    w, h = size
    css = K.font_css("archivo-400", "archivo-600")
    paths, per = [], cols * 4
    for s in range(0, len(svgs), per):
        chunk = svgs[s:s + per]
        c = min(cols, len(chunk))
        r = math.ceil(len(chunk) / c)
        page = out_dir / f"{tag}-{s}.html"
        page.write_text(f'<!doctype html><meta charset="utf-8"><style>{css}html,body{{margin:0;background:transparent}}'
                        f'body{{display:grid;grid-template-columns:repeat({c},{w}px);grid-auto-rows:{h}px}}'
                        f'svg{{display:block}}</style>' + "".join(f"<div>{x}</div>" for x in chunk), encoding="utf-8")
        sheet = out_dir / f"{tag}-{s}.png"
        sheet.touch()
        url = "file:///" + native(page, exe).replace("\\", "/").lstrip("/")
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                        "--default-background-color=00000000", "--force-device-scale-factor=1",
                        "--virtual-time-budget=3000", "--run-all-compositor-stages-before-draw", f"--window-size={c * w},{r * h}",
                        f"--screenshot={native(sheet, exe)}", url], capture_output=True, timeout=300)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(sheet), "-vf", f"untile={c}x{r}",
                        str(out_dir / f"{tag}-{s}-%03d.png")], check=True)
        paths += [out_dir / f"{tag}-{s}-{i + 1:03d}.png" for i in range(len(chunk))]
    return paths


def webp_anim(frames, durations, out):
    lista = frames[0].parent / (out.stem + ".txt")
    rows = []
    for f, d in zip(frames, durations):
        rows += [f"file '{f}'", f"duration {d / 1000:.3f}"]
    rows.append(f"file '{frames[-1]}'")
    lista.write_text("\n".join(rows) + "\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-vf",
                    "format=yuva420p", "-c:v", "libwebp_anim", "-lossless", "0", "-quality", "85",
                    "-compression_level", "4", "-loop", "1", "-vsync", "vfr", str(out)], check=True)


def webp(png, out, quality=90):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(png), "-c:v", "libwebp", "-quality", str(quality),
                    "-compression_level", "6", str(out)], check=True)


def png(src, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-compression_level", "9", str(out)], check=True)


def write_all(tests):
    exe = find_chrome()
    if not exe or not shutil.which("ffmpeg"):
        print("raster: skipped (needs Chrome or Chromium and ffmpeg; CHROME=<path> to point at Chrome)")
        return []
    tmp = HERE / ".raster-tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    made = []
    try:
        times = list(range(0, END, 80))
        for lang, sfx in (("en", ""), ("es", ".es")):
            for mobile, part in ((False, ""), (True, "-mobile")):
                svgs = [header(tests, lang, mobile, t, f"{lang}{part}{t}")[0] for t in times]
                still, size = header(tests, lang, mobile, None, "still")
                shots = shoot(exe, svgs + [still], size, tmp, f"h{part}{lang}")
                webp_anim(shots, [80] * (len(shots) - 1) + [100], HERE / f"header{part}{sfx}.webp")
                png(shots[-1], HERE / f"header{part}-still{sfx}.png")
                made += [f"header{part}{sfx}.webp", f"header{part}-still{sfx}.png"]
                for name, fn in (("paths", card_paths), ("pillars", card_pillars), ("night", card_night)):
                    svg_text, size = fn(lang, mobile)
                    [shot] = shoot(exe, [svg_text], size, tmp, f"{name}{part}{lang}")
                    webp(shot, HERE / f"card-{name}{part}{sfx}.webp")
                    made.append(f"card-{name}{part}{sfx}.webp")
            for mobile, part in ((False, ""), (True, "-mobile")):
                svg_text, size = card_steps(lang, mobile)
                [shot] = shoot(exe, [svg_text], size, tmp, f"steps{part}{lang}")
                webp(shot, HERE / f"steps{part}{sfx}.webp")
                made.append(f"steps{part}{sfx}.webp")
            n = len(K.DEMO[lang])
            frames = [zoomed(demo_frame(lang, k), 1.5)[0] for k in range(1, n + 1)]
            shots = shoot(exe, frames, (1440, 840), tmp, f"demo{lang}")
            webp_anim(shots, [700] * (n - 1) + [100], HERE / f"demo{sfx}.webp")
            webp(shots[-1], HERE / f"demo-still{sfx}.webp")
            shots = shoot(exe, [demo_mobile(lang, k) for k in range(1, n + 1)], (1080, 740), tmp, f"demom{lang}")
            webp_anim(shots, [700] * (n - 1) + [100], HERE / f"demo-mobile{sfx}.webp")
            webp(shots[-1], HERE / f"demo-mobile-still{sfx}.webp")
            made += [f"demo{sfx}.webp", f"demo-still{sfx}.webp", f"demo-mobile{sfx}.webp", f"demo-mobile-still{sfx}.webp"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return made


if __name__ == "__main__":
    arg = sys.argv[sys.argv.index("--tests") + 1] if "--tests" in sys.argv else None
    tests = tuple(int(n) for n in arg.split("/")) if arg else K.run_tests()
    print(f"tests {tests[0]}/{tests[1]}")
    print("\n".join(write_all(tests)))
