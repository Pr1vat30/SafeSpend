"""Sequence diagram: legge un sottoinsieme di PlantUML e disegna nello stile dell'SDD.

Uso: python3 seqdiag.py spec.puml out.svg
Supporta: actor/boundary/control/entity/participant, -> e -->, activate/deactivate,
create, destroy, alt/else/opt/loop/end, ref over, == divisore ==, autonumber.
"""
import re
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "diagrammi_sdd", "src"))
from dd import *  # noqa

KINDS = {"actor": "Attore", "boundary": "Boundary", "control": "Control", "entity": "Entity",
         "participant": "Servizio esterno"}
FS = 10.5          # testo dei messaggi
WRAP = 30


def wrap(text, n=WRAP):
    out = []
    for part in [text.replace("\\n", " ")]:
        words, line = part.split(" "), ""
        for w in words:
            if line and len(line) + 1 + len(w) > n:
                out.append(line)
                line = w
            else:
                line = (line + " " + w).strip()
        out.append(line)
    return out


def parse(path):
    parts, order, ev = {}, [], []
    num = 0
    auto = False
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("'") or line.startswith("@") or line.startswith("!"):
            continue
        if line == "autonumber":
            auto = True
            continue
        m = re.match(r'^(actor|boundary|control|entity|participant)\s+(?:"([^"]+)"|(\S+))(?:\s+as\s+(\S+))?$', line)
        if m:
            kind, q, plain, alias = m.groups()
            name = q or plain
            alias = alias or name
            parts[alias] = {"name": name, "kind": kind, "created": False}
            order.append(alias)
            continue
        m = re.match(r'^create\s+(?:"([^"]+)"|(\S+))(?:\s+as\s+(\S+))?$', line)
        if m:
            q, plain, alias = m.groups()
            name = q or plain
            alias = alias or name
            if alias not in parts:
                parts[alias] = {"name": name, "kind": "entity", "created": True}
                order.append(alias)
            else:
                parts[alias]["created"] = True
            ev.append(("create", alias))
            continue
        m = re.match(r'^(\S+)\s+(-->|->)\s+(\S+)\s*:\s*(.*)$', line)
        if m:
            a, arrow, b, text = m.groups()
            num += 1
            text = text.replace("<<", "«").replace(">>", "»")
            ev.append(("msg", a, b, text, arrow == "-->", num if auto else None))
            continue
        m = re.match(r'^(activate|deactivate|destroy)\s+(\S+)$', line)
        if m:
            ev.append((m.group(1), m.group(2)))
            continue
        m = re.match(r'^(alt|opt|loop)\s*(.*)$', line)
        if m:
            ev.append(("start", m.group(1), m.group(2)))
            continue
        m = re.match(r'^else\s*(.*)$', line)
        if m:
            ev.append(("else", m.group(1)))
            continue
        if line == "end":
            ev.append(("end",))
            continue
        m = re.match(r'^==\s*(.*?)\s*==$', line)
        if m:
            ev.append(("divider", m.group(1)))
            continue
        m = re.match(r'^ref over\s+(.*?)\s*:\s*(.*)$', line)
        if m:
            ev.append(("ref", [p.strip() for p in m.group(1).split(",")], m.group(2)))
            continue
        raise ValueError(f"riga non riconosciuta: {line}")
    return parts, order, ev


def lw_of(lines):
    return max(len(l) for l in lines) * FS * 0.5


def label_lines(e):
    _, a, b, text, ret, n = e
    lines = wrap(text)
    if n is not None:
        lines[0] = f"{n}  {lines[0]}"
    return lines


