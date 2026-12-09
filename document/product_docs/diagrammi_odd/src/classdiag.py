"""Class diagram: legge un sottoinsieme di PlantUML e dispone le classi su una griglia data.

Le relazioni sono instradate nei canali tra righe e colonne della griglia, con porte distribuite
sui lati dei riquadri e ponticelli agli incroci.
"""
import re
import sys
from common import *

FS = 10
LH = 13.5
GX, GY = 96, 76
LIMIT = 6


# ---------------------------------------------------------------- parsing
def parse(path):
    classes, rels, order = {}, [], []
    cur = None
    pkg = None
    in_note = False
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if in_note:
            in_note = line != "end note"
            continue
        if line.startswith("note") and " as " not in line:
            in_note = True
            continue
        if not line or line.startswith("'") or line.startswith("@") or line.startswith("!") \
                or line.startswith("hide") or line.startswith("skinparam") or "-[hidden]" in line:
            continue
        m = re.match(r'^package\s+"([^"]+)"\s*\{$', line)
        if m:
            pkg = m.group(1)
            continue
        if cur is None and line == "}":
            pkg = None
            continue
        m = re.match(r'^(class|enum)\s+(\S+)(?:\s+<<(.+?)>>)?\s*(\{)?$', line)
        if m:
            kind, name, stereo, brace = m.groups()
            classes[name] = {"kind": kind, "stereo": stereo, "attrs": [], "ops": [], "pkg": pkg}
            order.append(name)
            cur = name if brace else None
            continue
        if cur is not None:
            if line == "}":
                cur = None
                continue
            c = classes[cur]
            if c["kind"] == "enum" or "(" not in line:
                c["attrs"].append(line)
            else:
                c["ops"].append(line)
            continue
        m = re.match(r'^(\S+)\s+(?:"([^"]*)"\s+)?(\*--|o--|-->|--|\.\.>|\.\.)\s+(?:"([^"]*)"\s+)?(\S+)\s*(?::\s*(.*))?$',
                     line)
        if m:
            a, ma, arrow, mb, b, lab = m.groups()
            rels.append({"a": a, "b": b, "ma": ma, "mb": mb, "arrow": arrow, "label": lab})
            continue
        if line.startswith("note"):
            continue
        raise ValueError("riga non riconosciuta: " + line)
    return classes, rels, order


def wrap_member(m, n=58):
    if len(m) <= n:
        return [m]
    out, line = [], ""
    for part in re.split(r"(?<=,) ", m):
        if line and len(line) + 1 + len(part) > n:
            out.append(line)
            line = "    " + part
        else:
            line = (line + " " + part) if line else part
    out.append(line)
    return out


# ---------------------------------------------------------------- disegno
class Box:
    def __init__(self, name, info, compact=False):
        self.name, self.info = name, info
        st = info["stereo"]
        self.stereo = ("«enumeration»" if info["kind"] == "enum" else (f"«{st}»" if st else ""))
        self.attrs = [] if compact else sum((wrap_member(a) for a in info["attrs"]), [])
        self.ops = [] if compact else sum((wrap_member(o) for o in info["ops"]), [])
        if compact and info["kind"] == "enum":
            self.attrs = info["attrs"]
        lines = [self.name, self.stereo] + self.attrs + self.ops
        k = 0.66 if info["kind"] == "enum" else 0.53
        self.w = max(max(len(l) for l in self.attrs + self.ops + [""]) * FS * k + 22,
                     len(self.name) * 12 * 0.6 + 28, len(self.stereo) * 9 * 0.62 + 24, 110)
        self.h = 40 + (len(self.attrs) * LH + 8 if self.attrs else 0) + (len(self.ops) * LH + 8 if self.ops else 0)
        self.x = self.y = 0

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2


