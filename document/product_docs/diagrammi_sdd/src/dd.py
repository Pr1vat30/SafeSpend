"""Primitive SVG condivise dai diagrammi dell'SDD.

Stile: regole della skill diagram-design (connettori ortogonali con angoli
arrotondati, etichette su maschera opaca, griglia di 4px, 1-2 elementi in
accento) con la palette teal dei diagrammi del RAD (tmp_docs/uml/style.iuml).
"""
from xml.sax.saxutils import escape

# ---- Palette (ruoli semantici della skill -> valori RAD) -------------------
PAPER = "#FFFFFF"
INK = "#1F3A45"          # testo principale
MUTED = "#4C6774"        # frecce di default
SOFT = "#5F7A86"         # sottoetichette, etichette delle frecce
TEAL = "#2F6F8A"         # bordo dei nodi (RAD class BorderColor)
TEAL_DARK = "#1F4E60"    # titoli dei riquadri (RAD package FontColor)
TINT = "#C6E0EB"         # intestazioni (RAD HeaderBackgroundColor)
FILL = "#F4FAFC"         # corpo dei nodi (RAD BackgroundColor)
ZONE = "#54A2C3"         # bordo dei riquadri (RAD package BorderColor)
ZONE_FILL = "#F7FBFD"
STORE_FILL = "#EEF2F4"
EXT_FILL = "#F4F5F6"
EXT_STROKE = "#8D9CA4"
ACCENT = "#B4532A"       # unico accento, 1-2 elementi per figura
ACCENT_TINT = "#FBEFEA"
RULE = "#D3E2E9"

SANS = "'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "Menlo, 'SF Mono', Consolas, monospace"


def tw(text, size, mono=False, bold=False):
    """Larghezza stimata del testo (budget per carattere della skill)."""
    k = 0.61 if mono else (0.6 if bold else 0.55)
    return len(text) * size * k


