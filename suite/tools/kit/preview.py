"""Draws the slides of a finished .pptx as SVG pictures, so the app can show them on a computer without PowerPoint.

It reads the .pptx itself (never the spec), so what you see is what is in the file. It covers what the skill's renderer
puts on slides: text, boxes, lines, circles, freeforms, tables, and bar, column, line, area, scatter and bubble charts.
Text is wrapped with the same font files the renderer measures with.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from xml.sax.saxutils import escape

from lxml import etree
from pptx import Presentation

EMU = 9525  # EMU in one pixel at 96 dpi: a 13.333 x 7.5 in slide is 1280 x 720
PT = 96 / 72
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
C = '{http://schemas.openxmlformats.org/drawingml/2006/chart}'
P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
FALLBACK = {'georgia': "Georgia, Gelasio, 'DejaVu Serif', serif", 'arial': "Arial, 'Liberation Sans', Arimo, sans-serif", 'calibri': 'Calibri, Carlito, sans-serif',
            'aptos': "Aptos, 'Segoe UI', Arial, sans-serif", 'aptos serif': "'Aptos Serif', Georgia, serif"}
DASH = {'dash': (4, 3), 'sysDash': (3, 1), 'sysDot': (1, 1), 'dot': (1, 3), 'lgDash': (8, 3), 'dashDot': (4, 3, 1, 3)}
measure = None  # the skill's renderer.measure, set by draw(): real font widths


def n(v: float) -> str:
    return f'{v:.2f}'.rstrip('0').rstrip('.') if abs(v) >= 0.005 else '0'


def child(el, *path):
    for tag in path:
        if el is None:
            return None
        el = el.find(tag)
    return el


def val(el, tag, default=None):
    hit = el.find(tag) if el is not None else None
    return default if hit is None else hit.get('val', default)


# ---------------------------------------------------------------- colours and lines

def paint(holder):
    """(colour, opacity) of a solidFill inside `holder`, or None."""
    fill = holder.find(f'{A}solidFill') if holder is not None else None
    clr = fill.find(f'{A}srgbClr') if fill is not None else None
    if clr is None:
        return None
    alpha = clr.find(f'{A}alpha')
    return '#' + clr.get('val'), (int(alpha.get('val')) / 100000 if alpha is not None else 1.0)


def fill_attr(sp_pr) -> str:
    got = paint(sp_pr)
    if not got:
        return 'fill="none"'
    return f'fill="{got[0]}"' + (f' fill-opacity="{n(got[1])}"' if got[1] < 1 else '')


def stroke(sp_pr, default=None) -> tuple[str, float]:
    """The stroke attributes of a shape's `ln`, and its width in pixels."""
    ln = sp_pr.find(f'{A}ln') if sp_pr is not None else None
    got = paint(ln) or (default if ln is None else None)
    if not got:
        return '', 0.0
    width = max(0.5, int(ln.get('w', 9525)) / EMU) if ln is not None else 1.0
    dash = child(ln, f'{A}prstDash') if ln is not None else None
    pattern = DASH.get(dash.get('val')) if dash is not None else None
    return (f'stroke="{got[0]}" stroke-width="{n(width)}"' + (f' stroke-opacity="{n(got[1])}"' if got[1] < 1 else '')
            + (f' stroke-dasharray="{" ".join(n(p * max(1, width)) for p in pattern)}"' if pattern else '')), width


# ---------------------------------------------------------------- text

def style_of(r_pr, base: dict) -> dict:
    out = dict(base)
    if r_pr is not None:
        if r_pr.get('sz'):
            out['size'] = int(r_pr.get('sz')) / 100
        if r_pr.get('b') is not None:
            out['bold'] = r_pr.get('b') == '1'
        if r_pr.get('i') is not None:
            out['italic'] = r_pr.get('i') == '1'
        face = r_pr.find(f'{A}latin')
        if face is not None and not face.get('typeface', '+').startswith('+'):
            out['font'] = face.get('typeface')
        got = paint(r_pr)
        if got:
            out['color'] = got[0]
    return out


def width_px(text: str, st: dict) -> float:
    return measure.width_pt(text, st['font'], st['size'], st['bold']) * PT


def words_of(runs):
    """[(word, style, a space follows)], with None for a line break and '\\t' kept as its own word."""
    for text, st in runs:
        for k, line in enumerate(re.split(r'[\n\v]', text)):
            if k:
                yield None
            for j, piece in enumerate(line.split('\t')):
                if j:
                    yield '\t', st, False
                parts = piece.split(' ')
                for i, part in enumerate(parts):
                    if part or i < len(parts) - 1:
                        yield part, st, i < len(parts) - 1


def break_lines(runs, width: float, left: float, first: float, wrap: bool):
    """Greedy word wrap, as PowerPoint does it: each line is (x of its start, [(x, text, style)], width)."""
    lines, cur, x, start = [], [], first, first
    glued = False  # the word before had no space after it: this one belongs to it ("7.5" + "%")
    words = list(words_of(runs))
    for i, item in enumerate(words):
        if item is None:
            lines.append((start, cur, x))
            cur, x, start, glued = [], left, left, False
            continue
        word, st, space = item
        if word == '\t':
            x = max(x, left) if x <= left else x + 24
            glued = False
            continue
        w = width_px(word, st)
        if wrap and cur and not glued and x + w > width + 0.4:
            while cur and not cur[-1][1].strip():
                cur.pop()
            lines.append((start, cur, x))
            cur, x, start = [], left, left
            if not word:
                continue
        if word:
            cur.append((x, word, st))
        x += w + (width_px(' ', st) if space else 0)
        glued = not space
    lines.append((start, cur, x))
    return lines


