"""The last touch on a finished .pptx, after the skill has drawn it: small things its renderer leaves on a slide.

    **bold** marks that a slide type prints as they are     become bold
    a footnote that names the same number again and again    names it once
    a source line that runs off the bottom of the slide      gets smaller, then shorter
    a US map's legend on top of Alaska                       moves to a row under the map
    a map whose "No data" looks like its lightest colour      gets "No data" as white with an outline
    a line without numbers, drawn like a real one            turns grey and dashed
    a waterfall without numbers that says "$?M"              says "?", whatever it measures
    a milestone's name that runs over the next one           is told to the agent, who can shorten it
"""

from __future__ import annotations

import copy
import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
C = '{http://schemas.openxmlformats.org/drawingml/2006/chart}'
LOW = 'Lower confidence ('


def inches(v) -> float:
    return (v or 0) / 914400


def bold(run) -> None:
    """'**Lead:** rest' in one run: a bold run and a plain one."""
    text = run.find(f'{A}t')
    parts = (text.text or '').split('**')
    if len(parts) < 2:
        return
    for k, part in enumerate(parts):
        if not part:
            continue
        new = copy.deepcopy(run)
        new.find(f'{A}t').text = part
        if k % 2 and len(parts) > 2:
            look = new.find(f'{A}rPr')
            if look is None:
                look = new.makeelement(f'{A}rPr', {})
                new.insert(0, look)
            look.set('b', '1')
        run.addprevious(new)
    run.getparent().remove(run)


def once(text: str) -> str:
    """The names after 'Lower confidence (…):', each one time. The last can be cut short with a '…'."""
    lead, _, rest = text.partition('): ')
    kept: list[str] = []
    for name in rest.split('; '):
        if not any(old.startswith(name.rstrip('…')) for old in kept):
            kept.append(name)
    return f'{lead}): ' + '; '.join(kept)


def look_of(shape) -> tuple[str, float]:
    for run in shape._element.iter(f'{A}rPr'):
        face = run.find(f'{A}latin')
        if run.get('sz'):
            return (face.get('typeface') if face is not None else 'Arial'), int(run.get('sz')) / 100
    return 'Arial', 8.0


def fit_source(shape, bottom: float, measure) -> None:
    """Up to two points smaller; then the last names make way for a word on where the rest is."""
    font, size = look_of(shape)
    width, room = inches(shape.width), bottom - inches(shape.top)
    fits = lambda text, pt: measure.lines(text, width, font, pt) * pt * 1.2 / 72 <= room  # noqa: E731
    text = shape.text_frame.text
    if fits(text, size):
        return
    small = next((size - k / 2 for k in range(1, 5) if size - k / 2 >= 6 and fits(text, size - k / 2)), None)
    if small is None:
        small = max(6.0, size - 1)
        names, dropped = text.split('; '), 0
        while len(names) > 1 and not fits('; '.join(names) + f'; {dropped} more in the workbook', small):
            names.pop()
            dropped += 1
        text = '; '.join(names) + (f'; {dropped} more in the workbook' if dropped else '')
    runs = shape.text_frame.paragraphs[0].runs
    runs[0].text = text
    for extra in runs[1:]:
        extra._r.getparent().remove(extra._r)
    runs[0].font.size = Pt(small)


def box(shape) -> tuple[float, float, float, float]:
    x, y = inches(shape.left), inches(shape.top)
    return x, y, x + inches(shape.width), y + inches(shape.height)


def move_legend(slide, measure) -> None:
    shapes = list(slide.shapes)
    land = [s for s in shapes if s._element.find(f'.//{A}custGeom') is not None]
    if len(land) < 45:  # only the map of the states has this many
        return
    rows = []
    for mark, name in zip(shapes, shapes[1:]):
        if abs(inches(mark.width) - 0.24) < 0.01 and abs(inches(mark.height) - 0.16) < 0.01 and name.has_text_frame and name.text_frame.text.strip() and 0.25 < inches(name.left) - inches(mark.left) < 0.4:
            rows.append((mark, name))
    if not rows or not any(b[0] < box(rows[0][0])[0] < b[2] for b in map(box, land)):
        return  # it stands beside the map already
    used = {id(s) for row in rows for s in row} | {id(s) for s in land}
    others = [s for s in shapes if id(s) not in used]
    foot = [box(s)[1] for s in others if s.has_text_frame and re.match(r'(?:1  |Sources?: )', s.text_frame.text)]
    font, size = look_of(rows[0][1])
    widths = [measure.width_pt(name.text_frame.text, font, size) / 72 + 0.12 for _, name in rows]
    y, x = (min(foot) if foot else 6.9) - 0.27, min(box(s)[0] for s in others if s.has_text_frame and s.text_frame.text)
    right = x + sum(w + 0.32 + 0.3 for w in widths)
    if right > 12.7 or any(b[0] < right and b[2] > x and b[1] < y + 0.22 and b[3] > y + 0.02 for b in map(box, others)):
        return
    for (mark, name), w in zip(rows, widths):
        mark.left, mark.top = Inches(x), Inches(y + 0.04)
        name.left, name.top, name.width = Inches(x + 0.32), Inches(y), Inches(w)
        x += w + 0.62


