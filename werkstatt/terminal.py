"""Zeichnet das animierte Terminal und schreibt die README dazu.

Aufruf: python werkstatt/terminal.py <CascadiaMono.ttf>

GitHub erlaubt in Bildern weder Skripte noch nachgeladene Schriften. Deshalb
ist jeder Buchstabe eine Kontur, und alle Bewegung läuft über CSS. Die Seite
besteht aus Streifen, die nahtlos untereinander liegen. So bleibt jedes
Projekt einzeln anklickbar.
"""
import math
import random
import sys
import textwrap
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).parent.parent
OUT = ROOT / "bilder"
T = 27.0  # Sekunden je Durchlauf
BG, BAR, EDGE, TEXT, SOFT = "#0a110c", "#122117", "#24482f", "#d9f5df", "#84b591"
LIME, AMBER, GREEN, RED = "#7df5a0", "#e9c55f", "#35d96f", "#ff8a7a"
SHADES = ["#effff3", "#97f5b1", "#45cf74", "#268a4b"]
SMOOTH = "cubic-bezier(.2,.75,.2,1)"


class Mono:
    def __init__(self, file, weight):
        font = instantiateVariableFont(TTFont(file), {"wght": weight})
        self.cmap, self.glyphs = font.getBestCmap(), font.getGlyphSet()
        self.upm = font["head"].unitsPerEm
        self.advance = self.glyphs["zero"].width / self.upm

    def path(self, chars, size):
        """chars: Folge von (Zeichen, x, Grundlinie)"""
        s = size / self.upm
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".removesuffix(".0"))
        for c, x, y in chars:
            if c != " ":
                self.glyphs[self.cmap[ord(c)]].draw(TransformPen(pen, (s, 0, 0, -s, x, y)))
        return pen.getCommands()