def line_out(parts, dx: float, y: float) -> str:
    """One line as text elements, a run of the same style in one piece."""
    out, group = [], []

    def flush():
        if not group:
            return
        x0, _, st = group[0]
        text, end = '', x0
        for k, (x, word, _) in enumerate(group):
            text += ('' if k == 0 or x - end < 0.3 else ' ') + word
            end = x + width_px(word, st)
        length = end - x0
        fam = FALLBACK.get(st['font'].lower(), f"'{st['font']}', sans-serif")
        # The length holds the line in place when a computer has only a stand-in for the font.
        fit = f' textLength="{n(length)}" lengthAdjust="spacingAndGlyphs"' if length > 24 else ''
        out.append(f'<text x="{n(x0 + dx)}" y="{n(y)}" font-family="{fam}" font-size="{n(st["size"] * PT)}"'
                   + (' font-weight="700"' if st['bold'] else '') + (' font-style="italic"' if st.get('italic') else '')
                   + f' fill="{st["color"]}"{fit}>{escape(text)}</text>')
        group.clear()

    for part in parts:
        if group:  # a new style, or a gap wider than one space: its own piece
            x, word, st = group[-1]
            if part[2] != st or part[0] - x - width_px(word, st) > width_px(' ', st) * 1.6:
                flush()
        group.append(part)
    flush()
    return ''.join(out)


BASE = {'size': 18.0, 'bold': False, 'italic': False, 'font': 'Arial', 'color': '#000000'}


def paragraphs(tx, width: float, base=BASE, wrap=True):
    """[(lines, height of each line, space before, space after, align)] of a text body."""
    out = []
    for p in tx.findall(f'{A}p'):
        p_pr = p.find(f'{A}pPr')
        st0 = style_of(child(p_pr, f'{A}defRPr'), base)
        runs = []
        for el in p:
            if el.tag in (f'{A}r', f'{A}fld'):
                runs.append((child(el, f'{A}t').text or '', style_of(el.find(f'{A}rPr'), st0)))
            elif el.tag == f'{A}br':
                runs.append(('\n', style_of(el.find(f'{A}rPr'), runs[-1][1] if runs else st0)))
        left = int(p_pr.get('marL', 0)) / EMU if p_pr is not None else 0
        first = left + (int(p_pr.get('indent', 0)) / EMU if p_pr is not None else 0)
        pct = child(p_pr, f'{A}lnSpc', f'{A}spcPct')
        exact = child(p_pr, f'{A}lnSpc', f'{A}spcPts')
        scale = int(pct.get('val')) / 100000 if pct is not None else 1.0

        def gap(tag):
            pts = child(p_pr, tag, f'{A}spcPts')
            return int(pts.get('val')) / 100 * PT if pts is not None else 0.0

        lines = []
        for start, parts, end in break_lines(runs, width, left, first, wrap):
            styles = [part[2] for part in parts] or [runs[0][1] if runs else style_of(p.find(f'{A}endParaRPr'), st0)]
            high = max(st['size'] * PT * measure.line_pitch(st['font'], st['bold']) for st in styles)
            lines.append((start, parts, end, int(exact.get('val')) / 100 * PT if exact is not None else high * scale))
        out.append((lines, gap(f'{A}spcBef'), gap(f'{A}spcAft'), p_pr.get('algn', 'l') if p_pr is not None else 'l'))
    return out


def text_height(paras) -> float:
    total = sum(line[3] for lines, *_ in paras for line in lines)
    return total + sum(p[1] for p in paras[1:]) + sum(p[2] for p in paras[:-1])


def text_box(tx, x, y, w, h, body=None, base=BASE) -> str:
    """The text of a shape or a table cell, inside its margins."""
    if tx is None or not any((t.text or '').strip() for t in tx.iter(f'{A}t')):
        return ''
    b = body if body is not None else {}
    li, ri, ti, bi = (int(b.get(k, d)) / EMU for k, d in (('lIns', 91440), ('rIns', 91440), ('tIns', 45720), ('bIns', 45720)))
    turned = b.get('vert') in ('vert270', 'vert')
    if turned:  # drawn flat, then turned about the box's middle
        cx, cy = x + w / 2, y + h / 2
        x, y, w, h = cx - h / 2, cy - w / 2, h, w
    wrap = b.get('wrap', 'square') != 'none'
    inner = max(1.0, w - li - ri)
    paras = paragraphs(tx, inner, base, wrap)
    tall = text_height(paras)
    room = h - ti - bi
    top = y + ti + {'ctr': (room - tall) / 2, 'b': room - tall}.get(b.get('anchor', 't'), 0.0)
    out = []
    for i, (lines, before, after, align) in enumerate(paras):
        top += before if i else 0
        for start, parts, end, high in lines:
            if parts:
                last_x, last, st = parts[-1]
                right = last_x + width_px(last, st)
                dx = x + li + {'ctr': (inner - right - start) / 2, 'r': inner - right}.get(align, 0.0)
                out.append(line_out(parts, dx, top + high * 0.8))
            top += high
        top += after
    text = ''.join(out)
    if turned:
        text = f'<g transform="rotate({-90 if b.get("vert") == "vert270" else 90} {n(x + w / 2)} {n(y + h / 2)})">{text}</g>'
    return text


# ---------------------------------------------------------------- shapes

def adjust(geom, name, default):
    for gd in geom.iter(f'{A}gd'):
        if gd.get('name') == name:
            return float(gd.get('fmla', f'val {default}').split()[-1])
    return float(default)