def clear_no_data(slide) -> None:
    """Places without data are drawn in a grey next to the lightest class, so the one state a slide is about can vanish."""
    shapes = list(slide.shapes)
    fill = lambda s: s._element.find(f'{P}spPr/{A}solidFill/{A}srgbClr')
    mark = next((a for a, b in zip(shapes, shapes[1:]) if b.has_text_frame and b.text_frame.text.strip() == 'No data' and fill(a) is not None), None)
    if mark is None:
        return
    grey = fill(mark).get('val')
    for shape in shapes:
        look = fill(shape)
        if look is None or look.get('val') != grey or not (shape is mark or shape._element.find(f'.//{A}custGeom') is not None):
            continue
        look.set('val', 'FFFFFF')
        shape.line.color.rgb = RGBColor(0xC4, 0xCB, 0xD3)
        shape.line.width = Pt(0.5)


def open_lines(space) -> None:
    """Lines whose every label is a "?": grey and dashed, so nobody reads a trend in them."""
    lines = list(space.iter(f'{C}lineChart'))
    if not lines or {t.text for t in space.iter(f'{A}t') if (t.text or '').strip()} != {'?'}:
        return
    for line in (ln for chart in lines for ser in chart.iter(f'{C}ser') for look in ser.findall(f'{C}spPr') for ln in look.iter(f'{A}ln')):
        for old in [x for x in line if x.tag in (f'{A}solidFill', f'{A}prstDash')]:
            line.remove(old)
        fill = line.makeelement(f'{A}solidFill', {})
        fill.append(fill.makeelement(f'{A}srgbClr', {'val': '9AA3AD'}))
        line.insert(0, fill)
        line.insert(1, line.makeelement(f'{A}prstDash', {'val': 'dash'}))


def crossed(slide, measure) -> list[str]:
    """Names of milestones that run over the next one's diamond."""
    marks = [box(s) for s in slide.shapes if (g := s._element.find(f'.//{A}prstGeom')) is not None and g.get('prst') == 'diamond']
    out = []
    for s in slide.shapes if len(marks) > 1 else []:
        if not s.has_text_frame or not s.text_frame.text.strip() or '\n' in s.text_frame.text.strip():
            continue
        font, size = look_of(s)
        x, y, _, below = box(s)
        end = x + measure.width_pt(s.text_frame.text, font, size, True) / 72
        if any(x < m[0] + 0.02 < end and y < (m[1] + m[3]) / 2 < below for m in marks) and any(abs(m[2] - x) < 0.25 and y < (m[1] + m[3]) / 2 < below for m in marks):
            out.append(s.text_frame.text.strip())
    return out


def tidy(path: Path, ids: list[str], measure) -> list[dict]:
    """Changes the file in place, and answers with what only new words can fix."""
    deck, found = Presentation(str(path)), []
    bottom = inches(deck.slide_height) - 0.04
    for slide, sid in zip(deck.slides, ids):
        for run in [r for r in slide._element.iter(f'{A}r') if '**' in (r.findtext(f'{A}t') or '')]:
            bold(run)
        for text in slide._element.iter(f'{A}t'):
            if LOW in (text.text or ''):
                text.text = once(text.text)
        charts = [shape.chart._chartSpace for shape in slide.shapes if getattr(shape, 'has_chart', False) and shape.has_chart]
        for space in charts:
            open_lines(space)
        for text in (t for part in (slide._element, *charts) for t in part.iter(f'{A}t')):
            if '$?M' in (text.text or ''):
                text.text = '?'
        for shape in slide.shapes:
            if shape.has_text_frame and re.match(r'Sources?: ', shape.text_frame.text) and look_of(shape)[1] <= 9:
                fit_source(shape, bottom, measure)
        move_legend(slide, measure)
        clear_no_data(slide)
        found += [{'level': 'fix', 'rule': 'layout', 'slide': sid, 'text': f'the milestone "{name}" runs over the next one: use one or two short words'} for name in crossed(slide, measure)]
    deck.save(str(path))
    return found