class Scene:
    def __init__(self, regular, bold, small):
        self.fonts, self.small = {400: regular, 700: bold}, small
        self.css, self.body, self.n = [], [], 0
        self.cursor = []
        if small:
            self.W, self.H, self.fs, self.lh = 360, 586, 13.6, 23
            self.left, self.top = 22, 344
            self.gx, self.gy, self.gs = 87, 62, .72
        else:
            self.W, self.H, self.fs, self.lh = 880, 452, 17.5, 30
            self.left, self.top = 366, 94
            self.gx, self.gy, self.gs = 50, 78, 1.04
        self.cw = regular.advance * self.fs

    # Bewegung ---------------------------------------------------------
    def anim(self, points):
        """points: (Sekunde, CSS, optionale Kurve bis zum nächsten Punkt)"""
        self.n += 1
        frames = "".join(
            f"{max(0, min(100, p[0] / T * 100)):.3f}%{{{p[1]}{';animation-timing-function:' + p[2] if len(p) > 2 else ''}}}"
            for p in points)
        self.css.append(f"@keyframes a{self.n}{{{frames}}}.a{self.n}{{animation:a{self.n} {T:g}s linear infinite}}")
        return f"a{self.n}"

    def shown(self, a, b, fade=.004):
        pts = [(0, "opacity:0"), (a, "opacity:0"), (a + fade, "opacity:1")] if a > 0 else [(0, "opacity:1")]
        pts += [(b, "opacity:1"), (b + .004, "opacity:0"), (T, "opacity:0")] if b < T else [(T, "opacity:1")]
        return self.anim(pts)

    def text(self, s, x, y, fill, size=None, weight=400):
        size = size or self.fs
        cw = self.fonts[weight].advance * size
        d = self.fonts[weight].path([(c, x + i * cw, y) for i, c in enumerate(s)], size)
        return f'<path fill="{fill}" d="{d}"/>'

    def part(self, a, b, content, fade=.004):
        """Inhalt, der von a bis b zu sehen ist. Ohne Bewegung bleibt nur die erste Szene stehen."""
        still = "" if b == self.first_end else ' opacity="0"'
        self.body.append(f'<g class="{self.shown(a, b, fade)}"{still}>{content}</g>')

    # Geist ------------------------------------------------------------
    def ghost(self, hops, leave):
        cols, rows, cw, lh = 27, 21, 9.6, 15.6
        fs = cw / self.fonts[700].advance
        w, h = cols * cw, rows * lh
        rnd, word = random.Random(35), "phantom"
        cells = []
        for r in range(rows):
            for c in range(cols):
                x, y = (c + .5) * cw, (r + .5) * lh
                dx = (x - w / 2) / (w / 2)
                if y < w / 2 and dx ** 2 + ((w / 2 - y) / (w / 2)) ** 2 > 1:
                    continue
                if y > h - 40 * (.5 - .5 * math.cos(dx * math.pi * 4 + math.pi)) - 4:
                    continue
                light = .9 * (dx + .35) ** 2 + .55 * (y / h) + rnd.uniform(-.12, .12)
                cells.append((word[(c + r * 3) % 7], c * cw, r * lh + lh * .8, r, min(3, max(0, int(light * 2.6)))))

        def glyphs(some):
            return "".join(
                f'<path fill="{SHADES[k]}" d="{self.fonts[700].path([(c, x, y) for c, x, y, _, s in some if s == k], fs)}"/>'
                for k in range(4) if any(s == k for *_, s in some))

        # Erst fliegen die Buchstaben zusammen, am Ende wieder auseinander.
        formed, loose = 2.4, ""
        parts = [[] for _ in range(44)]
        for cell in cells:
            rnd.choice(parts).append(cell)
        for some in parts:
            angle, far = rnd.uniform(0, 2 * math.pi), rnd.uniform(60, 190)
            off = f"transform:translate({math.cos(angle) * far:.0f}px,{math.sin(angle) * far:.0f}px);opacity:0"
            on = "transform:translate(0px,0px);opacity:1"
            a, z = rnd.uniform(.1, .9), leave + rnd.uniform(0, .4)
            loose += (f'<g class="{self.anim([(0, off), (a, off, SMOOTH), (a + 1.4, on), (z, on, "cubic-bezier(.6,0,.9,.4)"), (z + .75, off), (T, off)])}">'
                      f"{glyphs(some)}</g>")
        swap = self.anim([(0, "opacity:1"), (formed, "opacity:1"), (formed + .002, "opacity:0"),
                          (leave - .002, "opacity:0"), (leave, "opacity:1"), (T, "opacity:1")])
        whole = ""
        for r in range(rows):  # Jede Zeile schwingt etwas später: Der Saum weht.
            amp, pts = .8 + 7 * (r / rows) ** 1.6, [(0, "transform:translateX(0px)")]
            t = formed
            while t < leave:
                ease = min(1, (t - formed) / 1.2, (leave - t) / .8)
                pts.append((t, f"transform:translateX({amp * ease * math.sin(t * 2.1 - r * .34):.2f}px)"))
                t += .2
            pts += [(leave, "transform:translateX(0px)"), (T, "transform:translateX(0px)")]
            whole += f'<g class="{self.anim(pts)}">{glyphs([c for c in cells if c[3] == r])}</g>'
        body = f'<g class="{self.shown(formed, leave)}">{whole}</g><g class="{swap}" opacity="0">{loose}</g>'

        # Augen: schauen zum Text, blinzeln und kneifen sich beim Hüpfen zusammen.
        look, blink = [(0, "transform:translate(0px,0px)"), (2.8, "transform:translate(0px,0px)", SMOOTH)], [(0, "transform:scaleY(1)")]
        side = "transform:translate(1px,7px)" if self.small else "transform:translate(8px,1px)"
        look += [(3.2, side), (leave - .7, side, SMOOTH), (leave - .3, "transform:translate(0px,0px)"), (T, "transform:translate(0px,0px)")]
        for t in sorted([4.6, 7.6, 11.3, 16.2, 17.0, 21.6] + [q + .02 for q in hops]):
            hold = .5 if any(abs(t - q) < .1 for q in hops) else .05
            blink += [(t, "transform:scaleY(1)"), (t + .08, "transform:scaleY(.12)"), (t + .08 + hold, "transform:scaleY(.12)"), (t + .2 + hold, "transform:scaleY(1)")]
        blink.append((T, "transform:scaleY(1)"))
        lid = self.anim(blink)
        self.css.append(f".{lid}{{transform-origin:0 {h * .37:.0f}px}}")
        eyes = "".join(f'<rect x="{w * q - 21:.1f}" y="{h * .37 - 32:.1f}" width="42" height="64" rx="21" fill="#040805"/>'
                       f'<circle cx="{w * q + 7:.1f}" cy="{h * .37 - 13:.1f}" r="7" fill="#fff"/>' for q in (.32, .68))
        eyes = f'<g class="{self.shown(1.5, leave + .25, .3)}"><g class="{self.anim(look)}"><g class="{lid}">{eyes}</g></g></g>'

        # Schweben, dazu ein Hüpfer bei jeder guten Nachricht.
        pts, t = [], 0.0
        while t <= T + .001:
            jump = sum(-26 * math.sin(math.pi * (t - q) / .6) for q in hops if 0 < t - q < .6)
            pts.append((t, f"transform:translateY({-6 * math.sin(2 * math.pi * t / (T / 6)) + jump:.2f}px)"))
            t += .1
        self.body.append(f'<g transform="translate({self.gx} {self.gy}) scale({self.gs})"><g class="{self.anim(pts)}">{body}{eyes}</g></g>')

    # Eingabe ----------------------------------------------------------
    def prompt(self, t, end, row):
        y = self.top + row * self.lh
        self.part(t, end, self.text("~ $", self.left, y, GREEN))
        self.cursor.append((t, self.left + 4 * self.cw, y))

    def type(self, t, end, row, cmd):
        y, rnd = self.top + row * self.lh, random.Random(cmd)
        for i, c in enumerate(cmd):
            x = self.left + (4 + i) * self.cw
            if c != " ":
                self.part(t, end, self.text(c, x, y, TEXT))
            self.cursor.append((t, x + self.cw, y))
            t += rnd.uniform(.05, .1)

    def line(self, t, end, row, *pieces, fade=.12):
        """pieces: (Spalte, Text, Farbe)"""
        y = self.top + row * self.lh
        self.part(t, end, "".join(self.text(s, self.left + c * self.cw, y, f) for c, s, f in pieces), fade)

    def finish(self, t, end, row):
        self.prompt(t, end, row)
        self.type(end - .75, end - .001, row, "clear")

    def render(self):
        small = self.small
        s1, s2, s3, s4 = 8.2, 14.2, 20.2, 25.6
        self.first_end = s1
        W, H = self.W, self.H
        self.body.append(f'<rect width="{W}" height="{H}" fill="{BG}"/><path d="M0 38V14A14 14 0 0 1 14 0H{W - 14}a14 14 0 0 1 14 14V38z" fill="{BAR}"/>'
                         + "".join(f'<circle cx="{22 + i * 20}" cy="19" r="6" fill="{c}"/>' for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840"))))
        title, ts = "phantom", 13
        self.body.append(self.text(title, W / 2 - len(title) * self.fonts[400].advance * ts / 2, 23.5, SOFT, ts))
        self.ghost([11.9, 17.6, 22.9], 25.5)

        # Vorstellung
        self.prompt(0, s1, 0)
        self.type(.8, s1, 0, "whoami")
        big = 40 if small else 58
        name_y = self.top + self.lh * .45 + big * .82
        self.part(1.7, s1, self.text("Phantom", self.left - big * .05, name_y, GREEN, big, 700), .15)
        r = 2.85 if small else 3.05
        about = ["Ich baue Web-Apps, Windows-", "Programme und Webseiten."]
        for i, s in enumerate(about):
            self.line(1.9, s1, r + i * .9, (0, s, SOFT))
        r += 2.3
        self.prompt(2.1, s1, r)
        self.type(3.2, s1, r, "ls projekte")
        names = ["kicktime", "gruenphase", "vertretungsapp", "nexshell", "sc-dash", "ets2-dashboard"]
        for i in range(3):
            self.line(4.2 + i * .08, s1, r + 1 + i * .95, (0, names[i], LIME), (18, names[i + 3], LIME))
        self.prompt(4.5, s1, r + 4.1)
        rest = self.cursor[-1]
        self.type(s1 - .75, s1 - .001, r + 4.1, "clear")

        # Grünphase
        self.prompt(s1, s2, 0)
        self.type(s1 + .5, s2, 0, "gruenphase merge")
        for i, name in enumerate(("Dunkles Design", "Schneller Start", "Tippfehler im Menü", "Neue Mitteilungen")):
            row, ok = 1.4 + i, s1 + 2.4 + (.2, .9, .55, 1.25)[i]
            self.line(s1 + 1.9 + i * .07, s2, row, (3, name, TEXT))
            self.line(s1 + 1.9 + i * .07, ok, row, (0, "•", AMBER), (23, "wartet", SOFT))
            self.line(ok, s2, row, (0, "✓", GREEN), (23, "gemergt", GREEN), fade=.08)
        self.line(s1 + 3.8, s2, 5.8, (0, "Alle vier auf einmal erledigt.", TEXT))
        self.finish(s1 + 4.0, s2, 7.2)

        # KickTime
        self.prompt(s2, s3, 0)
        self.type(s2 + .5, s3, 0, "kicktime heute")
        for i, (hour, note, color) in enumerate((("15:00", "da hast du keine Zeit", SOFT), ("18:00", "passt", GREEN), ("21:00", "passt", GREEN))):
            self.line(s2 + 1.8 + i * .2, s3, 1.4 + i, (0, hour, TEXT), (8, note, color))
        self.line(s2 + 2.5, s3, 4.8, (0, "Ergebnis um 15:00", TEXT))
        x, y = self.left + 20 * self.cw, self.top + 4.8 * self.lh
        self.part(s2 + 2.5, s2 + 3.4, f'<rect x="{x:.1f}" y="{y - self.fs:.1f}" width="{5 * self.cw:.1f}" height="{self.fs * 1.35:.1f}" rx="3" fill="{SOFT}"/>', .12)
        self.line(s2 + 3.4, s3, 4.8, (20, "2 : 1", LIME), fade=.2)
        self.finish(s2 + 3.9, s3, 6.2)

        # VertretungsApp
        self.prompt(s3, s4, 0)
        self.type(s3 + .5, s4, 0, "vertretung morgen")
        news = s3 + 2.7
        for i, (hour, name) in enumerate((("1", "Deutsch"), ("3", "Mathe"), ("5", "Sport"))):
            row = 1.4 + i
            self.line(s3 + 1.8 + i * .07, s4, row, (0, hour, LIME), (3, name, TEXT))
            self.line(s3 + 1.8 + i * .07, news if i == 1 else s4, row, (14, "wie immer", SOFT))
        self.line(news, s4, 2.4, (14, "fällt aus", RED), fade=.15)
        y = self.top + 2.4 * self.lh - self.fs * .3
        draw = self.anim([(0, "stroke-dashoffset:1"), (news, "stroke-dashoffset:1", SMOOTH), (news + .35, "stroke-dashoffset:0"), (T, "stroke-dashoffset:0")])
        self.part(news, s4, f'<path class="{draw}" pathLength="1" stroke-dasharray="1 1" d="M{self.left + 2.7 * self.cw:.1f} {y:.1f}h{5.6 * self.cw:.1f}" stroke="{RED}" stroke-width="2.2"/>')
        self.finish(s3 + 3.4, s4, 5.8)
        self.prompt(s4, T, 0)

        pts = []
        for t, x, y in sorted(self.cursor, key=lambda c: c[0]):
            if pts:
                pts.append((t - .002, pts[-1][1]))
            pts.append((t, f"transform:translate({x:.1f}px,{y:.1f}px)"))
        pts.append((T, pts[-1][1]))
        self.css.append("@keyframes blink{0%,55%{opacity:1}56%,100%{opacity:0}}.blink{animation:blink 1.1s infinite}")
        self.body.append(f'<g class="{self.anim(pts)}" transform="translate({rest[1]:.1f} {rest[2]:.1f})"><rect class="blink" y="{-self.fs * .82:.1f}" '
                         f'width="{self.cw * .92:.1f}" height="{self.fs * 1.08:.1f}" fill="{TEXT}"/></g>')
        return self.svg(f'<path d="M0 {H + 20}V14A14 14 0 0 1 14 0H{W - 14}a14 14 0 0 1 14 14V{H + 20}z"/>')

    def svg(self, shape=None):
        """shape schneidet runde Ecken, wo das Fenster anfängt oder aufhört."""
        W, H = self.W, self.H
        shape = shape or f'<path d="M0 -20H{W}V{H + 20}H0z"/>'
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><style>' + "".join(self.css)
                + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>"
                + f'<clipPath id="card">{shape}</clipPath><g clip-path="url(#card)">' + "".join(self.body) + "</g>"
                + shape.replace("<path", f'<path fill="none" stroke="{EDGE}" stroke-width="2"') + "</svg>")


class Strip(Scene):
    """Ein ruhiger Streifen unter dem Terminal: Text oder ein Projekt."""

    def __init__(self, regular, bold, small):
        super().__init__(regular, bold, small)
        self.left, self.y = (22 if small else 50), 0
        self.wide = 40 if small else 72

    def command(self, cmd):
        self.y += 34 if self.small else 42
        self.body.append(self.text("~ $", self.left, self.y, GREEN) + self.text(cmd, self.left + 4 * self.cw, self.y, TEXT))
        self.y += 6

    def para(self, s, fill=SOFT, wide=None):
        for line in textwrap.wrap(s, wide or self.wide, break_on_hyphens=False):
            self.y += self.lh * .92
            self.body.append(self.text(line, self.left, self.y, fill))

    def project(self, name, about, tech, frames, step):
        small = self.small
        size = 19 if small else 24
        self.body.append(f'<path d="M{self.left} 1H{self.W - self.left}" stroke="{EDGE}" stroke-width="1.5"/>')
        self.y = 36 if small else 46
        self.body.append(self.text(name, self.left, self.y, GREEN, size, 700))
        under = len(name) * self.fonts[700].advance * size
        self.body.append(f'<path d="M{self.left} {self.y + 6}h{under:.1f}" stroke="{GREEN}" stroke-opacity=".55" stroke-width="1.5"/>')
        self.movie(frames, step, 15 if small else 24, self.y)
        self.y += 4
        self.para(about, TEXT, None if small else 52)
        self.para(tech, SOFT)
        self.H = round(self.y + (20 if small else 26))

    def movie(self, frames, step, size, y):
        """Kleines Daumenkino aus Zeichen, rechtsbündig."""
        n, x = len(frames), self.W - self.left - len(frames[0]) * self.fonts[700].advance * size
        self.css.append(f"@keyframes on{{0%{{opacity:1}}{100 / n:.3f}%,100%{{opacity:0}}}}.f{{animation:on {n * step:.2f}s step-end infinite}}")
        for i, frame in enumerate(frames):
            still = "" if i == n // 2 else ' opacity="0"'
            self.body.append(f'<g class="f"{still} style="animation-delay:{(i - n) * step:.2f}s">{self.text(frame, x, y, LIME, size, 700)}</g>')

    def done(self, last=False):
        W = self.W
        if last:
            self.y += 48 if not self.small else 38
            self.css.append("@keyframes blink{0%,55%{opacity:1}56%,100%{opacity:0}}.blink{animation:blink 1.1s infinite}")
            self.body.append(self.text("~ $", self.left, self.y, GREEN) + f'<rect class="blink" x="{self.left + 4 * self.cw:.1f}" y="{self.y - self.fs * .82:.1f}" '
                             f'width="{self.cw * .92:.1f}" height="{self.fs * 1.08:.1f}" fill="{TEXT}"/>')
        if self.y:
            self.H = max(self.H if self.H < 300 else 0, round(self.y + (24 if self.small else 30)))
        self.body.insert(0, f'<rect width="{W}" height="{self.H}" fill="{BG}"/>')
        return self.svg(f'<path d="M0 -20V{self.H - 14}a14 14 0 0 0 14 14H{W - 14}a14 14 0 0 0 14 -14V-20z"/>' if last else None)


HELLO = ("Die meisten meiner Programme fangen damit an, dass mir selbst etwas fehlt: ein Dock für Windows, "
         "ein zweiter Bildschirm fürs Weltraumspiel oder ein Vertretungsplan, der von allein Bescheid sagt.")
KI = ["KI ist für mich Unterstützung beim Entwickeln. Was gebaut wird und wie es funktionieren soll, entscheide ich. "
      "Blind Code erzeugen lassen reicht mir nicht: Ich will verstehen, wie meine Programme aufgebaut sind, "
      "teste sie selbst und bessere nach, bis alles stimmt.",
      "Mit Jarvis habe ich auch einen eigenen Sprachassistenten gebaut. Er läuft auf meinem PC, hört auf "
      "„Hey Jarvis“ und bedient Programme für mich."]
HOBBYS = "Im Flugsimulator den A320 fliegen, in Star Citizen unterwegs sein, Fußball schauen."


def road(i):
    lane = "".join("▁" if (k + i) % 4 else " " for k in range(12))
    return lane[:3] + "███▄" + lane[7:]


def stars(i):
    sky = "· *  •  ·   * · •   ·  *  "
    return "".join(sky[(k + i) % len(sky)] for k in range(12))


BALL = list(range(1, 10)) + [10, 10] + list(range(9, 1, -1))
PROJECTS = [
    ("nexshell", "NexShell", "Phantom-35/NexShell", "Dynamic Island und Dock für Windows 11. Fenster fließen beim Minimieren weich ins Dock.",
     "C# und WPF, noch in Arbeit", ["█" * n + "▁" * (12 - n) for n in (12, 12, 12, 11, 9, 6, 3, 1, 0, 0, 0, 1, 3, 6, 9, 11)], .11),
    ("kicktime", "KickTime", "KicktimeApps/Kicktime2028", "Zeigt, welche Spiele der EM 2028 in deine freie Zeit passen. Ergebnisse bleiben verdeckt, bis du sie sehen willst.",
     "React, TanStack Start und Supabase", ["[" + " " * (b - 1) + "●" + " " * (10 - b) + "]" for b in BALL], .11),
    ("gruenphase", "Grünphase", "Phantom-35/gruenphase", "Sammelt offene Pull Requests aus allen Repos. Was grün ist, lässt sich auf einmal mergen.",
     "JavaScript ohne Abhängigkeiten, läuft auf Cloudflare", [" ".join("✓" * n + "·" * (6 - n)) + " " for n in (0, 0, 1, 2, 3, 4, 5, 6, 6, 6, 6)], .24),
    ("vertretung", "VertretungsApp", "Phantom-35/VertretungsApp", "Zeigt vom Vertretungsplan nur die eigene Klasse. Ändert sich etwas, kommt eine Mitteilung aufs Handy.",
     "Next.js und TypeScript", [("Mathe" if n < 0 else "─" * n + "Mathe"[n:]).rjust(12) for n in (-1, -1, -1, -1, 1, 2, 3, 4, 5)] + ["    fällt aus"[-12:]] * 7, .16),
    ("scdash", "SC-Dash", "Phantom-35/StarCitizen-Dash", "Zweiter Bildschirm für Star Citizen. Liest das Spielprotokoll live mit.",
     "Nur Python, sonst nichts", [stars(i) for i in range(26)], .12),
    ("ets2", "ETS2-Dashboard", "Phantom-35/ETS2-Dashboard", "Zeigt Live-Daten aus dem Euro Truck Simulator 2.",
     "React, TypeScript und Vite", [road(i) for i in range(4)], .13),
]


def readme():
    def picture(name, alt):
        return (f'<picture><source media="(max-width: 600px)" srcset="bilder/{name}-handy.svg">'
                f'<img src="bilder/{name}.svg" width="100%" align="top" alt="{alt}"></picture>')
    parts = [picture("terminal", "Phantom. Ich baue Web-Apps, Windows-Programme und Webseiten. Im Terminal schwebt ein Geist aus Buchstaben."),
             picture("ueber", " ".join([HELLO, *KI]))]
    parts += [f'<a href="https://github.com/{repo}">{picture(file, f"{name}: {about} {tech}.")}</a>' for file, name, repo, about, tech, *_ in PROJECTS]
    parts.append(picture("ende", "Wenn ich nicht programmiere: " + HOBBYS))
    return "<p>" + "".join(parts) + "</p>\n"


if __name__ == "__main__":
    fonts = Mono(sys.argv[1], 400), Mono(sys.argv[1], 700)
    for small in (False, True):
        files = {"terminal": Scene(*fonts, small).render()}
        s = Strip(*fonts, small)
        s.command("cat ueber-mich.txt")
        s.para(HELLO, TEXT)
        s.command("cat ki.txt")
        s.para(KI[0], TEXT)
        s.y += s.lh * .45
        s.para(KI[1], TEXT)
        s.command("ls -l projekte")
        s.H = 0
        s.y -= 8
        files["ueber"] = s.done()
        for file, name, _, about, tech, frames, step in PROJECTS:
            s = Strip(*fonts, small)
            s.project(name, about, tech, frames, step)
            s.y = 0
            files[file] = s.done()
        s = Strip(*fonts, small)
        s.body.append(f'<path d="M{s.left} 1H{s.W - s.left}" stroke="{EDGE}" stroke-width="1.5"/>')
        s.command("cat hobbys.txt")
        s.para(HOBBYS, TEXT)
        s.H = 0
        files["ende"] = s.done(last=True)
        for name, code in files.items():
            (OUT / f"{name}{'-handy' if small else ''}.svg").write_text(code, encoding="utf-8")
    (ROOT / "README.md").write_text(readme(), encoding="utf-8")