def outline(sp_pr, x, y, w, h) -> str | None:
    """The shape's outline, as an SVG element without its paint: `<rect ... ` left open."""
    geom = sp_pr.find(f'{A}prstGeom')
    if geom is not None:
        kind = geom.get('prst')
        if kind == 'ellipse':
            return f'<ellipse cx="{n(x + w / 2)}" cy="{n(y + h / 2)}" rx="{n(w / 2)}" ry="{n(h / 2)}"'
        if kind == 'roundRect':
            r = min(w, h) * min(50000, adjust(geom, 'adj', 16667)) / 100000
            return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(r)}"'
        if kind == 'diamond':
            return f'<path d="M{n(x + w / 2)} {n(y)}L{n(x + w)} {n(y + h / 2)}L{n(x + w / 2)} {n(y + h)}L{n(x)} {n(y + h / 2)}Z"'
        if kind in ('chevron', 'homePlate'):
            d = min(w, min(w, h) * adjust(geom, 'adj', 50000) / 100000)
            notch = f'L{n(x + d)} {n(y + h / 2)}' if kind == 'chevron' else ''
            return f'<path d="M{n(x)} {n(y)}H{n(x + w - d)}L{n(x + w)} {n(y + h / 2)}L{n(x + w - d)} {n(y + h)}H{n(x)}{notch}Z"'
        if kind == 'triangle':
            return f'<path d="M{n(x + w / 2)} {n(y)}L{n(x + w)} {n(y + h)}H{n(x)}Z"'
        if kind in ('rightArrow', 'downArrow'):
            if kind == 'rightArrow':
                d = min(w, h * adjust(geom, 'adj2', 50000) / 100000)
                t = h * (1 - adjust(geom, 'adj1', 50000) / 100000) / 2
                return f'<path d="M{n(x)} {n(y + t)}H{n(x + w - d)}V{n(y)}L{n(x + w)} {n(y + h / 2)}L{n(x + w - d)} {n(y + h)}V{n(y + h - t)}H{n(x)}Z"'
            d = min(h, w * adjust(geom, 'adj2', 50000) / 100000)
            t = w * (1 - adjust(geom, 'adj1', 50000) / 100000) / 2
            return f'<path d="M{n(x + t)} {n(y)}V{n(y + h - d)}H{n(x)}L{n(x + w / 2)} {n(y + h)}L{n(x + w)} {n(y + h - d)}H{n(x + w - t)}V{n(y)}Z"'
        if kind == 'pie':
            a0, a1 = adjust(geom, 'adj1', 0) / 60000, adjust(geom, 'adj2', 16200000) / 60000
            sweep = (a1 - a0) % 360 or 360
            if sweep > 359.9:
                return f'<ellipse cx="{n(x + w / 2)}" cy="{n(y + h / 2)}" rx="{n(w / 2)}" ry="{n(h / 2)}"'
            at = lambda a: f'{n(x + w / 2 + w / 2 * math.cos(math.radians(a)))} {n(y + h / 2 + h / 2 * math.sin(math.radians(a)))}'  # noqa: E731
            return f'<path d="M{n(x + w / 2)} {n(y + h / 2)}L{at(a0)}A{n(w / 2)} {n(h / 2)} 0 {int(sweep > 180)} 1 {at(a1)}Z"'
        return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}"'
    custom = sp_pr.find(f'{A}custGeom')
    if custom is None:
        return None
    d = []
    for path in custom.iter(f'{A}path'):
        sx, sy = w / max(1.0, float(path.get('w') or 1)), h / max(1.0, float(path.get('h') or 1))
        for step in path:
            pts = [(x + float(pt.get('x')) * sx, y + float(pt.get('y')) * sy) for pt in step.iter(f'{A}pt')]
            letter = {'moveTo': 'M', 'lnTo': 'L', 'cubicBezTo': 'C', 'quadBezTo': 'Q', 'close': 'Z'}.get(etree.QName(step).localname, '')
            d.append(letter + ' '.join(f'{pt[0]:.1f} {pt[1]:.1f}' for pt in pts))
    return f'<path fill-rule="evenodd" d="{"".join(d)}"'


def shape(el) -> str:
    sp_pr = el.find(f'{P}spPr')
    xfrm = child(sp_pr, f'{A}xfrm')
    if xfrm is None:
        return ''
    off, ext = xfrm.find(f'{A}off'), xfrm.find(f'{A}ext')
    x, y, w, h = int(off.get('x')) / EMU, int(off.get('y')) / EMU, int(ext.get('cx')) / EMU, int(ext.get('cy')) / EMU
    line, width = stroke(sp_pr)
    turn = int(xfrm.get('rot', 0)) / 60000
    if el.tag == f'{P}cxnSp' or (child(sp_pr, f'{A}prstGeom') is not None and child(sp_pr, f'{A}prstGeom').get('prst') == 'line'):
        x1, x2 = (x + w, x) if xfrm.get('flipH') == '1' else (x, x + w)
        y1, y2 = (y + h, y) if xfrm.get('flipV') == '1' else (y, y + h)
        out = f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" {line}/>' if line else ''
        ln = child(sp_pr, f'{A}ln')
        for tag, (tx, ty), (fx, fy) in (('tailEnd', (x2, y2), (x1, y1)), ('headEnd', (x1, y1), (x2, y2))):
            end = child(ln, f'{A}{tag}')
            if out and end is not None and end.get('type', 'none') != 'none':
                long = math.hypot(tx - fx, ty - fy) or 1
                ux, uy, s = (tx - fx) / long, (ty - fy) / long, 3.2 * max(1.5, width)
                out += (f'<path d="M{n(tx)} {n(ty)}L{n(tx - ux * s - uy * s / 2)} {n(ty - uy * s + ux * s / 2)}'
                        f'L{n(tx - ux * s + uy * s / 2)} {n(ty - uy * s - ux * s / 2)}Z" fill="{paint(ln)[0]}"/>')
    else:
        got = outline(sp_pr, x, y, w, h)
        out = f'{got} {fill_attr(sp_pr)} {line}/>' if got and (paint(sp_pr) or line) else ''
    flip = (-1 if xfrm.get('flipH') == '1' else 1, -1 if xfrm.get('flipV') == '1' else 1)
    if el.tag != f'{P}cxnSp' and flip != (1, 1) and out:
        out = f'<g transform="translate({n(x + w / 2)} {n(y + h / 2)}) scale({flip[0]} {flip[1]}) translate({n(-x - w / 2)} {n(-y - h / 2)})">{out}</g>'
    tx = el.find(f'{P}txBody')
    out += text_box(tx, x, y, w, h, child(tx, f'{A}bodyPr'))
    return f'<g transform="rotate({n(turn)} {n(x + w / 2)} {n(y + h / 2)})">{out}</g>' if turn and out else out


