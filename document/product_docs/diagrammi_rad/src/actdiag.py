"""Activity diagram con swimlane: legge un sottoinsieme di PlantUML e disegna nello stile dell'SDD.

Uso: python3 actdiag.py spec.puml out.svg
Supporta: |Corsia|, start, stop, :azione;, if (c) then (x) / else (y) / endif, repeat /
backward :azione; / repeat while (c) is (x) not (y).
"""
import re
import sys
import os
from common import *

FS = 10.5
LH = 14
GAP = 22


# ---------------------------------------------------------------- parsing
def tokens(path):
    buf, out = "", []
    for raw in open(path, encoding="utf-8"):
        line = raw.rstrip("\n").strip()
        if not buf and (not line or line.startswith("'") or line.startswith("@") or line.startswith("!")):
            continue
        buf = (buf + "\n" + line) if buf else line
        if buf.startswith(":") or buf.startswith("backward"):
            if not buf.endswith(";"):
                continue
        elif buf.startswith("if") or buf.startswith("repeat while"):
            if buf.count("(") > buf.count(")") or not re.search(r"\)\s*$", buf):
                continue
        out.append(buf)
        buf = ""
    return out


def parse(path):
    toks = tokens(path)
    pos = 0

    def block(stop_words):
        nonlocal pos
        items = []
        while pos < len(toks):
            t = toks[pos]
            if any(t.startswith(w) for w in stop_words):
                return items
            pos += 1
            if re.match(r"^\|[^|]+\|$", t):
                items.append(("lane", t.strip("|")))
            elif t == "start":
                items.append(("start",))
            elif t == "stop":
                items.append(("stop",))
            elif t.startswith(":"):
                items.append(("action", t[1:-1].split("\n")))
            elif t.startswith("if"):
                m = re.match(r"^if\s*\((.*)\)\s*then\s*\((.*?)\)\s*$", t, re.S)
                cond, lab = m.group(1), m.group(2)
                then_b = block(["else", "endif"])
                else_lab, else_b = None, []
                if toks[pos].startswith("else"):
                    else_lab = re.match(r"^else\s*\((.*?)\)", toks[pos]).group(1)
                    pos += 1
                    else_b = block(["endif"])
                pos += 1  # endif
                items.append(("if", cond.split("\n"), lab, then_b, else_lab, else_b))
            elif t == "repeat":
                body = block(["backward", "repeat while"])
                back = None
                back_lane = None
                if toks[pos].startswith("backward"):
                    m = re.match(r"^backward\s*(?:\|([^|]+)\|)?\s*:(.*);$", toks[pos], re.S)
                    back_lane, back = m.group(1), m.group(2).split("\n")
                    pos += 1
                m = re.match(r"^repeat while\s*\((.*)\)\s*is\s*\((.*?)\)\s*not\s*\((.*?)\)", toks[pos], re.S)
                pos += 1
                items.append(("repeat", body, back, m.group(1).split("\n"), m.group(2), m.group(3), back_lane))
            else:
                raise ValueError("token non riconosciuto: " + t)
        return items

    return block([])


def has_lane(block):
    for it in block:
        if it[0] == "lane":
            return True
        if it[0] == "if" and (has_lane(it[3]) or has_lane(it[5])):
            return True
        if it[0] == "repeat" and has_lane(it[1]):
            return True
    return False


# ---------------------------------------------------------------- layout
class N:
    def __init__(self, kind, lane, k, y, w, h, text=None):
        self.kind, self.lane, self.k, self.y, self.w, self.h, self.text = kind, lane, k, y, w, h, text
        self.x = 0

    @property
    def bottom(self):
        return self.y + self.h

    @property
    def cy(self):
        return self.y + self.h / 2


