#!/usr/bin/env python3
"""Draws every image of the repo with code, in the Lio2K brand language (no AI, no mascots).

    python3 assets/make_assets.py

Black with grain, paper text, a brown seal as the only accent. Chrome with real reflections on two pieces only:
the king's crown and the shine of the "Lio" seal. Wide italic (Anybody 900) for names, Archivo for labels and the
system mono for commands and data. Fonts are OFL and live in assets/fonts/; they are embedded in each SVG so
GitHub shows them, and in web/index.html between the "fonts:start" and "fonts:end" markers.
Outputs: banner.svg (animated ribbon) + banner-still.svg (prefers-reduced-motion), both in en/es;
sticker-king.{en,es}.svg (the crown seal), sticker-brake.{en,es}.svg, sticker-signature.svg (the brown "Lio"
seal), badge-*.svg, steps.{en,es}.svg and demo.{en,es}.svg. Deterministic, stdlib only.
"""
import base64
import re
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
FONTS = HERE / "fonts"
NEGRO, CARBON, PAPEL, NIEBLA = "#0E0E0F", "#1C1C1E", "#F2EFE8", "#9A9A9F"
MARRON, MARRON_LUZ = "#7A4A2E", "#C08A5E"
MONO = "ui-monospace,'Cascadia Mono',Consolas,Menlo,monospace"
FACES = {"anybody": ("Anybody", "italic", 900), "archivo-400": ("Archivo", "normal", 400),
         "archivo-600": ("Archivo", "normal", 600)}