def table(tbl, x, y) -> str:
    cols = [int(c.get('w')) / EMU for c in tbl.iter(f'{A}gridCol')]
    back, front = [], []
    for tr in tbl.findall(f'{A}tr'):
        cells = tr.findall(f'{A}tc')
        high = int(tr.get('h')) / EMU
        laid = []
        for i, tc in enumerate(cells):
            pr = tc.find(f'{A}tcPr')
            m = {k: (pr.get(a, d) if pr is not None else d) for k, a, d in (('lIns', 'marL', '91440'), ('rIns', 'marR', '91440'), ('tIns', 'marT', '45720'), ('bIns', 'marB', '45720'))}
            m['anchor'] = pr.get('anchor', 't') if pr is not None else 't'
            span = int(tc.get('gridSpan', 1))
            w = sum(cols[i:i + span])
            tx = tc.find(f'{A}txBody')
            if any((t.text or '').strip() for t in tx.iter(f'{A}t')):  # a row grows with its text
                inner = w - (int(m['lIns']) + int(m['rIns'])) / EMU
                high = max(high, text_height(paragraphs(tx, max(1, inner))) + (int(m['tIns']) + int(m['bIns'])) / EMU)
            laid.append((sum(cols[:i]) + x, w, tx, pr, m, tc.get('hMerge') == '1'))
        for cx, w, tx, pr, m, merged in laid:
            if merged:
                continue
            if paint(pr):
                back.append(f'<rect x="{n(cx)}" y="{n(y)}" width="{n(w)}" height="{n(high)}" {fill_attr(pr)}/>')
            for side, (x1, y1, x2, y2) in (('lnL', (cx, y, cx, y + high)), ('lnR', (cx + w, y, cx + w, y + high)), ('lnT', (cx, y, cx + w, y)), ('lnB', (cx, y + high, cx + w, y + high))):
                ln = pr.find(f'{A}{side}') if pr is not None else None
                got = paint(ln)
                if got:
                    front.append(f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" stroke="{got[0]}" stroke-width="{n(int(ln.get("w", 9525)) / EMU)}"/>')
            front.append(text_box(tx, cx, y, w, high, m))
        y += high
    return ''.join(back + front)


# ---------------------------------------------------------------- charts

def show_number(v: float, code: str) -> str:
    """A number as its Excel format shows it: 0.0%, "$"#,##0"M", 0.0"x"."""
    parts = (code or 'General').split(';')
    part = parts[1] if v < 0 and len(parts) > 1 else parts[0]
    negative = v < 0 and len(parts) < 2
    v = abs(v)
    if part == 'General':
        return ('−' if negative else '') + f'{v:g}'
    pattern = re.search(r'[#0][#0,]*(?:\.(0+|#+))?', re.sub(r'"[^"]*"', lambda m: '\x00' * len(m.group(0)), part))
    if not pattern:
        return part.replace('"', '')
    v = v * 100 if '%' in part else v
    digits = len(pattern.group(1) or '')
    text = f'{v:,.{digits}f}' if ',' in pattern.group(0) else f'{v:.{digits}f}'
    clean = lambda s: re.sub(r'[\\"]|_.', '', s)  # noqa: E731
    return ('−' if negative else '') + clean(part[:pattern.start()]) + text + clean(part[pattern.end():])


def cached(holder) -> dict[int, str]:
    """{index: value} from a chart's own copy of its data."""
    if holder is None:
        return {}
    return {int(pt.get('idx')): (pt.find(f'{C}v').text or '') for pt in holder.iter(f'{C}pt') if pt.find(f'{C}v') is not None}


def numbers(holder, count=None) -> list[float | None]:
    got = {i: float(v) for i, v in cached(holder).items() if v not in ('', None)}
    size = count or int(next((e.get('val') for e in holder.iter(f'{C}ptCount')), 0)) if holder is not None else 0
    return [got.get(i) for i in range(size)]


def nice(top: float) -> float:
    if top <= 0:
        return 1.0
    step = 10 ** math.floor(math.log10(top))
    return next(m * step for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if m * step >= top * 1.04 or m == 10)


class Chart:
    def __init__(self, space, x, y, w, h):
        self.box = (x, y, w, h)
        self.space = space
        self.plot = child(space, f'{C}chart', f'{C}plotArea')
        self.base = style_of(child(space, f'{C}txPr', f'{A}p', f'{A}pPr', f'{A}defRPr'), {**BASE, 'size': 10.0, 'color': '#2E3A44'})
        self.out: list[str] = []
        self.late: list[str] = []  # labels go over every bar and line

    def tick_style(self, axis):
        return style_of(child(axis, f'{C}txPr', f'{A}p', f'{A}pPr', f'{A}defRPr'), self.base)

    def words(self, text, cx, cy, st, align='ctr', width=None):
        """A label of one or more lines, its middle at (cx, cy)."""
        lines = break_lines([(text, st)], width or 9999, 0, 0, width is not None)
        high = st['size'] * PT * measure.line_pitch(st['font'], st['bold'])
        top = cy - high * len(lines) / 2
        for _, parts, _ in lines:
            if parts:
                right = parts[-1][0] + width_px(parts[-1][1], st)
                self.late.append(line_out(parts, cx - {'ctr': right / 2, 'r': right, 'l': 0}[align], top + high * 0.8))
            top += high

    def label_of(self, ser, i, value, horizontal, default):
        """(runs of text, position) of a point's data label, or None."""
        labels = ser.find(f'{C}dLbls')
        if labels is None:
            labels = child(ser.getparent(), f'{C}dLbls')
        if labels is None:
            return None
        own = next((d for d in ser.iterfind(f'{C}dLbls/{C}dLbl') if val(d, f'{C}idx') == str(i)), None)
        source = own if own is not None else labels
        if own is not None and val(own, f'{C}delete') in ('1', ''):
            return None
        place = val(source, f'{C}dLblPos') or val(labels, f'{C}dLblPos') or default
        st = style_of(child(labels, f'{C}txPr', f'{A}p', f'{A}pPr', f'{A}defRPr'), self.base)
        if own is not None:
            st = style_of(child(own, f'{C}txPr', f'{A}p', f'{A}pPr', f'{A}defRPr'), st)
            rich = child(own, f'{C}tx', f'{C}rich')
            if rich is not None:
                runs = [(r.find(f'{A}t').text or '', style_of(r.find(f'{A}rPr'), st)) for r in rich.iter(f'{A}r')]
                return runs, place
        if val(source, f'{C}showVal', '0') != '1' or value is None:
            return None
        fmt = source.find(f'{C}numFmt') if source.find(f'{C}numFmt') is not None else labels.find(f'{C}numFmt')
        code = fmt.get('formatCode') if fmt is not None else next((f.text for f in ser.iter(f'{C}formatCode')), 'General')
        return [(show_number(value, code), st)], place

    def put(self, runs, cx, cy, align='ctr'):
        lines = break_lines(runs, 9999, 0, 0, False)
        high = max(st['size'] for _, st in runs) * PT * 1.2
        top = cy - high * len(lines) / 2
        for _, parts, _ in lines:
            if parts:
                right = parts[-1][0] + width_px(parts[-1][1], parts[-1][2])
                self.late.append(line_out(parts, cx - {'ctr': right / 2, 'r': right, 'l': 0}[align], top + high * 0.8))
            top += high

    def area(self, cat_axis, names, horizontal, st, legend_h):
        """The inner plot area: the one the file fixes, or the whole frame less the names beside it."""
        x, y, w, h = self.box
        fixed = child(self.plot, f'{C}layout', f'{C}manualLayout')
        if fixed is not None and val(fixed, f'{C}w') is not None:
            fx, fy, fw, fh = (float(val(fixed, f'{C}{k}', 0)) for k in 'xywh')
            return x + fx * w, y + fy * h, fw * w, fh * h
        pad = 12
        hidden = cat_axis is None or val(cat_axis, f'{C}delete') in ('1', '') and cat_axis.find(f'{C}delete') is not None or val(cat_axis, f'{C}tickLblPos') == 'none'
        if horizontal:
            widest = max((max(width_px(line, st) for line in name.split('\n')) for name in names), default=0) if not hidden else 0
            side = min(widest + 14, w * 0.42)
            return x + pad + side, y + pad + legend_h, w - side - pad * 2, h - pad * 2 - legend_h
        rows = 1
        if not hidden and names:
            slot = (w - pad * 2) / len(names)
            rows = max(len(break_lines([(name, st)], slot, 0, 0, True)) for name in names)
        under = 0 if hidden else rows * st['size'] * PT * 1.2 + 10
        return x + pad, y + pad + legend_h, w - pad * 2, h - pad * 2 - under - legend_h

    def legend(self) -> float:
        box = child(self.space, f'{C}chart', f'{C}legend')
        if box is None:
            return 0
        st = style_of(child(box, f'{C}txPr', f'{A}p', f'{A}pPr', f'{A}defRPr'), self.base)
        items = []
        for ser in self.plot.iter(f'{C}ser'):
            pr = ser.find(f'{C}spPr')
            items.append((next(iter(cached(ser.find(f'{C}tx')).values()), ''), (paint(pr) or paint(child(pr, f'{A}ln')) or ('#999999', 1))[0], ser.getparent().tag == f'{C}lineChart'))
        x, y, w, h = self.box
        total = sum(width_px(name, st) + 34 for name, *_ in items)
        where = val(box, f'{C}legendPos', 'r')
        left = x + (w - total) / 2 if where in ('t', 'b') else x + w - total
        top = y + h - 12 if where == 'b' else y + 12
        for name, color, is_line in items:
            self.out.append(f'<rect x="{n(left)}" y="{n(top - (1.5 if is_line else 5))}" width="{16 if is_line else 10}" height="{3 if is_line else 10}" fill="{color}"/>')
            self.words(name, left + (22 if is_line else 16), top, st, 'l')
            left += width_px(name, st) + 34
        return 24 if where == 't' else 0

    def draw(self) -> str:
        kinds = [el for el in self.plot if etree.QName(el).localname.endswith('Chart')]
        axes = {val(ax, f'{C}axId'): ax for ax in self.plot if etree.QName(ax).localname in ('catAx', 'valAx', 'dateAx')}
        legend_h = self.legend()
        if any(etree.QName(k).localname in ('scatterChart', 'bubbleChart') for k in kinds):
            self.scatter(kinds[0], axes, legend_h)
        else:
            self.columns(kinds, axes, legend_h)
        return ''.join(self.out + self.late)

    def limits(self, axis, low, high):
        scale = axis.find(f'{C}scaling') if axis is not None else None
        top, bottom = val(scale, f'{C}max'), val(scale, f'{C}min')
        hi = float(top) if top is not None else (nice(high) if high > 0 else 0.0)
        lo = float(bottom) if bottom is not None else (-nice(-low) if low < 0 else 0.0)
        return lo, (hi if hi > lo else lo + 1)

    def columns(self, kinds, axes, legend_h):
        first = kinds[0]
        ids = [a.get('val') for a in first.findall(f'{C}axId')]
        cat_axis, val_axis = (axes.get(i) for i in (ids + [None, None])[:2])
        horizontal = val(first, f'{C}barDir') == 'bar'
        series = [(k, s) for k in kinds for s in k.findall(f'{C}ser')]
        names_at = cached(series[0][1].find(f'{C}cat')) if series else {}
        count = max((int(next((e.get('val') for e in s.iter(f'{C}ptCount') if e.getparent().tag in (f'{C}strCache', f'{C}numCache') and e.getparent().getparent().getparent().tag == f'{C}val'), 0)) for _, s in series), default=0)
        names = [names_at.get(i, '') for i in range(count)]
        data = {id(s): numbers(s.find(f'{C}val'), count) for _, s in series}
        st = self.tick_style(cat_axis)
        px, py, pw, ph = self.area(cat_axis, names, horizontal, st, legend_h)
        stacked = {id(k): val(k, f'{C}grouping') in ('stacked', 'percentStacked') for k in kinds}
        share = val(first, f'{C}grouping') == 'percentStacked'
        totals = [sum(abs(data[id(s)][i] or 0) for k, s in series if stacked[id(k)]) or 1 for i in range(count)]
        ups = [sum(max(0, data[id(s)][i] or 0) for k, s in series if stacked[id(k)]) for i in range(count)]
        downs = [sum(min(0, data[id(s)][i] or 0) for k, s in series if stacked[id(k)]) for i in range(count)]
        flat = [v for k, s in series if not stacked[id(k)] for v in data[id(s)] if v is not None]
        lo, hi = (0.0, 1.0) if share else self.limits(val_axis, min([0, *flat, *downs]), max([0, *flat, *ups]))
        if share and val_axis is not None:
            lo, hi = self.limits(val_axis, 0, 1) if val(val_axis.find(f'{C}scaling'), f'{C}max') is not None else (0.0, 1.0)
        back = val(child(cat_axis, f'{C}scaling'), f'{C}orientation') == 'maxMin'
        slot = (ph if horizontal else pw) / max(1, count)
        edge = val(val_axis, f'{C}crossBetween') == 'midCat'

        def along(i):  # the middle of a category's slot
            if edge and count > 1:
                return px + pw * i / (count - 1)
            k = count - 1 - i if (horizontal and not back) or (back and not horizontal) else i
            return (py if horizontal else px) + slot * (k + 0.5)

        def level(v):
            part = (min(max(v, lo), hi) - lo) / (hi - lo)
            return px + part * pw if horizontal else py + ph - part * ph

        zero = level(0)
        for kind in kinds:
            tag = etree.QName(kind).localname
            mine = kind.findall(f'{C}ser')
            if tag == 'barChart':
                self.bars(kind, mine, data, count, along, level, slot, horizontal, stacked[id(kind)], totals if share else None)
            elif tag == 'areaChart':
                base = [0.0] * count
                for ser in mine:
                    up = [b + (v or 0) / (totals[i] if share else 1) for i, (b, v) in enumerate(zip(base, data[id(ser)]))]
                    pts = [(along(i), level(v)) for i, v in enumerate(up)] + [(along(i), level(v)) for i, v in reversed(list(enumerate(base)))]
                    pr = ser.find(f'{C}spPr')
                    self.out.append(f'<path d="M{"L".join(f"{n(a)} {n(b)}" for a, b in pts)}Z" {fill_attr(pr)} {stroke(pr)[0]}/>')
                    base = up
            elif tag == 'lineChart':
                self.lines(kind, mine, data, count, along, level)
        self.axis(cat_axis, names, along, zero, slot, horizontal, st, (px, py, pw, ph))

    def axis(self, axis, names, along, zero, slot, horizontal, st, plot):
        px, py, pw, ph = plot
        gone = axis is None or (axis.find(f'{C}delete') is not None and val(axis, f'{C}delete', '1') != '0')
        if gone:
            return
        line = stroke(axis.find(f'{C}spPr'), ('#868686', 1.0))[0]
        if line:
            ends = (zero, py, zero, py + ph) if horizontal else (px, zero, px + pw, zero)
            self.late.insert(0, f'<line x1="{n(ends[0])}" y1="{n(ends[1])}" x2="{n(ends[2])}" y2="{n(ends[3])}" {line}/>')
        where = val(axis, f'{C}tickLblPos', 'nextTo')
        if where == 'none':
            return
        for i, name in enumerate(names):
            if horizontal:
                self.words(name, (px if where == 'low' else zero) - 9, along(i), st, 'r', max(30, (px if where == 'low' else zero) - self.box[0] - 8))
            else:
                rows = len(break_lines([(name, st)], slot * 0.98, 0, 0, True))
                self.words(name, along(i), (py + ph if where == 'low' else zero) + 7 + rows * st['size'] * PT * 0.6, st, 'ctr', slot * 0.98)

    def bars(self, kind, mine, data, count, along, level, slot, horizontal, stacked, totals):
        gap = float(val(kind, f'{C}gapWidth', 150)) / 100
        lap = float(val(kind, f'{C}overlap', 100 if stacked else 0)) / 100
        across = 1 if stacked else len(mine) - (len(mine) - 1) * lap
        thick = slot / (across + gap)
        up, down = [0.0] * count, [0.0] * count
        for k, ser in enumerate(mine):
            pr = ser.find(f'{C}spPr')
            points = {val(d, f'{C}idx'): d.find(f'{C}spPr') for d in ser.findall(f'{C}dPt')}
            for i, v in enumerate(data[id(ser)]):
                if v is None:
                    continue
                part = v / totals[i] if totals else v
                pile = up if part >= 0 else down
                start = pile[i] if stacked else 0.0
                pile[i] += part if stacked else 0
                a, b = level(start), level(start + part)
                mid = along(i)
                order = len(mine) - 1 - k if horizontal and val(child(kind.getparent().find(f'{C}catAx'), f'{C}scaling'), f'{C}orientation') != 'maxMin' else k
                at = mid - thick / 2 if stacked else mid - thick * across / 2 + order * thick * (1 - lap)
                own = points.get(str(i))
                look = own if own is not None else pr
                box = (min(a, b), at, abs(b - a), thick) if horizontal else (at, min(a, b), thick, abs(b - a))
                if (paint(look) or stroke(look)[0]) and box[2 if horizontal else 3] > 0.05:
                    self.out.append(f'<rect x="{n(box[0])}" y="{n(box[1])}" width="{n(box[2])}" height="{n(box[3])}" {fill_attr(look)} {stroke(look)[0]}/>')
                label = self.label_of(ser, i, v, horizontal, 'ctr' if stacked else 'outEnd')
                if not label:
                    continue
                runs, place = label
                sign = 1 if part >= 0 else -1
                middle = at + thick / 2
                size = max(s['size'] for _, s in runs) * PT
                if place == 'outEnd':
                    self.put(runs, b + 6 * sign, middle, 'l' if sign > 0 else 'r') if horizontal else self.put(runs, middle, b - sign * (size * 0.6 + 4))
                elif place == 'inEnd':
                    self.put(runs, b - 6 * sign, middle, 'r' if sign > 0 else 'l') if horizontal else self.put(runs, middle, b + sign * (size * 0.6 + 4))
                elif place == 'inBase':
                    self.put(runs, a + 6 * sign, middle, 'l' if sign > 0 else 'r') if horizontal else self.put(runs, middle, a - sign * (size * 0.6 + 4))
                else:
                    self.put(runs, (a + b) / 2, middle) if horizontal else self.put(runs, middle, (a + b) / 2)

    def lines(self, kind, mine, data, count, along, level):
        for ser in mine:
            pr = ser.find(f'{C}spPr')
            own = {int(val(d, f'{C}idx')): d for d in ser.findall(f'{C}dPt')}
            pts = [(along(i), level(v)) if v is not None else None for i, v in enumerate(data[id(ser)])]
            base = stroke(pr)[0]
            run: list = []
            for i in range(1, len(pts)):  # a point's own line style is the piece that ends at it
                look = stroke(own[i].find(f'{C}spPr'))[0] if i in own and own[i].find(f'{C}spPr') is not None and child(own[i], f'{C}spPr', f'{A}ln') is not None else base
                if pts[i] and pts[i - 1] and look:
                    if run and run[-1][0] == look and run[-1][1][-1] == pts[i - 1]:
                        run[-1][1].append(pts[i])
                    else:
                        run.append((look, [pts[i - 1], pts[i]]))
            for look, path in run:
                self.out.append(f'<path d="M{"L".join(f"{n(a)} {n(b)}" for a, b in path)}" fill="none" stroke-linejoin="round" stroke-linecap="round" {look}/>')
            for i, pt in enumerate(pts):
                if not pt:
                    continue
                self.marker(own[i].find(f'{C}marker') if i in own and own[i].find(f'{C}marker') is not None else ser.find(f'{C}marker'), pt, pr)
                label = self.label_of(ser, i, data[id(ser)][i], False, 'r')
                if label:
                    self.beside(label, pt, 3)

    def marker(self, mark, pt, pr):
        kind = val(mark, f'{C}symbol', 'none') if mark is not None else 'none'
        if kind == 'none':
            return
        r = float(val(mark, f'{C}size', 5)) * PT / 2
        look = mark.find(f'{C}spPr') if mark.find(f'{C}spPr') is not None else pr
        self.out.append(f'<circle cx="{n(pt[0])}" cy="{n(pt[1])}" r="{n(r)}" {fill_attr(look)} {stroke(look)[0]}/>')

    def beside(self, label, pt, r):
        runs, place = label
        size = max(s['size'] for _, s in runs) * PT
        x, y = pt
        dx, dy, align = {'l': (-r - 4, 0, 'r'), 't': (0, -r - size * 0.6 - 3, 'ctr'), 'b': (0, r + size * 0.6 + 3, 'ctr'), 'ctr': (0, 0, 'ctr')}.get(place, (r + 4, 0, 'l'))
        self.put(runs, x + dx, y + dy, align)

    def scatter(self, kind, axes, legend_h):
        ids = [a.get('val') for a in kind.findall(f'{C}axId')]
        ax, ay = axes[ids[0]], axes[ids[1]]
        series = kind.findall(f'{C}ser')
        xs = {id(s): numbers(s.find(f'{C}xVal')) for s in series}
        ys = {id(s): numbers(s.find(f'{C}yVal')) for s in series}
        every = lambda got: [v for vs in got.values() for v in vs if v is not None] or [0, 1]  # noqa: E731
        sx, sy = self.tick_style(ax), self.tick_style(ay)
        px, py, pw, ph = self.area(ax, ['0'], False, sx, legend_h)
        lo_x, hi_x = self.limits(ax, min(every(xs)), max(every(xs)))
        lo_y, hi_y = self.limits(ay, min(every(ys)), max(every(ys)))
        at = lambda a, b: (px + (a - lo_x) / (hi_x - lo_x) * pw, py + ph - (b - lo_y) / (hi_y - lo_y) * ph)  # noqa: E731
        for axis, lo, hi, st, flat in ((ax, lo_x, hi_x, sx, True), (ay, lo_y, hi_y, sy, False)):
            if val(axis, f'{C}delete', '0') == '1':
                continue
            line = stroke(axis.find(f'{C}spPr'), ('#868686', 1.0))[0]
            if line:
                self.out.append(f'<line x1="{n(px)}" y1="{n(py + ph if flat else py)}" x2="{n(px + pw if flat else px)}" y2="{n(py + ph)}" {line}/>')
            if val(axis, f'{C}tickLblPos', 'nextTo') == 'none':
                continue
            step = float(val(axis, f'{C}majorUnit', 0)) or (hi - lo) / 5
            code = child(axis, f'{C}numFmt')
            v = lo
            while v <= hi + step * 1e-6:
                x, y = at(v, lo_y) if flat else at(lo_x, v)
                text = show_number(v, code.get('formatCode') if code is not None else 'General')
                self.words(text, x if flat else x - 7, y + 6 + st['size'] * PT * 0.6 if flat else y, st, 'ctr' if flat else 'r')
                v += step
        for ser in series:
            pr, mark = ser.find(f'{C}spPr'), ser.find(f'{C}marker')
            sizes = numbers(ser.find(f'{C}bubbleSize')) if ser.find(f'{C}bubbleSize') is not None else []
            biggest = max((v for v in sizes if v), default=1)
            own = {val(d, f'{C}idx'): d for d in ser.findall(f'{C}dPt')}
            path = [at(a, b) for a, b in zip(xs[id(ser)], ys[id(ser)]) if a is not None and b is not None]
            if etree.QName(kind).localname == 'scatterChart' and stroke(pr)[0] and len(path) > 1:
                self.out.append(f'<path d="M{"L".join(f"{n(a)} {n(b)}" for a, b in path)}" fill="none" {stroke(pr)[0]}/>')
            for i, pt in enumerate(path):
                point = own.get(str(i))
                if sizes:
                    r = math.sqrt(max(0, sizes[i] or 0) / biggest) * min(pw, ph) * 0.125 * float(val(kind, f'{C}bubbleScale', 100)) / 100
                    look = point.find(f'{C}spPr') if point is not None and point.find(f'{C}spPr') is not None else pr
                    self.out.append(f'<circle cx="{n(pt[0])}" cy="{n(pt[1])}" r="{n(r)}" {fill_attr(look)} {stroke(look)[0]}/>')
                else:
                    r = 5
                    self.marker(point.find(f'{C}marker') if point is not None and point.find(f'{C}marker') is not None else mark, pt, pr)
                label = self.label_of(ser, i, ys[id(ser)][i], False, 'r')
                if label:
                    self.beside(label, pt, r)


# ---------------------------------------------------------------- a slide, a deck

def draw_shapes(slide) -> str:
    out = []
    for sh in slide.shapes:
        el = sh._element
        if getattr(sh, 'has_chart', False) and sh.has_chart:
            out.append(Chart(sh.chart._chartSpace, sh.left / EMU, sh.top / EMU, sh.width / EMU, sh.height / EMU).draw())
        elif getattr(sh, 'has_table', False) and sh.has_table:
            out.append(table(next(el.iter(f'{A}tbl')), sh.left / EMU, sh.top / EMU))
        elif el.tag in (f'{P}sp', f'{P}cxnSp'):
            out.append(shape(el))
    return ''.join(out)


def draw(pptx: Path, folder: Path, measure_module) -> list[str]:
    """Writes one SVG per slide into `folder`, and answers their names in order. Pictures that didn't change are left
    alone, so the app only reloads the slides that did."""
    global measure
    measure = measure_module
    deck = Presentation(str(pptx))
    w, h = deck.slide_width / EMU, deck.slide_height / EMU
    folder.mkdir(parents=True, exist_ok=True)
    names = []
    for i, slide in enumerate(deck.slides, start=1):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(w)} {n(h)}" width="{n(w)}" height="{n(h)}" text-rendering="geometricPrecision">'
               f'<rect width="100%" height="100%" fill="#ffffff"/>{draw_shapes(slide)}</svg>')
        name = f'{i:02d}.svg'
        path = folder / name
        if not path.exists() or path.read_text(encoding='utf-8') != svg:
            path.write_text(svg, encoding='utf-8', newline='\n')
        names.append(name)
    for old in folder.glob('*.svg'):
        if old.name not in names:
            old.unlink()
    return names