class Layout:
    def __init__(self):
        self.nodes, self.edges, self.lanes = [], [], []
        self.reserve = {}  # (lane,k) -> min width

    def lane(self, name):
        if name not in self.lanes:
            self.lanes.append(name)
        return name

    def add(self, *a, **kw):
        n = N(*a, **kw)
        self.nodes.append(n)
        return n

    def action(self, lane, k, y, lines):
        w = max(len(l) for l in lines) * FS * 0.52 + 26
        h = LH * len(lines) + 16
        return self.add("action", lane, k, y, w, h, lines)

    def decision(self, lane, k, y, lines):
        w = max(len(l) for l in lines) * 10 * 0.52 + 40
        h = LH * len(lines) + 14
        return self.add("decision", lane, k, y, w, h, lines)

    def merge(self, lane, k, y):
        return self.add("merge", lane, k, y, 22, 22)

    def run(self, items, lane, k, y, prev):
        """Dispone una sequenza; ritorna (ultimo nodo o None se terminata, y, max k, corsia)."""
        maxk = k
        for it in items:
            t = it[0]
            if t == "lane":
                lane = self.lane(it[1])
            elif t == "start":
                n = self.add("start", lane, k, y, 18, 18)
                prev, y = n, n.bottom + GAP
            elif t == "stop":
                n = self.add("stop", lane, k, y, 22, 22)
                if prev is not None:
                    self.edges.append(("seq", prev, n, None))
                return None, n.bottom + GAP, maxk, lane
            elif t == "action":
                n = self.action(lane, k, y, it[1])
                if prev is not None:
                    self.edges.append(("seq", prev, n, None))
                prev, y = n, n.bottom + GAP
            elif t == "if":
                _, cond, lab, then_b, else_lab, else_b = it
                d = self.decision(lane, k, y, cond)
                if prev is not None:
                    self.edges.append(("seq", prev, d, None))
                y0 = d.bottom + GAP + 6
                if not else_b and then_b and then_b[-1][0] == "stop":
                    n0 = len(self.nodes)
                    _, yt, kt, _ = self.run(then_b, lane, k + 1, d.y + d.h / 2 + 14, None)
                    first_t = self.nodes[n0]
                    self.edges.append(("else", d, first_t, lab))
                    d.cont_label = {"sì": "no", "no": "sì"}.get(lab)
                    maxk = max(maxk, kt)
                    prev, y = d, max(d.bottom + GAP, yt - 10)
                    continue
                n0 = len(self.nodes)
                last_t, yt, kt, lane_t = self.run(then_b, lane, k, y0, None)
                first_t = self.nodes[n0] if len(self.nodes) > n0 else None
                ek = kt + 1
                n1 = len(self.nodes)
                stack = bool(else_b) and (has_lane(else_b) or (has_lane(then_b) and len(else_b) > 2))
                ys = (yt if last_t is not None else yt) if stack else y0
                last_e, ye, ke, lane_e = self.run(else_b, lane, ek, ys, None)
                first_e = self.nodes[n1] if len(self.nodes) > n1 else None
                maxk = max(maxk, kt, ke if else_b else ek)
                if not else_b:
                    self.reserve[(lane, ek)] = max(self.reserve.get((lane, ek), 0), 36)
                if last_t is None and else_b and last_e is None:
                    if first_t is not None:
                        self.edges.append(("then", d, first_t, lab))
                    if first_e is not None:
                        self.edges.append(("else", d, first_e, else_lab))
                    return None, max(yt, ye), maxk, lane
                yb = max(yt if last_t is not None else 0, ye if (else_b and last_e is not None) else 0, y0)
                m = self.merge(lane, k, yb)
                if first_t is not None:
                    self.edges.append(("then", d, first_t, lab))
                else:
                    self.edges.append(("then", d, m, lab))
                if last_t is not None and first_t is not None:
                    self.edges.append(("seq", last_t, m, None))
                if else_b:
                    if first_e is not None:
                        self.edges.append(("else", d, first_e, else_lab))
                    if last_e is not None:
                        self.edges.append(("tomerge", last_e, m, None))
                else:
                    self.edges.append(("bypass", d, m, else_lab, ek))
                prev, y = m, m.bottom + GAP
            elif t == "repeat":
                _, body, back, cond, is_lab, not_lab, back_lane = it
                e = self.merge(lane, k, y)
                if prev is not None:
                    self.edges.append(("seq", prev, e, None))
                last_b, yb, kb, lane_b = self.run(body, lane, k, e.bottom + GAP, e)
                lane = lane_b
                d = self.decision(lane, k, yb, cond)
                self.edges.append(("seq", last_b, d, None))
                bk = kb + 1
                maxk = max(maxk, bk)
                if back:
                    bl = self.lane(back_lane) if back_lane else lane
                    bn = self.action(bl, bk, (e.y + d.y) / 2 - (LH * len(back) + 16) / 2, back)
                    self.edges.append(("loopout", d, bn, is_lab))
                    self.edges.append(("loopin", bn, e, None))
                else:
                    self.edges.append(("loopdirect", d, e, is_lab, bk))
                self.edges.append(("loopnext", d, None, not_lab))
                prev, y = d, d.bottom + GAP + 6
            maxk = max(maxk, k)
        return prev, y, maxk, lane

    def place(self):
        colw, span = {}, {}

        def ext(key, y0, y1):
            a, b = span.get(key, (1e9, -1e9))
            span[key] = (min(a, y0, y1), max(b, y0, y1))

        for n in self.nodes:
            key = (n.lane, n.k)
            colw[key] = max(colw.get(key, 0), n.w)
            ext(key, n.y, n.bottom)
        for key, w in self.reserve.items():
            colw[key] = max(colw.get(key, 0), w)
        for e in self.edges:
            kind = e[0]
            if kind in ("seq", "then"):
                a, b = e[1], e[2]
                ext((a.lane, a.k), a.cy, b.y)
            elif kind == "else":
                d, b = e[1], e[2]
                ext((b.lane, b.k), d.cy, b.y)
            elif kind == "tomerge":
                a, m = e[1], e[2]
                ext((a.lane, a.k), a.cy, m.cy)
            elif kind == "bypass":
                d, m, ek = e[1], e[2], e[4]
                ext((d.lane, ek), d.cy, m.cy)
            elif kind in ("loopout", "loopin"):
                bn = e[2] if kind == "loopout" else e[1]
                other = e[1] if kind == "loopout" else e[2]
                ext((bn.lane, bn.k), other.cy, bn.cy)
            elif kind == "loopdirect":
                d, en, bk = e[1], e[2], e[4]
                ext((d.lane, bk), en.cy, d.cy)
        self.lane_x, self.col_cx = {}, {}
        x = 24
        for ln in self.lanes:
            ks = sorted(k for (l, k) in colw if l == ln)
            slots = []  # [width, [intervals], [keys]]
            for k in ks:
                key = (ln, k)
                y0, y1 = span.get(key, (0, 0))
                for sl in slots:
                    if all(y1 + 16 < a or y0 - 16 > b for a, b in sl[1]):
                        sl[0] = max(sl[0], colw[key])
                        sl[1].append((y0, y1))
                        sl[2].append(key)
                        break
                else:
                    slots.append([colw[key], [(y0, y1)], [key]])
            x0 = x
            cx = x + 20
            for w, _, keys in slots:
                for key in keys:
                    self.col_cx[key] = cx + w / 2
                cx += w + 28
            hw = max(tw(ln, 12, bold=True) + 40, 160)
            x = max(cx - 28 + 20, x0 + hw)
            self.lane_x[ln] = (x0, x)
        for n in self.nodes:
            n.x = self.col_cx[(n.lane, n.k)]
        self.width = x + 24