def font_css(*names):
    out = []
    for name in names:
        family, style, weight = FACES[name]
        data = base64.b64encode((FONTS / f"{name}.woff2").read_bytes()).decode()
        out.append(f"@font-face{{font-family:{family};font-style:{style};font-weight:{weight};"
                   f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return "".join(out)


DEFS = f"""<defs>
<linearGradient id="cromo" x1="0" y1="-44" x2="0" y2="42" gradientUnits="userSpaceOnUse">
 <stop offset="0" stop-color="#ffffff"/><stop offset=".3" stop-color="#dde1e6"/><stop offset=".46" stop-color="#959ca4"/>
 <stop offset=".5" stop-color="#1f2226"/><stop offset=".6" stop-color="#40454c"/><stop offset=".82" stop-color="#c6ccd2"/>
 <stop offset="1" stop-color="#f7f8f9"/></linearGradient>
<linearGradient id="vinilo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2b2b2e"/>
 <stop offset=".45" stop-color="#121213"/><stop offset="1" stop-color="#050505"/></linearGradient>
<linearGradient id="brillo" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
 <stop offset=".46" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".5"/>
 <stop offset=".54" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<filter id="relieve" x="-15%" y="-15%" width="130%" height="140%">
 <feDropShadow dx="0" dy="1" stdDeviation=".3" flood-color="#000" flood-opacity=".55"/>
 <feDropShadow dx="0" dy="8" stdDeviation="7" flood-color="#000" flood-opacity=".55"/></filter>
<filter id="grano" x="0" y="0" width="100%" height="100%">
 <feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="4" stitchTiles="stitch"/>
 <feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 1.6 -.3"/></filter>
</defs>"""


def svg(w, h, body, label, fonts=(), css="", grain=True):
    style = f"<style>{font_css(*fonts)}{css}</style>" if fonts or css else ""
    back = (f'<rect width="{w}" height="{h}" fill="{NEGRO}"/>'
            f'<rect width="{w}" height="{h}" filter="url(#grano)" opacity=".09"/>') if grain else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{escape(label)}">{style}{DEFS}{back}{body}</svg>\n')


def wide(x, y, text, size, fill=PAPEL, anchor="start", extra=""):
    """Anybody 900 italic, spacing -4.5 %: names, titles, the ribbon."""
    return (f'<text x="{x}" y="{y}" font-family="Anybody,sans-serif" font-style="italic" font-weight="900" '
            f'font-size="{size}" letter-spacing="{-size * .045:.2f}" fill="{fill}" text-anchor="{anchor}" {extra}>'
            f'{escape(text)}</text>')


def label(x, y, text, size=11, fill=NIEBLA, anchor="start", extra=""):
    """Archivo 600 in capitals, +8 %: labels and the drop line."""
    return (f'<text x="{x}" y="{y}" font-family="Archivo,sans-serif" font-weight="600" font-size="{size}" '
            f'letter-spacing="{size * .08:.2f}" fill="{fill}" text-anchor="{anchor}" {extra}>'
            f'{escape(text.upper())}</text>')


def mono(x, y, text, size=14, fill=NIEBLA, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'{extra} xml:space="preserve">{escape(text)}</text>')


# ---------------------------------------------------------------- the two chrome pieces
CROWN = "M-52 -26 L-24 -2 L0 -38 L24 -2 L52 -26 L46 22 L46 36 L-46 36 L-46 22 Z"


def chrome_crown():
    """The king's crown: paper die-cut, thin black outline, chrome with a dark horizon and one diagonal shine."""
    return (f'<path d="{CROWN}" fill="{PAPEL}" stroke="{PAPEL}" stroke-width="12" stroke-linejoin="round"/>'
            f'<path d="{CROWN}" fill="url(#cromo)" stroke="{NEGRO}" stroke-width="1.6" stroke-linejoin="round"/>'
            f'<path d="M-45 22 H45" stroke="{NEGRO}" stroke-width="1.4"/>'
            f'<clipPath id="c-crown"><path d="{CROWN}"/></clipPath>'
            f'<rect x="-56" y="-40" width="112" height="80" fill="url(#brillo)" clip-path="url(#c-crown)"/>')


def ring(id_, text, r=74, size=11.5):
    path = f"M{-r} 0 a{r} {r} 0 1 1 {2 * r} 0 a{r} {r} 0 1 1 {-2 * r} 0"
    return (f'<path id="{id_}" d="{path}" fill="none"/>'
            f'<text font-family="Archivo,sans-serif" font-weight="600" font-size="{size}" fill="{PAPEL}">'
            f'<textPath href="#{id_}" textLength="{2 * 3.1416 * r - 6:.0f}" lengthAdjust="spacing">'
            f'{escape(text)}</textPath></text>')


TXT = {
    "en": {"ring": "THE KING · PLANS THE NEXT STEP · ", "brake": "THE BRAKE SAYS NO",
           "drop": "agents for Claude Code", "line2": "a team of Claude Code agents that corrects itself",
           "ribbon": "one queue — brakes on — every mistake, a lesson — night shift — ",
           "steps": [("double click", "instalar.bat · instalar.sh"), ("4 questions", "name · what for · tokens · signature"),
                     ("talk to\nthe king", "the web opens by itself")],
           "step": "step", "demo": "the workshop at work"},
    "es": {"ring": "EL REY · ENCARGA EL SIGUIENTE PASO · ", "brake": "EL FRENO DICE QUE NO",
           "drop": "agentes para Claude Code", "line2": "un equipo de agentes de Claude Code que se autocorrige",
           "ribbon": "una cola — frenos puestos — cada error, una lección — modo noche — ",
           "steps": [("doble clic", "instalar.bat · instalar.sh"), ("4 preguntas", "nombre · para qué · tokens · firma"),
                     ("habla con\nel rey", "la web se abre sola")],
           "step": "paso", "demo": "el taller trabajando"},
}


def s_king(L, uid="k"):
    """The king's seal: black vinyl, paper die-cut, text in the ring, the chrome crown in the middle."""
    return (f'<g filter="url(#relieve)"><circle r="100" fill="{PAPEL}"/><circle r="94" fill="url(#vinilo)"/>'
            f'<circle r="60" fill="none" stroke="{MARRON_LUZ}" stroke-width="2"/>'
            + ring(f"ring-{uid}", L["ring"])
            + f'<g transform="translate(0 4) scale(.78)">{chrome_crown()}</g>'
            f'<clipPath id="c-seal-{uid}"><circle r="94"/></clipPath>'
            f'<rect x="-94" y="-94" width="188" height="188" fill="url(#brillo)" opacity=".35" '
            f'clip-path="url(#c-seal-{uid})"/></g>')


def s_signature():
    """The brand seal: brown, paper die-cut, LIO2K in the ring and "Lio" in the middle, with one real shine."""
    return (f'<g filter="url(#relieve)"><circle r="94" fill="{PAPEL}"/><circle r="86" fill="{MARRON}"/>'
            f'<circle r="62" fill="none" stroke="{PAPEL}" stroke-width="1.5" opacity=".7"/>'
            + ring("ring-lio", "LIO2K · HECHO EN CASA · DE NOCHE · ", r=72, size=12.5)
            + wide(0, 14, "Lio", 42, anchor="middle")
            + '<clipPath id="c-lio"><circle r="86"/></clipPath>'
            '<rect x="-86" y="-86" width="172" height="172" fill="url(#brillo)" opacity=".45" '
            'clip-path="url(#c-lio)"/></g>')


def s_brake(L):
    """kingdom-guard's sticker: git add -A crossed out, black vinyl with a paper die-cut."""
    return (f'<g filter="url(#relieve)"><rect x="-140" y="-56" width="280" height="112" rx="12" fill="{PAPEL}"/>'
            f'<rect x="-134" y="-50" width="268" height="100" rx="7" fill="url(#vinilo)"/>'
            + wide(-112, 4, "git add -A", 27)
            + f'<path d="M-116 -6 C-76 2 -40 -16 0 -6 S 70 -14 108 -9" stroke="{MARRON_LUZ}" stroke-width="5" '
              'fill="none" stroke-linecap="round"/>'
            + label(-112, 34, L["brake"], 12, PAPEL)
            + '<rect x="-134" y="-50" width="268" height="100" rx="7" fill="url(#brillo)" opacity=".4"/></g>')


# ---------------------------------------------------------------- banner, badges, steps, demo
def banner(animated=True, lang="en"):
    L, w, h = TXT[lang], 1280, 480
    run = L["ribbon"] * 3
    css = ("" if not animated else
           ".corre{animation:corre 48s linear infinite;transform-box:fill-box}"
           "@keyframes corre{to{transform:translateX(-50%)}}"
           "@media (prefers-reduced-motion:reduce){.corre{animation:none}}")
    ribbon = (f'<g transform="rotate(-4 640 150)"><g filter="url(#relieve)">'
              f'<rect x="-80" y="122" width="1440" height="54" fill="{PAPEL}"/></g>'
              f'<clipPath id="c-ribbon"><rect x="-80" y="122" width="1440" height="54"/></clipPath>'
              f'<g clip-path="url(#c-ribbon)">{wide(-40, 161, run + run, 30, NEGRO, extra='class="corre"')}</g></g>')
    body = (label(48, 44, L["drop"]) + label(w - 48, 44, "LIO2K", anchor="end", fill=PAPEL)
            + ribbon
            + f'<g transform="translate(1132 296) rotate(6)">{s_king(L, "b")}</g>'
            + wide(40, 372, "kingdom", 124)
            + mono(48, 420, "STARTER 001 · v0.1 · MIT", 14, PAPEL)
            + mono(48, 442, L["line2"], 14, NIEBLA))
    return svg(w, h, body, "kingdom-starter · " + L["line2"], ("anybody", "archivo-600"), css)


BADGES = [("license", "License", "MIT", False), ("python", "Python", "3.10+", False),
          ("deps", "Dependencies", "None", False), ("tests", "Tests", "unittest", False),
          ("claude", "Built for", "Claude Code", False), ("brakes", "Brakes", "kingdom-guard", False),
          ("lio", "Made by", "Lio", True)]


def badge(key, left, right, seal):
    """Two halves: label in black with fog text, value in paper (brown for the maker), 4 px radius, paper border."""
    lw, rw = 18 + len(left) * 7.6, 18 + len(right) * 7.6
    w, h = lw + rw + 4, 26
    body = (f'<rect x="1" y="1" width="{w - 2:.1f}" height="{h - 2}" rx="4" fill="{PAPEL}"/>'
            f'<rect x="2" y="2" width="{lw:.1f}" height="{h - 4}" rx="3" fill="{NEGRO}"/>'
            f'<rect x="{2 + lw:.1f}" y="2" width="{rw:.1f}" height="{h - 4}" rx="3" fill="{MARRON if seal else PAPEL}"/>'
            + label(round(2 + lw / 2, 1), 17, left, 11, NIEBLA, "middle")
            + label(round(2 + lw + rw / 2, 1), 17, right, 11, PAPEL if seal else NEGRO, "middle"))
    return svg(int(w + 1), h, body, f"{left}: {right}", ("archivo-600",), grain=False)


def steps(lang):
    L, w, h = TXT[lang], 1180, 300
    out = ""
    for i, (title, sub) in enumerate(L["steps"]):
        x = 20 + i * 390
        lines = title.split("\n")
        out += (f'<rect x="{x}" y="30" width="360" height="240" rx="4" fill="#121214" stroke="#ffffff1f"/>'
                + label(x + 28, 66, f'{L["step"]} 0{i + 1}', 11, NIEBLA)
                + "".join(wide(x + 26, 128 + k * 28, line, 28) for k, line in enumerate(lines))
                + mono(x + 28, 238, sub, 14, NIEBLA))
        if i < 2:
            out += mono(x + 375, 156, "→", 18, NIEBLA, "middle")
    out += f'<circle cx="{20 + 2 * 390 + 332}" cy="62" r="5" fill="{MARRON_LUZ}"/>'
    return svg(w, h, out, " → ".join(s[0].replace(chr(10), " ") for s in L["steps"]), ("anybody", "archivo-600"))


DEMO = {
    "en": [("$ bash instalar.sh", PAPEL), ("✓ All set: Python, git, Claude Code", PAPEL),
           ("Easy mode · What is your kingdom called? Ann's Workshop", NIEBLA),
           ("What do you want it for?  1. crazy-ideas factory", NIEBLA),
           ("How many tokens per week, in API USD? [20]: 15", NIEBLA),
           ("✓ Kingdom 'Ann's Workshop' is ready.", PAPEL),
           ("#1 running  app/researcher   Is there demand for it?", MARRON_LUZ),
           ("#2 done     app/guard        VERDICT: OK: cite sources", PAPEL),
           ("#3 done     app/guard        VERDICT: FAIL → lesson", PAPEL),
           ("#4 queued   kingdom/king     plan the next step", NIEBLA),
           ("☾ night mode until 08:00 · summary in the morning", PAPEL)],
    "es": [("$ bash instalar.sh", PAPEL), ("✓ Todo listo: Python, git, Claude Code", PAPEL),
           ("Modo fácil · ¿Cómo se llama tu reino? Taller de Ana", NIEBLA),
           ("¿Para qué lo quieres?  1. fábrica de ideas locas", NIEBLA),
           ("¿Cuántos tokens a la semana, en USD? [20]: 15", NIEBLA),
           ("✓ Reino «Taller de Ana» listo.", PAPEL),
           ("#1 running  app/investigador  ¿Hay demanda?", MARRON_LUZ),
           ("#2 done     app/guardia       VEREDICTO: OK: cita fuentes", PAPEL),
           ("#3 done     app/guardia       VEREDICTO: FALLA → lección", PAPEL),
           ("#4 queued   reino/rey         siguiente paso", NIEBLA),
           ("☾ modo noche hasta las 08:00 · resumen por la mañana", PAPEL)],
}


def demo(lang):
    total, step, lines = 18.0, 1.2, DEMO[lang]
    css = []
    body = []
    for i, (text, color) in enumerate(lines):
        start = (0.6 + i * step) / total * 100
        css.append(f"@keyframes l{i}{{0%,{start:.1f}%{{opacity:0}}{start + 2:.1f}%,94%{{opacity:1}}100%{{opacity:0}}}}"
                   f".l{i}{{animation:l{i} {total}s linear infinite;opacity:0}}")
        body.append(f'<text class="l{i}" x="64" y="{112 + i * 28}" font-family="{MONO}" font-size="15" '
                    f'fill="{color}" xml:space="preserve">{escape(text)}</text>')
    css.append("@media (prefers-reduced-motion:reduce){text{animation:none!important;opacity:1!important}}")
    frame = (f'<rect x="24" y="24" width="1052" height="392" rx="4" fill="#121214" stroke="#ffffff1f"/>'
             f'<path d="M24 66 H1076" stroke="#ffffff1f"/>'
             + "".join(f'<circle cx="{48 + k * 16}" cy="45" r="4" fill="#2a2a2e"/>' for k in range(3))
             + label(1052, 49, TXT[lang]["demo"], 11, NIEBLA, "end")
             + label(104, 49, "kingdom-starter", 11, PAPEL))
    return svg(1100, 440, frame + "".join(body), "demo", ("archivo-600",), "".join(css))


def inject_web_fonts():
    """Puts the same fonts into web/index.html (the local web serves only images, so they travel inline)."""
    page = HERE.parent / "web" / "index.html"
    text = page.read_text(encoding="utf-8")
    new = re.sub(r"/\* fonts:start \*/.*?/\* fonts:end \*/",
                 lambda m: "/* fonts:start */" + font_css("anybody", "archivo-400", "archivo-600") + "/* fonts:end */",
                 text, flags=re.S)
    if new != text:
        page.write_text(new, encoding="utf-8")


def write_all():
    files = {"banner.svg": banner(True), "banner-still.svg": banner(False),
             "banner.es.svg": banner(True, "es"), "banner-still.es.svg": banner(False, "es"),
             "sticker-signature.svg": svg(220, 220, f'<g transform="translate(110 106) rotate(-4)">{s_signature()}</g>',
                                          "Lio · github.com/Lio2K", ("anybody", "archivo-600"), grain=False)}
    for lang in ("en", "es"):
        L = TXT[lang]
        files[f"sticker-king.{lang}.svg"] = svg(240, 240, f'<g transform="translate(120 116) rotate(-5)">'
                                                f'{s_king(L)}</g>', L["ring"].strip(" ·"), ("archivo-600",), grain=False)
        files[f"sticker-brake.{lang}.svg"] = svg(320, 160, f'<g transform="translate(160 76) rotate(-3)">'
                                                 f'{s_brake(L)}</g>', "git add -A · " + L["brake"],
                                                 ("anybody", "archivo-600"), grain=False)
        files[f"steps.{lang}.svg"] = steps(lang)
        files[f"demo.{lang}.svg"] = demo(lang)
    for key, left, right, seal in BADGES:
        files[f"badge-{key}.svg"] = badge(key, left, right, seal)
    for name, text in files.items():
        (HERE / name).write_text(text, encoding="utf-8")
    inject_web_fonts()
    return sorted(files)


if __name__ == "__main__":
    print("\n".join(write_all()))