def draw_box(s, b):
    dashed = b.info.get("stereo") and "memoria" in b.info["stereo"]
    s.rect(b.x, b.y, b.w, b.h, fill=PAPER, stroke="none", sw=0)
    s.rect(b.x, b.y, b.w, b.h, fill=FILL, stroke=TEAL, sw=1.1, rx=6, dash="4,3" if dashed else None)
    dd = ' stroke-dasharray="4,3"' if dashed else ""
    s.raw(f'<path d="M{b.x},{b.y + 40} L{b.x},{b.y + 6} Q{b.x},{b.y} {b.x + 6},{b.y} L{b.x + b.w - 6},{b.y} '
          f'Q{b.x + b.w},{b.y} {b.x + b.w},{b.y + 6} L{b.x + b.w},{b.y + 40} Z" fill="{TINT}" '
          f'stroke="{TEAL}" stroke-width="1.1"{dd}/>')
    s.text(b.cx, b.y + 15, b.stereo, size=9, color=TEAL_DARK, mono=True, anchor="middle")
    s.text(b.cx, b.y + 32, b.name, size=12, weight=600, anchor="middle")
    y = b.y + 40
    for comp in (b.attrs, b.ops):
        if not comp:
            continue
        s.raw(f'<line x1="{b.x}" y1="{y}" x2="{b.x + b.w}" y2="{y}" stroke="{TEAL}" stroke-width="0.8"/>')
        for i, l in enumerate(comp):
            ind = (len(l) - len(l.lstrip())) * FS * 0.5
            s.text(b.x + 10 + ind, y + 4 + 11 + i * LH, l.strip(), size=FS)
        y += len(comp) * LH + 8


# ---------------------------------------------------------------- layout e routing
def layout(boxes, grid):
    """grid: {nome: (col, riga)} -> posiziona i riquadri e restituisce le linee della griglia."""
    ncol = max(c for c, r in grid.values()) + 1
    nrow = max(r for c, r in grid.values()) + 1
    colw = [0] * ncol
    rowh = [0] * nrow
    for n, (c, r) in grid.items():
        colw[c] = max(colw[c], boxes[n].w)
        rowh[r] = max(rowh[r], boxes[n].h)
    colx, x = [], 40
    for w in colw:
        colx.append(x)
        x += w + GX
    rowy, y = [], 40
    for h in rowh:
        rowy.append(y)
        y += h + GY
    for n, (c, r) in grid.items():
        b = boxes[n]
        b.x = colx[c] + (colw[c] - b.w) / 2
        b.y = rowy[r]
        b.col, b.row = c, r
    return colx, colw, rowy, rowh, x - GX + 40, y - GY + 40