# ---------------------------------------------------------------- disegno
def render(spec, out):
    items = parse(spec)
    L = Layout()
    for it in items:
        if it[0] == "lane":
            L.lane(it[1])
            break
    last, y, _, _ = L.run(items, L.lanes[0] if L.lanes else "Sistema", 0, 64, None)
    L.place()
    H = max(n.bottom for n in L.nodes) + 30
    slug = os.path.splitext(os.path.basename(out))[0].lower().replace("_", "-")
    s = SVG(round(L.width), round(H + 40), slug, os.path.splitext(os.path.basename(spec))[0],
            "Activity diagram del caso d'uso con le corsie degli attori e del sistema.")
    # corsie
    for i, ln in enumerate(L.lanes):
        x0, x1 = L.lane_x[ln]
        s.rect(x0, 16, x1 - x0, H - 4, fill="#FAFCFD" if i % 2 == 0 else PAPER, stroke=ZONE, sw=1, rx=0,
               layer="zones")
        s.rect(x0, 16, x1 - x0, 32, fill=TINT, stroke=ZONE, sw=1, rx=0, layer="zones")
        s.text((x0 + x1) / 2, 37, ln, size=12.5, weight=600, anchor="middle", layer="zones")
    # archi (prima raccolti, poi disegnati con i ponticelli sugli incroci)
    PATHS.clear()
    for e in L.edges:
        route(s, L, e)
    draw_paths(s)
    # nodi
    for n in L.nodes:
        draw_node(s, n)
    s.save(out)


def label(s, x, y, t, anchor="start"):
    if t:
        lines_text(s, x, y, [t], size=10, anchor=anchor, color=TEAL_DARK, weight=600)


def side_port(n, toward_x):
    if toward_x >= n.x:
        return (n.x + n.w / 2, n.cy)
    return (n.x - n.w / 2, n.cy)


PATHS = []


def draw_paths(s):
    segs = []
    for i, pts in enumerate(PATHS):
        for a, b in zip(pts, pts[1:]):
            segs.append((i, a, b))
    for i, pts in enumerate(PATHS):
        hops = []
        for a, b in zip(pts, pts[1:]):
            if a[1] != b[1]:
                continue
            y, xa, xb = a[1], min(a[0], b[0]), max(a[0], b[0])
            for j, c, d in segs:
                if j == i or c[0] != d[0]:
                    continue
                x, ya, yb = c[0], min(c[1], d[1]), max(c[1], d[1])
                if xa + 10 < x < xb - 10 and ya + 8 < y < yb - 8:
                    hops.append((x, y))
        s.edge(pts, color=MUTED, dash=None, head="solid", sw=1.1, r=6, hops=hops)