def layout_x(parts, order, ev):
    idx = {p: i for i, p in enumerate(order)}
    hw = [max(len(parts[p]["name"]) * 11.5 * 0.56 + 24, 96) for p in order]
    gaps = [(hw[i] + hw[i + 1]) / 2 + 16 for i in range(len(order) - 1)] + [0]
    right_extra = 0
    for _ in range(3):
        for e in ev:
            if e[0] == "msg":
                i, j = idx[e[1]], idx[e[2]]
                lw = lw_of(label_lines(e))
                if i == j:
                    if i < len(order) - 1:
                        need = min(lw + 40, 130)
                        if gaps[i] < need:
                            gaps[i] = need
                    else:
                        right_extra = max(right_extra, lw + 48 - hw[i] / 2)
                else:
                    lo, hi = min(i, j), max(i, j)
                    need = lw + 28
                    have = sum(gaps[lo:hi])
                    if have < need:
                        for k in range(lo, hi):
                            gaps[k] += (need - have) / (hi - lo)
            elif e[0] == "ref":
                ids = sorted(idx[p] for p in e[1])
                need = tw(e[2], 10.5) + 80
                have = sum(gaps[ids[0]:ids[-1]])
                if have < need:
                    for k in range(ids[0], ids[-1]):
                        gaps[k] += (need - have) / max(1, ids[-1] - ids[0])
    xs = [56 + hw[0] / 2]
    for g in gaps[:-1]:
        xs.append(xs[-1] + g)
    return {p: xs[i] for i, p in enumerate(order)}, {p: hw[i] for i, p in enumerate(order)}, right_extra


def draw_head(s, p, info, x, y, w):
    kind = info["kind"]
    if kind == "actor":
        cx = x
        s.raw(f'<circle cx="{cx}" cy="{y + 8}" r="7" fill="{TINT}" stroke="{TEAL}" stroke-width="1.2"/>'
              f'<path d="M{cx},{y + 15} L{cx},{y + 30} M{cx - 10},{y + 21} L{cx + 10},{y + 21} '
              f'M{cx},{y + 30} L{cx - 8},{y + 41} M{cx},{y + 30} L{cx + 8},{y + 41}" '
              f'stroke="{TEAL}" stroke-width="1.2" fill="none"/>')
        s.text(cx, y + 56, info["name"], size=11.5, weight=600, anchor="middle")
        return
    k = "external" if kind == "participant" else "normal"
    s.node(x - w / 2, y, w, 52, [info["name"]], sub_lines=[KINDS[kind]], kind=k, align="center",
           title_size=11.5, sub_size=9)