class SVG:
    def __init__(self, w, h, slug, title, desc):
        self.w, self.h, self.slug = w, h, slug
        self.title, self.desc = title, desc
        self.layers = {"zones": [], "edges": [], "labels": [], "nodes": [], "top": []}
        self.offset = (0, 0)

    # ---------------------------------------------------------------- output
    def render(self):
        markers = []
        for name, color in [("muted", MUTED), ("teal", TEAL), ("accent", ACCENT), ("ink", INK)]:
            markers.append(
                f'<marker id="open-{name}" markerWidth="12" markerHeight="12" refX="9" refY="5" '
                f'orient="auto" markerUnits="userSpaceOnUse"><path d="M1,1 L9,5 L1,9" fill="none" '
                f'stroke="{color}" stroke-width="1.3" stroke-linejoin="round"/></marker>')
            markers.append(
                f'<marker id="solid-{name}" markerWidth="12" markerHeight="12" refX="9" refY="5" '
                f'orient="auto" markerUnits="userSpaceOnUse"><path d="M1,1 L9,5 L1,9 Z" fill="{color}"/></marker>')
        markers.append(
            f'<marker id="hollow-tri" markerWidth="16" markerHeight="16" refX="13" refY="7" '
            f'orient="auto" markerUnits="userSpaceOnUse"><path d="M1,1 L13,7 L1,13 Z" fill="{PAPER}" '
            f'stroke="{INK}" stroke-width="1.1" stroke-linejoin="round"/></marker>')
        markers.append(
            f'<marker id="hollow-diamond" markerWidth="18" markerHeight="12" refX="1" refY="6" '
            f'orient="auto" markerUnits="userSpaceOnUse"><path d="M1,6 L8,1 L15,6 L8,11 Z" fill="{PAPER}" '
            f'stroke="{INK}" stroke-width="1.1"/></marker>')
        body = "\n".join(sum((self.layers[k] for k in ["zones", "edges", "labels", "nodes", "top"]), []))
        if self.offset != (0, 0):
            body = f'<g transform="translate({self.offset[0]},{self.offset[1]})">\n{body}\n</g>'

        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
            f'width="{self.w}" height="{self.h}" role="img" '
            f'aria-labelledby="{self.slug}-title {self.slug}-desc">\n'
            f'<title id="{self.slug}-title">{escape(self.title)}</title>\n'
            f'<desc id="{self.slug}-desc">{escape(self.desc)}</desc>\n'
            f'<defs>{"".join(markers)}</defs>\n'
            f'<rect width="100%" height="100%" fill="{PAPER}"/>\n{body}\n</svg>\n')

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.render())

    # ------------------------------------------------------------ text utils
    def text(self, x, y, s, size=12, color=INK, weight=400, mono=False, anchor="start",
             italic=False, layer="nodes", spacing=None):
        fam = MONO if mono else SANS
        extra = f' letter-spacing="{spacing}"' if spacing else ""
        st = ' font-style="italic"' if italic else ""
        self.layers[layer].append(
            f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}"{extra}{st}>{escape(s)}</text>')

    def rect(self, x, y, w, h, fill=FILL, stroke=TEAL, sw=1, rx=6, dash=None, layer="nodes", opacity=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o = f' fill-opacity="{opacity}"' if opacity is not None else ""
        self.layers[layer].append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{o} '
            f'stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def raw(self, s, layer="nodes"):
        self.layers[layer].append(s)

    # ------------------------------------------------------------------ tags
    def tag(self, x, y, s, color=TEAL, fill=TINT, layer="nodes", size=8.5):
        w = round(tw(s, size, mono=True) + 10)
        self.rect(x, y, w, 14, fill=fill, stroke=color, sw=0.8, rx=2, layer=layer)
        self.text(x + w / 2, y + 10.2, s, size=size, color=TEAL_DARK, weight=600, mono=True,
                  anchor="middle", layer=layer, spacing="0.06em")
        return w

    # ----------------------------------------------------------------- nodes
    def node(self, x, y, w, h, title_lines, tag=None, sub_lines=(), kind="normal",
             title_size=12.5, sub_size=10, align="left", sub_mono=True):
        styles = {
            "normal": (FILL, TEAL, 1, None),
            "focal": (TINT, TEAL_DARK, 1.6, None),
            "store": (STORE_FILL, MUTED, 1, None),
            "external": (EXT_FILL, EXT_STROKE, 1, None),
            "plain": (PAPER, TEAL, 1, None),
            "accent": (ACCENT_TINT, ACCENT, 1.4, None),
        }
        fill, stroke, sw, dash = styles[kind]
        self.rect(x, y, w, h, fill=PAPER, stroke="none", sw=0)
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=sw, dash=dash)
        cy = y + 12
        if tag:
            self.tag(x + 10, y + 10, tag)
            cy = y + 24
        lh = title_size * 1.25
        tx = x + 12 if align == "left" else x + w / 2
        anchor = "start" if align == "left" else "middle"
        n_lines = len(title_lines) + len(sub_lines)
        if not tag:
            block = len(title_lines) * lh + len(sub_lines) * sub_size * 1.4
            cy = y + (h - block) / 2 - 2
        for i, line in enumerate(title_lines):
            self.text(tx, cy + title_size + i * lh, line, size=title_size, weight=600,
                      anchor=anchor)
        sy = cy + title_size + len(title_lines) * lh - lh + 6
        for i, line in enumerate(sub_lines):
            self.text(tx, sy + (i + 1) * sub_size * 1.4, line, size=sub_size, color=SOFT,
                      mono=sub_mono, anchor=anchor)

    def zone(self, x, y, w, h, label, dash="5,4", stroke=ZONE, fill=ZONE_FILL, sub=None, sw=1):
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=sw, rx=8, dash=dash, layer="zones")
        self.text(x + 14, y + 20, label, size=9, color=TEAL_DARK, weight=700, mono=True,
                  layer="zones", spacing="0.12em")
        if sub:
            self.text(x + 14 + len(label) * (9 * 0.61 + 1.08) + 10, y + 20, sub, size=9.5,
                      color=SOFT, layer="zones")

    # ----------------------------------------------------------------- edges
    def path_d(self, pts, r=8, hops=()):
        d = f"M{pts[0][0]},{pts[0][1]}"
        n = len(pts)
        cur = pts[0]
        for i in range(1, n):
            p = pts[i]
            # target point for this segment (shortened before a corner)
            if i < n - 1:
                nxt = pts[i + 1]
                l1 = abs(p[0] - cur[0]) + abs(p[1] - cur[1])
                l2 = abs(nxt[0] - p[0]) + abs(nxt[1] - p[1])
                rr = min(r, l1 / 2, l2 / 2)
                dx1 = (p[0] > cur[0]) - (p[0] < cur[0])
                dy1 = (p[1] > cur[1]) - (p[1] < cur[1])
                dx2 = (nxt[0] > p[0]) - (nxt[0] < p[0])
                dy2 = (nxt[1] > p[1]) - (nxt[1] < p[1])
                a = (p[0] - dx1 * rr, p[1] - dy1 * rr)
                b = (p[0] + dx2 * rr, p[1] + dy2 * rr)
            else:
                a = p
                b = None
            d += self._seg(cur, a, hops)
            if b is not None:
                d += f" Q{p[0]},{p[1]} {b[0]},{b[1]}"
                cur = b
            else:
                cur = a
        return d

    def _seg(self, a, b, hops):
        out = ""
        if a[1] == b[1] and a[0] != b[0]:
            direction = 1 if b[0] > a[0] else -1
            hs = sorted([h for h in hops if h[1] == a[1] and min(a[0], b[0]) < h[0] < max(a[0], b[0])],
                        key=lambda h: h[0] * direction)
            for hx, hy in hs:
                sweep = 1 if direction == 1 else 0
                out += f" L{hx - 5 * direction},{hy} A5,5 0 0 {sweep} {hx + 5 * direction},{hy}"
        elif a[0] == b[0] and a[1] != b[1]:
            direction = 1 if b[1] > a[1] else -1
            hs = sorted([h for h in hops if h[0] == a[0] and min(a[1], b[1]) < h[1] < max(a[1], b[1])],
                        key=lambda h: h[1] * direction)
            for hx, hy in hs:
                sweep = 0 if direction == 1 else 1
                out += f" L{hx},{hy - 5 * direction} A5,5 0 0 {sweep} {hx},{hy + 5 * direction}"
        out += f" L{b[0]},{b[1]}"
        return out

    def edge(self, pts, color=MUTED, dash="5,4", head="open", sw=1.2, hops=(), start=None, r=8):
        cname = {MUTED: "muted", TEAL: "teal", ACCENT: "accent", INK: "ink"}[color]
        marker = ""
        if head == "open":
            marker = f' marker-end="url(#open-{cname})"'
        elif head == "solid":
            marker = f' marker-end="url(#solid-{cname})"'
        elif head == "tri":
            marker = ' marker-end="url(#hollow-tri)"'
        if start == "diamond":
            marker += ' marker-start="url(#hollow-diamond)"'
        if start == "solid":
            marker += f' marker-start="url(#solid-{cname})"'
        dd = f' stroke-dasharray="{dash}"' if dash else ""
        self.layers["edges"].append(
            f'<path d="{self.path_d(pts, r=r, hops=hops)}" fill="none" stroke="{color}" '
            f'stroke-width="{sw}"{dd} stroke-linecap="butt"{marker}/>')

    def label(self, x, y, s, color=SOFT, size=8.5, anchor="middle", layer="labels", weight=500):
        w = tw(s, size, mono=True) + 8
        x0 = x - w / 2 if anchor == "middle" else (x if anchor == "start" else x - w)
        self.layers[layer].append(
            f'<rect x="{x0:.1f}" y="{y - size - 2:.1f}" width="{w:.1f}" height="{size + 6:.1f}" rx="2" fill="{PAPER}"/>')
        tx = x if anchor == "middle" else (x0 + 4 if anchor == "start" else x0 + w - 4)
        self.text(tx, y, s, size=size, color=color, weight=weight, mono=True, anchor=anchor,
                  layer=layer, spacing="0.05em")

    # ---------------------------------------------------------------- legend
    def legend(self, y, items, x0=32, x1=None, gap=28):
        x1 = x1 or self.w - 32
        self.raw(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{RULE}" stroke-width="1"/>', "top")
        self.text(x0, y + 22, "LEGENDA", size=8.5, color=SOFT, weight=700, mono=True, layer="top",
                  spacing="0.14em")
        x = x0 + 70
        row_y = y + 22
        for kind, text, extra in items:
            need = 40 + tw(text, 10) + gap
            if x + need > x1:
                x = x0 + 70
                row_y += 20
            self._legend_glyph(kind, x, row_y - 4, extra)
            self.text(x + 34, row_y, text, size=10, color=INK, layer="top")
            x += need
        return row_y

    def _legend_glyph(self, kind, x, y, extra):
        L = self.layers["top"]
        if kind in ("dep", "dep-accent", "call", "sched", "async", "realize", "assoc", "inv"):
            color = {"dep": MUTED, "dep-accent": ACCENT, "call": TEAL, "sched": MUTED, "inv": MUTED,
                     "async": MUTED, "realize": INK, "assoc": INK}[kind]
            dash = {"dep": "5,4", "dep-accent": "5,4", "call": None, "sched": "1.5,3",
                    "async": "5,4", "realize": "5,4", "assoc": None, "inv": None}[kind]
            cname = {MUTED: "muted", TEAL: "teal", ACCENT: "accent", INK: "ink"}[color]
            head = {"call": f"url(#solid-{cname})", "inv": f"url(#solid-{cname})", "realize": "url(#hollow-tri)"}.get(kind, f"url(#open-{cname})")
            dd = f' stroke-dasharray="{dash}"' if dash else ""
            w = 1.6 if kind == "sched" else 1.2
            ms = ' marker-start="url(#hollow-diamond)"' if kind == "assoc" else ""
            L.append(f'<path d="M{x},{y} L{x + 26},{y}" stroke="{color}" stroke-width="{w}"{dd} '
                     f'fill="none" marker-end="{head}"{ms}/>')
        elif kind == "zone":
            L.append(f'<rect x="{x}" y="{y - 7}" width="26" height="14" rx="3" fill="{ZONE_FILL}" '
                     f'stroke="{ZONE}" stroke-dasharray="4,3"/>')
        elif kind == "box":
            fill, stroke = extra[:2]
            dd = f' stroke-dasharray="{extra[2]}"' if len(extra) > 2 else ""
            L.append(f'<rect x="{x}" y="{y - 7}" width="26" height="14" rx="3" fill="{fill}" stroke="{stroke}"{dd}/>')