class Router:
    def __init__(self, colx, colw, rowy, rowh):
        self.colx, self.colw, self.rowy, self.rowh = colx, colw, rowy, rowh
        self.used = {}

    def vchan(self, i):
        """x del canale verticale a sinistra della colonna i (i = len -> a destra dell'ultima)."""
        if i <= 0:
            return self.colx[0] - GX / 2
        if i >= len(self.colx):
            return self.colx[-1] + self.colw[-1] + GX / 2
        return self.colx[i] - GX / 2

    def hchan(self, j):
        if j <= 0:
            return self.rowy[0] - GY / 2
        if j >= len(self.rowy):
            return self.rowy[-1] + self.rowh[-1] + GY / 2
        return self.rowy[j] - GY / 2

    def slot(self, key, base):
        k = self.used.get(key, 0)
        self.used[key] = k + 1
        off = ((k + 1) // 2) * 11 * (1 if k % 2 else -1)
        return base + off


def plan(rels, boxes, R):
    """Decide lati e canali, distribuisce le porte e ordina le linee nei canali per ridurre gli incroci."""
    import itertools
    sides, plans, chans = {}, [], {}

    def use(p, field, key, base):
        p.setdefault("ch", {})[field] = key
        chans.setdefault(key, {"base": base, "m": []})["m"].append((p, field))

    for rel in rels:
        A, B = boxes[rel["a"]], boxes[rel["b"]]
        ca, ra, cb, rb = A.col, A.row, B.col, B.row
        p = {"rel": rel}
        if ra == rb and abs(ca - cb) == 1:
            sa, sb = ("r", "l") if cb > ca else ("l", "r")
            p["type"] = "h"
            use(p, "x", ("v", max(ca, cb)), R.vchan(max(ca, cb)))
        elif ca == cb and abs(ra - rb) == 1:
            sa, sb = ("b", "t") if rb > ra else ("t", "b")
            p["type"] = "v"
            use(p, "y", ("h", max(ra, rb)), R.hchan(max(ra, rb)))
        elif ra == rb:
            sa = sb = "b"
            p["type"] = "u"
            use(p, "y", ("h", ra + 1), R.hchan(ra + 1))
        elif ca == cb:
            sa = sb = "r"
            p["type"] = "c"
            use(p, "x", ("v", ca + 1), R.vchan(ca + 1))
        else:
            down = rb > ra
            sa, sb = ("b", "t") if down else ("t", "b")
            ja = ra + 1 if down else ra
            jb = rb if down else rb + 1
            i = cb if cb > ca else cb + 1
            if abs(ra - rb) == 1:
                p["type"] = "z"
                use(p, "y", ("h", ja), R.hchan(ja))
            else:
                p["type"] = "g"
                use(p, "ya", ("h", ja), R.hchan(ja))
                use(p, "x", ("v", i), R.vchan(i))
                use(p, "yb", ("h", jb), R.hchan(jb))
        plans.append(p)
        sides.setdefault((rel["a"], sa), []).append((p, "a"))
        sides.setdefault((rel["b"], sb), []).append((p, "b"))
    for (name, side), lst in sides.items():
        b = boxes[name]

        def other(item):
            q, end = item
            o = boxes[q["rel"]["b"] if end == "a" else q["rel"]["a"]]
            return o.cx if side in "tb" else o.cy
        lst.sort(key=other)
        n = len(lst)
        for k, (q, end) in enumerate(lst):
            if side in "tb":
                pt = (round(b.x + b.w * (k + 1) / (n + 1)), b.y if side == "t" else b.y + b.h)
            else:
                pt = (b.x if side == "l" else b.x + b.w, round(b.y + b.h * (k + 1) / (n + 1)))
            q["p" + end] = pt
    for q in plans:
        A, B = boxes[q["rel"]["a"]], boxes[q["rel"]["b"]]
        if q["type"] == "v" and q["pa"][0] != q["pb"][0]:
            lo, hi = max(A.x, B.x) + 10, min(A.x + A.w, B.x + B.w) - 10
            if lo < hi:
                x = q["pa"][0] if lo <= q["pa"][0] <= hi else (q["pb"][0] if lo <= q["pb"][0] <= hi else (lo + hi) / 2)
                q["pa"], q["pb"] = (round(x), q["pa"][1]), (round(x), q["pb"][1])
        if q["type"] == "h" and q["pa"][1] != q["pb"][1]:
            lo, hi = max(A.y, B.y) + 10, min(A.y + A.h, B.y + B.h) - 10
            if lo < hi:
                y = q["pa"][1] if lo <= q["pa"][1] <= hi else (q["pb"][1] if lo <= q["pb"][1] <= hi else (lo + hi) / 2)
                q["pa"], q["pb"] = (q["pa"][0], round(y)), (q["pb"][0], round(y))

    def assign(key, perm):
        ch = chans[key]
        n = len(perm)
        for idx, (q, field) in enumerate(perm):
            q[field] = ch["base"] + (idx - (n - 1) / 2) * 12

    for key, ch in chans.items():
        assign(key, ch["m"])
    for q in plans:
        build(q)
    for _ in range(2):
        for key, ch in chans.items():
            m = ch["m"]
            if len(m) < 2:
                continue
            best, best_c = list(m), None
            perms = itertools.permutations(m) if len(m) <= LIMIT else [m]
            for perm in perms:
                assign(key, perm)
                for q, _f in perm:
                    build(q)
                c = crossings(plans)
                if best_c is None or c < best_c:
                    best, best_c = list(perm), c
            assign(key, best)
            ch["m"] = best
            for q in plans:
                build(q)
    return plans


def build(q):
    a, b, t = q["pa"], q["pb"], q["type"]
    if t == "h":
        pts = [a, b] if a[1] == b[1] else [a, (q["x"], a[1]), (q["x"], b[1]), b]
    elif t == "v":
        pts = [a, b] if a[0] == b[0] else [a, (a[0], q["y"]), (b[0], q["y"]), b]
    elif t in ("u", "z"):
        pts = [a, (a[0], q["y"]), (b[0], q["y"]), b]
    elif t == "c":
        pts = [a, (q["x"], a[1]), (q["x"], b[1]), b]
    else:
        pts = [a, (a[0], q["ya"]), (q["x"], q["ya"]), (q["x"], q["yb"]), (b[0], q["yb"]), b]
    clean = [pts[0]]
    for r in pts[1:]:
        if r != clean[-1]:
            clean.append(r)
    q["pts"] = clean


def crossings(plans):
    hs, vs = [], []
    for i, q in enumerate(plans):
        for a, b in zip(q["pts"], q["pts"][1:]):
            if a[1] == b[1]:
                hs.append((i, a[1], min(a[0], b[0]), max(a[0], b[0])))
            else:
                vs.append((i, a[0], min(a[1], b[1]), max(a[1], b[1])))
    c = 0
    for i, y, x0, x1 in hs:
        for j, x, y0, y1 in vs:
            if i != j and x0 < x < x1 and y0 < y < y1:
                c += 1
    # sovrapposizioni collineari
    for k, (i, y, x0, x1) in enumerate(hs):
        for (j, y2, a0, a1) in hs[k + 1:]:
            if i != j and abs(y - y2) < 4 and min(x1, a1) - max(x0, a0) > 2:
                c += 5
    return c


def draw_rels(s, paths, boxes=()):
    placed = [(b.x, b.y, b.x + b.w, b.y + b.h) for b in boxes]

    def free(x0, y0, x1, y1):
        return all(x1 < a or x0 > c or y1 < b_ or y0 > d for a, b_, c, d in placed)
    segs = [(i, a, b) for i, p in enumerate(paths) for a, b in zip(p["pts"], p["pts"][1:])]
    for i, p in enumerate(paths):
        pts, rel = p["pts"], p["rel"]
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
        arrow = rel["arrow"]
        dash = "5,4" if arrow.startswith("..") else None
        head = "open" if arrow.endswith(">") else None
        start = None
        if arrow == "o--":
            start = "diamond"
        s.edge(pts, color=INK if not dash else MUTED, dash=dash, head=head, sw=1.1, hops=hops, start=start, r=6)
        if arrow == "*--":
            (x0, y0), (x1, y1) = pts[0], pts[1]
            dx, dy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
            px, py = -dy, dx
            s.raw(f'<path d="M{x0},{y0} L{x0 + dx * 7 + px * 5},{y0 + dy * 7 + py * 5} L{x0 + dx * 14},{y0 + dy * 14} '
                  f'L{x0 + dx * 7 - px * 5},{y0 + dy * 7 - py * 5} Z" fill="{INK}"/>', "top")
        # molteplicità
        for end, m in (("a", rel["ma"]), ("b", rel["mb"])):
            if not m:
                continue
            (x0, y0), (x1, y1) = (pts[0], pts[1]) if end == "a" else (pts[-1], pts[-2])
            dx, dy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
            mw = len(m) * 5 + 4
            if dy:
                lines_text(s, x0 + 5, y0 + dy * 16 + 4, [m], size=9.5, anchor="start")
                placed.append((x0 + 3, y0 + dy * 16 - 8, x0 + 5 + mw, y0 + dy * 16 + 6))
            else:
                lines_text(s, x0 + dx * 8, y0 - 5, [m], size=9.5, anchor="start" if dx > 0 else "end")
                xx = x0 + dx * 8
                placed.append((min(xx, xx + dx * mw), y0 - 16, max(xx, xx + dx * mw), y0 - 2))
        if rel["label"]:
            lab = rel["label"]
            w = len(lab) * 9.5 * 0.5 + 8
            cands = []
            for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
                L = abs(xa - xb) + abs(ya - yb)
                for f in (0.5, 0.3, 0.7):
                    if ya == yb and abs(xa - xb) >= w + 10:
                        cx = xa + (xb - xa) * f
                        cands.append((L, "h", cx, ya - 6))
                    elif xa == xb and abs(ya - yb) >= 26:
                        cy = ya + (yb - ya) * f
                        cands.append((L, "v", xa + 6, cy + 3))
            if not cands:
                for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
                    if ya == yb:
                        cands.append((0, "h", (xa + xb) / 2, ya - 6))
                    else:
                        cands.append((0, "v", xa + 6, (ya + yb) / 2 + 3))
            cands.sort(key=lambda c: -c[0])
            done = False
            for L, kind, x, y in cands:
                x0 = x - w / 2 if kind == "h" else x - 3
                if free(x0, y - 11, x0 + w, y + 3):
                    lines_text(s, x, y, [lab], size=9.5, anchor="middle" if kind == "h" else "start",
                               color=SOFT, italic=True)
                    placed.append((x0, y - 11, x0 + w, y + 3))
                    done = True
                    break
            if not done and cands:
                # etichetta troppo lunga per il tratto: prova sopra o sotto la linea, senza coprire la molteplicità
                for L, kind, x, y in cands:
                    for off in ((-14, 16) if kind == "h" else ()):
                        x0 = x - w / 2
                        if free(x0, y + off - 11, x0 + w, y + off + 3):
                            lines_text(s, x, y + off, [lab], size=9.5, anchor="middle", color=SOFT, italic=True)
                            placed.append((x0, y + off - 11, x0 + w, y + off + 3))
                            done = True
                            break
                    if done:
                        break
            if not done and cands:
                L, kind, x, y = cands[0]
                lines_text(s, x, y, [lab], size=9.5, anchor="middle" if kind == "h" else "start", color=SOFT,
                           italic=True)


def render(spec, grid, out, title, desc, packages=None, compact=False, notes=()):
    classes, rels, order = parse(spec)
    boxes = {n: Box(n, classes[n], compact=compact) for n in classes if n in grid}
    rels = [r for r in rels if r["a"] in boxes and r["b"] in boxes]
    colx, colw, rowy, rowh, W, H = layout(boxes, grid)
    R = Router(colx, colw, rowy, rowh)
    paths = plan(rels, boxes, R)
    slug = out.split("/")[-1].replace(".svg", "").lower().replace("_", "-")
    s = SVG(round(W), round(H + 10), slug, title, desc)
    if packages:
        for label, names in packages:
            bs = [boxes[n] for n in names]
            x0, y0 = min(b.x for b in bs) - 18, min(b.y for b in bs) - 30
            x1, y1 = max(b.x + b.w for b in bs) + 18, max(b.y + b.h for b in bs) + 14
            s.rect(x0, y0, x1 - x0, y1 - y0, fill="#FAFCFD", stroke=ZONE, sw=1, rx=8, layer="zones")
            # ODD: nome del package a destra, dove non entrano archi
            s.text(x1 - 10, y0 + 16, label.upper(), size=9, weight=700, mono=True, color=TEAL_DARK,
                   layer="zones", spacing="0.08em", anchor="end")
    draw_rels(s, paths, list(boxes.values()))
    for b in boxes.values():
        draw_box(s, b)
    for (anchor, dx, dy, lines) in notes:
        if isinstance(anchor, tuple):
            x0, y0 = colx[anchor[0]], rowy[anchor[1]]
        else:
            x0, y0 = boxes[anchor].x, boxes[anchor].y
        lines_text(s, x0 + dx, y0 + dy, lines, size=10, color=SOFT, italic=True, mask=False)
    s.save(out)
    return s