def render(spec, out):
    parts, order, ev = parse(spec)
    X, HW, right_extra = layout_x(parts, order, ev)
    width = max(X.values()) + max(HW[order[-1]] / 2, right_extra) + 40
    slug = os.path.splitext(os.path.basename(out))[0].lower().replace("_", "-")
    s = SVG(0, 0, slug, os.path.splitext(os.path.basename(spec))[0],
            "Sequence diagram del caso d'uso: messaggi numerati tra Boundary, Control ed Entity.")
    HEAD_Y = 24
    y = HEAD_Y + 52 + 30
    active = {p: [] for p in order}
    bars = []
    head_y = {p: HEAD_Y for p in order}
    end_y = {}
    frames = []      # stack of dict
    done_frames = []
    content = []     # (x0, x1) del contenuto, per i riquadri
    last_arrow = y
    pending_create = set()
    last_target = ()

    def touch(x0, x1):
        for f in frames:
            f["x0"] = min(f["x0"], x0)
            f["x1"] = max(f["x1"], x1)

    for k, e in enumerate(ev):
        t = e[0]
        if t == "msg":
            _, a, b, text, ret, n = e
            lines = label_lines(e)
            nxt = ev[k + 1] if k + 1 < len(ev) else None
            xa, xb = X[a], X[b]
            color = TEAL if parts[a]["kind"] == "actor" or parts[b]["kind"] == "actor" else MUTED
            if a == b:
                i_a = order.index(a)
                room = (X[order[i_a + 1]] - X[a]) if i_a + 1 < len(order) else 240
                lines = wrap(text, max(14, int((room - 46) / (FS * 0.5))))
                if n is not None:
                    lines[0] = f"{n}  {lines[0]}"
                d = len(active[a])
                x0 = xa + 5 * d
                ytxt = y + 11
                for i, l in enumerate(lines):
                    msg_text(s, x0 + 34, ytxt + i * 13, l, "start", n if i == 0 else None)
                ay = y + 13 * len(lines) - 4
                s.edge([(x0, ay), (x0 + 28, ay), (x0 + 28, ay + 12), (x0 + 2, ay + 12)], color=color,
                       dash="5,4" if ret else None, head="open" if ret else "solid", sw=1.1, r=4)
                touch(x0, x0 + 34 + max(tw(l, FS) for l in lines))
                last_arrow = ay + 12
                last_target = (a, a)
                y = ay + 12 + 10
                continue
            d_to = 1 if xb > xa else -1
            da = len(active[a])
            db = len(active[b])
            if nxt and nxt[0] == "activate" and nxt[1] == b:
                db += 1
            if b in pending_create:
                db = 0
            xs = xa + d_to * 5 * da
            xe = xb - d_to * 5 * db
            for i, l in enumerate(lines):
                msg_text(s, (xs + xe) / 2, y + 11 + i * 13, l, "middle", n if i == 0 else None)
            ay = y + 13 * len(lines) + 2
            created_now = b in pending_create
            if created_now:
                head_y[b] = ay - 26
                xe = xb - d_to * HW[b] / 2
                pending_create.discard(b)
            s.edge([(xs, ay), (xe, ay)], color=color, dash="5,4" if ret else None,
                   head="open" if ret else "solid", sw=1.1)
            touch(min(xs, xe), max(xs, xe))
            if created_now:
                touch(xb - HW[b] / 2, xb + HW[b] / 2)
            last_target = (a, b)
            last_arrow = ay
            y = ay + (34 if created_now else 12)
        elif t == "create":
            pending_create.add(e[1])
        elif t == "activate":
            active[e[1]].append(last_arrow if e[1] in last_target else y + 6)
        elif t == "deactivate":
            if active[e[1]]:
                y0 = active[e[1]].pop()
                bars.append((e[1], y0, last_arrow + 4, len(active[e[1]])))
        elif t == "destroy":
            end_y[e[1]] = last_arrow
        elif t == "start":
            frames.append({"kind": e[1], "guards": [(y + 6, e[2])], "y0": y + 6, "x0": 1e9, "x1": -1e9,
                           "depth": len(frames)})
            y += 6 + 26
        elif t == "else":
            frames[-1]["guards"].append((y + 2, e[1]))
            y += 24
        elif t == "end":
            f = frames.pop()
            f["y1"] = y + 4
            pad = 22 - 4 * f["depth"]
            f["X0"] = max(16, f["x0"] - pad)
            gw = max(tw(g, 10, bold=True) for _, g in f["guards"]) + 70
            f["X1"] = max(f["x1"] + pad, f["X0"] + gw)
            done_frames.append(f)
            if frames:
                frames[-1]["x0"] = min(frames[-1]["x0"], f["X0"] - 4)
                frames[-1]["x1"] = max(frames[-1]["x1"], f["X1"] + 4)
            y += 12
        elif t == "divider":
            s.raw(f'<line x1="24" y1="{y + 10}" x2="{width - 24}" y2="{y + 10}" stroke="{TEAL_DARK}" '
                  f'stroke-width="1" stroke-dasharray="2,3"/>', "labels")
            w = tw(e[1], 10.5, bold=True) + 24
            s.rect(width / 2 - w / 2, y, w, 20, fill=TINT, stroke=TEAL_DARK, sw=1, rx=3, layer="labels")
            s.text(width / 2, y + 14, e[1], size=10.5, weight=600, anchor="middle", layer="labels")
            y += 38
        elif t == "ref":
            ids = [X[p] for p in e[1]]
            x0, x1 = min(ids) - 30, max(ids) + 30
            s.rect(x0, y, x1 - x0, 34, fill=PAPER, stroke=TEAL_DARK, sw=1, rx=2, layer="top")
            s.raw(f'<path d="M{x0},{y} L{x0 + 40},{y} L{x0 + 40},{y + 10} L{x0 + 32},{y + 16} L{x0},{y + 16} Z" '
                  f'fill="{TINT}" stroke="{TEAL_DARK}"/>', "top")
            s.text(x0 + 8, y + 12, "ref", size=9.5, weight=700, mono=True, color=TEAL_DARK, layer="top")
            s.text((x0 + x1) / 2 + 16, y + 23, e[2], size=10.5, anchor="middle", layer="top")
            touch(x0, x1)
            y += 46
    for p in order:
        while active[p]:
            y0 = active[p].pop()
            bars.append((p, y0, last_arrow + 6, len(active[p])))
    bottom = y + 10
    if done_frames:
        width = max(width, max(f["X1"] for f in done_frames) + 16)
    # riquadri combinati
    for f in done_frames:
        x0, x1 = f["X0"], f["X1"]
        s.rect(x0, f["y0"], x1 - x0, f["y1"] - f["y0"], fill="none", stroke=TEAL_DARK, sw=1, rx=2, layer="zones")
        kw = tw(f["kind"], 10, mono=True) + 18
        s.raw(f'<path d="M{x0},{f["y0"]} L{x0 + kw},{f["y0"]} L{x0 + kw},{f["y0"] + 11} L{x0 + kw - 7},{f["y0"] + 18} '
              f'L{x0},{f["y0"] + 18} Z" fill="{TINT}" stroke="{TEAL_DARK}"/>', "top")
        s.text(x0 + 8, f["y0"] + 13, f["kind"], size=10, weight=700, mono=True, color=TEAL_DARK, layer="top")
        for i, (gy, g) in enumerate(f["guards"]):
            if i == 0:
                gw_ = tw(f"[{g}]", 10, bold=True)
                s.rect(x0 + kw + 6, gy + 3, gw_ + 8, 14, fill=PAPER, stroke="none", sw=0, layer="top")
                s.text(x0 + kw + 10, gy + 13, f"[{g}]", size=10, weight=600, color=TEAL_DARK, layer="top")
            else:
                s.raw(f'<line x1="{x0}" y1="{gy}" x2="{x1}" y2="{gy}" stroke="{TEAL_DARK}" '
                      f'stroke-dasharray="6,4"/>', "zones")
                gw_ = tw(f"[{g}]", 10, bold=True)
                s.rect(x0 + 4, gy + 4, gw_ + 8, 14, fill=PAPER, stroke="none", sw=0, layer="top")
                s.text(x0 + 8, gy + 15, f"[{g}]", size=10, weight=600, color=TEAL_DARK, layer="top")
    # lifeline, teste, barre
    for p in order:
        x = X[p]
        top = head_y[p] + 56 if parts[p]["kind"] == "actor" else head_y[p] + 52
        if parts[p]["kind"] == "actor":
            top += 6
        yb = end_y.get(p, bottom)
        s.raw(f'<line x1="{x}" y1="{top}" x2="{x}" y2="{yb}" stroke="{ZONE}" stroke-dasharray="4,4"/>', "zones")
        if p in end_y:
            s.raw(f'<path d="M{x - 8},{yb - 8} L{x + 8},{yb + 8} M{x - 8},{yb + 8} L{x + 8},{yb - 8}" '
                  f'stroke="{INK}" stroke-width="1.6"/>', "top")
        draw_head(s, p, parts[p], x, head_y[p], HW[p])
    for p, y0, y1, depth in bars:
        x = X[p] + 5 * depth
        s.rect(x - 5, y0 - 4, 10, max(8, y1 - y0 + 4), fill=TINT, stroke=TEAL, sw=0.9, rx=1, layer="edges")
    ly = bottom + 24
    s.w, s.h = round(width), round(ly + 52)
    s.legend(ly, [("call", "chiamata", None), ("dep", "risposta", None),
                  ("box", "barra di attivazione", (TINT, TEAL))], x0=24, x1=width - 24)
    s.save(out)


def msg_text(s, x, y, text, anchor, n):
    w = len(text) * FS * 0.5
    x0 = x - w / 2 if anchor == "middle" else x
    s.layers["labels"].append(f'<rect x="{x0 - 3:.1f}" y="{y - 10:.1f}" width="{w + 6:.1f}" height="13" '
                              f'fill="{PAPER}" fill-opacity="0.9"/>')
    if n is not None:
        num, rest = text.split("  ", 1)
        s.layers["labels"].append(
            f'<text x="{x0:.1f}" y="{y}" font-family="{SANS}" font-size="{FS}" fill="{INK}">'
            f'<tspan font-weight="700" fill="{TEAL_DARK}">{num}</tspan> {escape_xml(rest)}</text>')
    else:
        s.layers["labels"].append(
            f'<text x="{x0:.1f}" y="{y}" font-family="{SANS}" font-size="{FS}" fill="{INK}">{escape_xml(text)}</text>')


def escape_xml(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