def route(s, L, e):
    kind = e[0]
    ed = lambda pts: PATHS.append(pts)
    if kind == "seq":
        a, b = e[1], e[2]
        if getattr(a, "cont_label", None):
            label(s, a.x + 8, a.bottom + 13, a.cont_label)
        ab, bt = (a.x, a.bottom), (b.x, b.y)
        if b.kind == "merge" and abs(a.x - b.x) > 1:
            ym = max(a.bottom + 10, b.cy)
            ed([ab, (a.x, b.cy), side_port(b, a.x)])
        elif abs(a.x - b.x) < 1:
            ed([ab, bt])
        else:
            ym = b.y - 12
            ed([ab, (a.x, ym), (b.x, ym), bt])
    elif kind == "tomerge":
        a, m = e[1], e[2]
        ed([(a.x, a.bottom), (a.x, m.cy), side_port(m, a.x)])
    elif kind == "then":
        d, b, lab = e[1], e[2], e[3]
        if abs(d.x - b.x) < 1:
            ed([(d.x, d.bottom), (b.x, b.y)])
            label(s, d.x + 8, d.bottom + 13, lab)
        else:
            ym = b.y - 12
            ed([(d.x, d.bottom), (d.x, ym), (b.x, ym), (b.x, b.y)])
            label(s, d.x + 8, d.bottom + 13, lab)
    elif kind == "else":
        d, b, lab = e[1], e[2], e[3]
        p = side_port(d, b.x)
        ed([p, (b.x, p[1]), (b.x, b.y)])
        label(s, p[0] + (6 if b.x > d.x else -6), p[1] - 6, lab, "start" if b.x > d.x else "end")
    elif kind == "bypass":
        d, m, lab, ek = e[1], e[2], e[3], e[4]
        xb = L.col_cx[(d.lane, ek)]
        p = (d.x + d.w / 2, d.cy)
        ed([p, (xb, p[1]), (xb, m.cy), (m.x + m.w / 2, m.cy)])
        label(s, p[0] + 6, p[1] - 6, lab)
    elif kind == "loopout":
        d, bn, lab = e[1], e[2], e[3]
        p = (d.x + d.w / 2, d.cy)
        ed([p, (bn.x, p[1]), (bn.x, bn.bottom)])
        label(s, p[0] + 6, p[1] - 6, lab)
    elif kind == "loopin":
        bn, en = e[1], e[2]
        ed([(bn.x, bn.y), (bn.x, en.cy), (en.x + en.w / 2, en.cy)])
    elif kind == "loopdirect":
        d, en, lab, bk = e[1], e[2], e[3], e[4]
        xb = L.col_cx[(d.lane, bk)]
        p = (d.x + d.w / 2, d.cy)
        ed([p, (xb, p[1]), (xb, en.cy), (en.x + en.w / 2, en.cy)])
        label(s, p[0] + 6, p[1] - 6, lab)
    elif kind == "loopnext":
        d, lab = e[1], e[3]
        label(s, d.x + 8, d.bottom + 13, lab)


def draw_node(s, n):
    if n.kind == "action":
        s.rect(n.x - n.w / 2, n.y, n.w, n.h, fill=PAPER, stroke="none", sw=0, rx=10)
        s.rect(n.x - n.w / 2, n.y, n.w, n.h, fill=FILL, stroke=TEAL, sw=1.1, rx=10)
        for i, l in enumerate(n.text):
            s.text(n.x - n.w / 2 + 13, n.y + 8 + 11 + i * LH, l, size=FS)
    elif n.kind == "decision":
        x0, x1, y0, y1 = n.x - n.w / 2, n.x + n.w / 2, n.y, n.bottom
        s.raw(f'<path d="M{x0},{n.cy} L{x0 + 14},{y0} L{x1 - 14},{y0} L{x1},{n.cy} L{x1 - 14},{y1} '
              f'L{x0 + 14},{y1} Z" fill="{TINT}" stroke="{TEAL}" stroke-width="1.1"/>')
        for i, l in enumerate(n.text):
            s.text(n.x, n.y + 7 + 10.5 + i * LH, l, size=10, anchor="middle")
    elif n.kind == "merge":
        s.raw(f'<path d="M{n.x - 11},{n.cy} L{n.x},{n.y} L{n.x + 11},{n.cy} L{n.x},{n.bottom} Z" '
              f'fill="{TINT}" stroke="{TEAL}" stroke-width="1.1"/>')
    elif n.kind == "start":
        s.raw(f'<circle cx="{n.x}" cy="{n.cy}" r="9" fill="{INK}"/>')
    elif n.kind == "stop":
        s.raw(f'<circle cx="{n.x}" cy="{n.cy}" r="11" fill="{PAPER}" stroke="{INK}" stroke-width="1.3"/>'
              f'<circle cx="{n.x}" cy="{n.cy}" r="6.5" fill="{INK}"/>')


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
