"""The storyline spec (deck.json): takes changes in by id, writes the short forms out in full, and fills in what follows
from the rest, so an agent only writes what it has decided."""

from __future__ import annotations

import datetime
import json
import re

THEMES = ('navy', 'crimson', 'forest', 'mono', 'vivid', 'slate', 'terracotta')
BY_ID = ('slides', 'data_points', 'sources', 'inputs')
WHOLE = ('sections', 'issue_tree', 'mode')
MERGED = ('meta', 'storyline', 'problem', 'decision_audit', 'compile')
TOP = {*BY_ID, *WHOLE, *MERGED, 'spec_version', 'qa', 'remove', 'order', 'summary'}
SHOWN = ('lead_message', 'layout', 'body', 'callout', 'basis', 'basis_line', 'so_what', 'footnotes', 'unit_line')
STICKER = 'ILLUSTRATIVE — DATA NEEDED'
MODES = {'full': 'deck_detailed', 'deep': 'deck_deep', 'storyline': 'deck_flow', 'slide': 'single_slide', 'compile': 'deck_detailed'}


# What a slide type compares, for the checks. Anything else is a structure.
COMPARES = {
    'item': ('bar-ranking', 'kpi-big-numbers', 'comparison-table', 'harvey-ball-table', 'heatmap', 'data-table', 'bar-table', 'dumbbell', 'map', 'cost-curve', 'landscape', 'definition-table'),
    'component': ('waterfall-bridge', 'stacked-100', 'marimekko', 'donut', 'calculation-bridge', 'estimate-model'), 'time-series': ('line-trend', 'column-time-series', 'stacked-column'),
    'frequency': ('survey-bars',), 'correlation': ('scatter-bubble',), 'argument': ('multi-chart-panel', 'bullet-argument', 'text-columns', 'case-example', 'quote-interview', 'statement'),
}
COMPARE_OF = {name: kind for kind, names in COMPARES.items() for name in names}
BY_KIND = {'chart': 'bar-ranking', 'kpi': 'kpi-big-numbers', 'panels': 'multi-chart-panel', 'table': 'data-table', 'framework': 'framework-pillars', 'process': 'process-flow', 'timeline': 'timeline-roadmap',
           'matrix': 'matrix-2x2', 'tree': 'issue-tree', 'text': 'text-columns', 'levers': 'numbered-levers', 'case': 'case-example', 'equation': 'calculation-bridge', 'model': 'estimate-model',
           'bartable': 'bar-table', 'dumbbell': 'dumbbell', 'cost_curve': 'cost-curve', 'org': 'org-chart', 'initiative': 'initiative-one-pager', 'map': 'map', 'marimekko': 'marimekko', 'donut': 'donut',
           'landscape': 'landscape', 'from_to': 'from-to', 'venn': 'venn'}
BY_CHART = {'line': 'line-trend', 'column': 'column-time-series', 'stacked_column': 'stacked-column', 'stacked_area': 'stacked-column', 'stacked_100': 'stacked-100', 'waterfall': 'waterfall-bridge', 'scatter': 'scatter-bubble'}


# A key that only one kind of body has.
PLAINLY = {'chart_type': 'chart', 'panels': 'panels', 'terms': 'equation', 'drivers': 'model', 'periods': 'timeline', 'quadrant_labels': 'matrix', 'root': 'tree', 'table_type': 'table', 'steps': 'process',
           'situation': 'case', 'sets': 'venn', 'geo': 'map', 'nodes': 'org', 'segments': 'landscape', 'from_label': 'from_to', 'names': 'dumbbell', 'roof': 'framework', 'style': 'text'}


class BadChanges(Exception):
    pass


def read_changes(text: str) -> dict:
    """The changes an agent sends, as JSON. A mistake is answered with the place it is at."""
    text = (text or '').strip()
    fenced = re.fullmatch(r'```(?:json)?\s*(.*?)\s*```', text, re.S)
    text = fenced.group(1) if fenced else text
    if not text:
        return {}
    try:
        got = json.loads(text)
    except json.JSONDecodeError as e:
        near = text[max(0, e.pos - 60):e.pos] + '⟨here⟩' + text[e.pos:e.pos + 40]
        raise BadChanges(f'The changes are not valid JSON: {e.msg} at character {e.pos}: {near}. Nothing was changed; send them again.') from None
    if not isinstance(got, dict):
        raise BadChanges('The changes must be one JSON object, such as {"slides": [...], "data_points": [...]}. Nothing was changed.')
    unknown = [k for k in got if k not in TOP]
    if unknown:
        raise BadChanges(f'Unknown key {", ".join(unknown)}. The changes take: {", ".join(sorted(TOP - {"spec_version", "qa"}))}. Nothing was changed.')
    return got


def long_form(o, key=None):
    """"@d1" is {"data_ref": "d1"}, and "? what is needed" a placeholder, anywhere a value stands."""
    if isinstance(o, dict):
        return {k: (v if k in ('excerpt', 'text', 'url', 'content', 'data_ref') and isinstance(v, str) else long_form(v, k)) for k, v in o.items()}
    if isinstance(o, list):
        return [long_form(v, key) for v in o]
    if isinstance(o, str):
        ref = re.fullmatch(r'@([A-Za-z0-9][A-Za-z0-9._-]{0,15})', o)
        if ref:
            return {'data_ref': ref.group(1)}
        if re.match(r'\?\s+\S', o):
            return {'placeholder': True, 'label': o[1:].strip()}
    return o


def short_form(o):
    if isinstance(o, dict):
        if set(o) == {'data_ref'}:
            return '@' + o['data_ref']
        return {k: short_form(v) for k, v in o.items()}
    return [short_form(v) for v in o] if isinstance(o, list) else o


COLUMNS = ('id', 'label', 'value', 'period', 'excerpt')


def ungroup(rows: list) -> list:
    """Many numbers from one place, written once: {"source_id": "s1", "unit": "%", "rows": [["a1", "label", 0.17, "2024", "excerpt"], ...]}."""
    out = []
    for row in rows or []:
        if not isinstance(row, dict) or not isinstance(row.get('rows'), list):
            out.append(row)
            continue
        shared = {k: v for k, v in row.items() if k not in ('rows', 'columns', 'id')}
        columns = row.get('columns') or COLUMNS
        for line in row['rows']:
            cells = line if isinstance(line, dict) else dict(zip(columns, line)) if isinstance(line, list) else {}
            out.append({**shared, **{k: v for k, v in cells.items() if v not in (None, '')}})
    return out


def forget(o, gone: set) -> None:
    """Takes removed slides out of every list of slides (the audit's, a correction's)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ('slide_ids', 'affects') and isinstance(v, list):
                o[k] = [i for i in v if i not in gone]
            else:
                forget(v, gone)
    elif isinstance(o, list):
        for v in o:
            forget(v, gone)


def without(changes: dict, places: list[str], spec: dict) -> dict | None:
    """The changes less the entries that have the wrong shape (their places in the filled spec), or None when that leaves nothing."""
    rest = {**changes, 'data_points': ungroup(changes.get('data_points') or [])}
    for place in places:
        top, _, below = place.partition('/')
        if top in BY_ID and below.split('/')[0].isdigit():
            bad = spec[top][int(below.split('/')[0])].get('id')
            rest[top] = [row for row in rest.get(top) or [] if str((row or {}).get('id')) != str(bad)]
        else:
            rest.pop(top, None)
    rest = {k: v for k, v in rest.items() if v}
    return rest if rest and rest != changes else None


def drop_empty(o: dict) -> dict:
    return {k: v for k, v in o.items() if v is not None}


def refs(o) -> list[str]:
    if isinstance(o, dict):
        return ([o['data_ref']] if isinstance(o.get('data_ref'), str) else []) + [r for v in o.values() for r in refs(v)]
    return [r for v in o for r in refs(v)] if isinstance(o, list) else []


def gaps(o) -> list[str]:
    if isinstance(o, dict):
        return ([str(o.get('label') or o.get('header') or '')] if o.get('placeholder') is True else []) + [g for v in o.values() for g in gaps(v)]
    return [g for v in o for g in gaps(v)] if isinstance(o, list) else []


def shown(slide: dict) -> dict:
    return {k: slide[k] for k in SHOWN if k in slide}


def merge(spec: dict, changes: dict) -> dict:
    """Changes by id: a slide, a number or a source with a known id is updated key by key (null removes a key)."""
    out = json.loads(json.dumps(spec))
    changes = long_form(changes)
    for key in MERGED:
        if isinstance(changes.get(key), dict):
            out[key] = drop_empty({**out.get(key, {}), **changes[key]})
    for key in WHOLE:
        if key in changes:
            out[key] = changes[key]
    for key in BY_ID:
        if key not in changes:
            continue
        rows = {row['id']: row for row in out.get(key, [])}
        for row in ungroup(changes[key]) if key == 'data_points' else changes[key] or []:
            if not isinstance(row, dict) or not row.get('id'):
                raise BadChanges(f'Every entry of "{key}" needs an "id". Nothing was changed.')
            row = {**row, 'id': str(row['id'])}
            old = rows.get(row['id'], {})
            if key == 'slides':
                if isinstance(row.get('lead_message'), str):
                    row['lead_message'] = {'text': row['lead_message']}
                if 'title' in row:
                    row['lead_message'] = {**(row.get('lead_message') or {}), 'text': row.pop('title')}
                if isinstance(row.get('lead_message'), dict) and old.get('lead_message') and row['lead_message'].get('text') not in (None, old['lead_message'].get('text')):
                    old = {**old, 'lead_message': {k: v for k, v in old['lead_message'].items() if k in ('highlights', 'clauses')}}
                if isinstance(row.get('lead_message'), dict):
                    row['lead_message'] = drop_empty({**(old.get('lead_message') or {}), **row['lead_message']})
                # What a ghost slide has to prove is no closing line of the finished one.
                if old.get('status') == 'ghost' and 'body' in row and 'so_what' not in row:
                    old = {k: v for k, v in old.items() if k != 'so_what'}
            if key == 'data_points' and 'value' in row and row['value'] != old.get('value'):
                old = {k: v for k, v in old.items() if k != 'verified'}
            if key == 'data_points' and 'excerpt' in row and row['excerpt'] != old.get('excerpt'):
                old = {k: v for k, v in old.items() if k != 'verified'}
            rows[row['id']] = drop_empty({**old, **row})
        out[key] = list(rows.values())
    lines = {item['id']: item for item in out.get('storyline', {}).get('exec_summary', []) if isinstance(item, dict) and item.get('id')}
    for row in changes.get('summary') or []:  # one line of the summary, the others stay
        if not isinstance(row, dict) or str(row.get('id')) not in lines:
            raise BadChanges(f'"summary" changes lines by id, and the ids are {", ".join(lines) or "none yet"}. Nothing was changed.')
        lines[str(row['id'])].update({k: v for k, v in row.items() if k != 'id'})
    gone = {str(i) for i in changes.get('remove') or []}
    if gone:
        for key in ('decision_audit', 'compile'):
            forget(out.get(key), gone)
        for key in BY_ID:
            out[key] = [row for row in out.get(key, []) if row['id'] not in gone]
    if changes.get('order'):
        place = {str(i): n for n, i in enumerate(changes['order'])}
        out['slides'] = sorted(out.get('slides', []), key=lambda s: place.get(s['id'], len(place)))
    return out


# ---------------------------------------------------------------- filling in

def title_numbers(title: str) -> list[tuple[str, float, str, float]]:
    """[(as written, value, kind, half of its last digit)]: "$40M" is 40 of "$M", "17%" is 0.17 of "%"."""
    out = []
    for m in re.finditer(r'(?<![\w.])([$€£]?)(\d[\d,]*(?:\.\d+)?)(?:\s?(%|pp\b|percentage points?|x\b|times\b|K\b|M\b|B\b|k\b|million\b|billion\b))?', title):
        sign, digits, unit = m.group(1), m.group(2), m.group(3) or ''
        plain = digits.replace(',', '')
        if not sign and not unit and re.fullmatch(r'(?:19|20)\d\d', plain):
            continue
        value, half = float(plain), 0.5 * 10 ** -(len(plain.split('.')[1]) if '.' in plain else 0)
        kind = {'percentage point': 'pp', 'percentage points': 'pp', 'times': 'x', 'million': 'M', 'billion': 'B', 'k': 'K'}.get(unit, unit)
        if kind == '%':
            value, half = value / 100, half / 100
        out.append((m.group(0).strip(), value, sign + kind if kind != '%' else '%', half))
    return out


def declare_numbers(slide: dict, points: dict) -> None:
    """A-01: ties each number of the title to the number on the slide it is, when there is exactly that one."""
    lead = slide.get('lead_message') or {}
    known = {num.get('text') for num in lead.get('numbers', [])}
    here = list(dict.fromkeys(refs({k: slide.get(k) for k in ('body', 'layout', 'callout', 'basis')})))
    found = []
    for text, value, kind, half in title_numbers(lead.get('text', '')):
        if any(text == k or text in str(k) for k in known if k):
            continue
        for ref in here:
            d = points.get(ref, {})
            unit = str(d.get('unit', ''))
            fits = unit == kind or (kind in ('', '$') and unit not in ('%', 'x', 'pp')) or (kind == 'x' and unit in ('x', 'times'))
            if fits and isinstance(d.get('value'), (int, float)) and abs(abs(d['value']) - value) <= half * 1.02:
                found.append({'text': text, 'data_ref': ref})
                break
    if found:
        lead['numbers'] = [*lead.get('numbers', []), *found]


def highlights(body) -> list[str]:
    if not isinstance(body, dict):
        return []
    mine = body.get('highlight')
    names = [mine] if isinstance(mine, str) else list(mine or []) if body.get('kind') == 'chart' else []
    for panel in body.get('panels', []) or []:
        names += highlights(panel.get('body'))
    return list(dict.fromkeys(names))


SCALES = {1: 'k', 2: 'M', 3: 'B'}


def charts(o, line: str = '') -> list[tuple[dict, str]]:
    """Every chart in a slide, each with the unit line that stands above it."""
    if isinstance(o, list):
        return [hit for v in o for hit in charts(v, line)]
    if not isinstance(o, dict):
        return []
    line = o.get('unit_line') or line
    return ([(o, line)] if o.get('series') and o.get('chart_type') else []) + [hit for v in o.values() for hit in charts(v, line)]


def rescale(slide: dict, points: dict) -> list[dict]:
    """Excel shortens a number whose format ends in commas ("0.0,," is millions). The skill writes its labels as text and
    doesn't, so such a chart shows calculated numbers instead: 13,063,322 becomes 13.1M, with the formula. Answers with them."""
    made = []
    for chart, _ in charts(shown(slide)):
        hit = re.fullmatch(r'([^"]*?)(,{1,3})(?:"[^"]*")?', str(chart.get('value_format') or ''))
        if not hit:
            continue
        factor, word = 1000 ** len(hit.group(2)), SCALES[len(hit.group(2))]
        for one in [p for row in chart['series'] if isinstance(row, dict) for p in row.get('points') or [] if isinstance(p, dict)]:
            old = points.get(one.get('data_ref'))
            if not old or not isinstance(old.get('value'), (int, float)):
                continue
            unit, name = str(old.get('unit') or ''), f'{old["id"]}_{word.lower()}'
            if name not in points:
                points[name] = drop_empty({
                    'id': name, 'label': old.get('label', ''), 'period': old.get('period'), 'value': float(f'{old["value"] / factor:.10g}'),
                    'value_high': float(f'{old["value_high"] / factor:.10g}') if isinstance(old.get('value_high'), (int, float)) else None,
                    'unit': f'{unit[0]}{word}' if unit in ('$', '€', '£') else f'{word} {unit}'.strip(), 'calc': f'{old["id"]} / {factor}', 'derived_from': [old['id']], 'formula': f'{old["value"]:,} ÷ {factor:,}'})
                made.append(points[name])
            one['data_ref'] = name
        chart['value_format'] = hit.group(1)
    return made


def off_scale(spec: dict) -> list[dict]:
    """Charts whose unit line says millions while the labels show whole numbers."""
    points = {d['id']: d for d in spec.get('data_points', [])}
    found = []
    for s in spec.get('slides', []):
        for chart, line in charts(shown(s)):
            said = re.search(r'\b(thousand|million|billion)s?\b', line or '', re.I)
            big = [d['value'] for d in map(points.get, refs(chart['series'])) if d and isinstance(d.get('value'), (int, float)) and abs(d['value']) >= 1e5]
            if said and big:
                word = said.group(1).lower()
                found.append({'level': 'fix', 'rule': 'scale', 'slide': s['id'], 'text': f'the unit line says {word}s, but the chart shows {big[0]:,}. End the chart\'s value_format in "{ {"thousand": ",", "million": ",,", "billion": ",,,"}[word] }" (such as "0.0,,") and the numbers are divided for you, with their sources kept'})
    return found


def fill(spec: dict, brief: dict, settings: dict) -> dict:
    """Everything that follows from the rest: modes, cover, summary and end pages, order, statuses, ids that point back."""
    spec['spec_version'] = '0.1'
    kind = brief.get('kind', 'full')
    today = datetime.date.today().isoformat()
    meta = spec.setdefault('meta', {})
    meta.setdefault('title', brief.get('name') or 'Untitled deck')
    meta.setdefault('language', 'en-US')
    meta.setdefault('date', today)
    if brief.get('audience'):
        meta.setdefault('audience', brief['audience'])
    company = brief.get('company') or settings.get('company')
    if company:
        meta.setdefault('company_name', company)
    if settings.get('footer'):
        meta.setdefault('confidentiality', settings['footer'])
    if meta.get('theme') not in THEMES:
        meta['theme'] = brief.get('theme') if brief.get('theme') in THEMES else 'navy'
    story = spec.setdefault('storyline', {})
    story.setdefault('governing_thought', meta['title'])
    if not story.get('exec_summary') and kind == 'slide':  # one slide has no summary page, but the spec wants its message as a line
        story['exec_summary'] = [{'id': '1', 'text': story['governing_thought']}]
        for sec in spec.get('sections', []):
            sec['exec_item_id'] = '1'
    summary = story.setdefault('exec_summary', [])
    for i, item in enumerate(summary, start=1):
        if isinstance(item, str):
            item = summary[i - 1] = {'text': item}
        item['id'] = str(item.get('id') or i)
        item['sub_points'] = [{'text': sub} if isinstance(sub, str) else sub for sub in item.get('sub_points') or []]
    if summary and not spec.get('sections'):
        spec['sections'] = [{'id': item['id'], 'title': item['text'], 'exec_item_id': item['id']} for item in summary]
    sections = spec.get('sections', [])
    for i, sec in enumerate(sections, start=1):
        sec['id'] = str(sec.get('id') or i)
        sec.setdefault('exec_item_id', sec['id'])
        sec.setdefault('title', next((item['text'] for item in summary if item['id'] == sec['exec_item_id']), sec['id']))

    points = {d['id']: d for d in spec.get('data_points', [])}
    by_sub = {str(sub.get('slide_id')): item['id'] for item in summary for sub in item['sub_points']}
    for s in spec.setdefault('slides', []):
        s.setdefault('role', 'content')
        if s['role'] not in ('content', 'backup'):
            s['status'] = 'filled'
            continue
        body = s.get('body') if isinstance(s.get('body'), dict) else {}
        side = s.get('layout')
        if isinstance(side, dict):  # what a layout or a panel plainly is
            if isinstance(side.get('sidebar'), dict):
                side.setdefault('variant', 'takeaway_sidebar')
                side['sidebar'].setdefault('kind', next((k for k in ('big_number', 'reasons') if side['sidebar'].get(k)), 'bullets'))
            elif not side.get('variant'):
                s.pop('layout')
        for part in [body, *[panel.get('body') for panel in body.get('panels') or [] if isinstance(panel, dict)]]:
            if isinstance(part, dict) and part and 'kind' not in part:
                hint = next((k for k in PLAINLY if k in part), None)
                if hint:
                    part['kind'] = PLAINLY[hint]
        s.setdefault('archetype', BY_CHART.get(body.get('chart_type')) or BY_KIND.get(body.get('kind'), 'bullet-argument'))
        s.setdefault('message_type', COMPARE_OF.get(s['archetype'], 'structure'))
        s.setdefault('lead_message', {'text': s['id']})
        if not s.get('section_id') and sections:
            item = by_sub.get(s['id'])
            s['section_id'] = next((sec['id'] for sec in sections if sec['exec_item_id'] == item), sections[-1]['id'])
        if s['role'] == 'backup' and not s.get('backup_of') and not s.get('tree_node'):
            s['backup_of'] = next((x['id'] for x in spec['slides'] if x.get('role', 'content') == 'content' and x.get('section_id') == s.get('section_id')), s['id'])
        for i, need in enumerate(s.get('data_requirements') or []):
            if isinstance(need, str):
                need = s['data_requirements'][i] = {'description': need}
            need.setdefault('id', f'r{s["id"]}-{i + 1}'[:16])
            need.setdefault('status', 'needed')
        spec.setdefault('data_points', []).extend(rescale(s, points))
        missing, has = gaps(shown(s)), bool(refs({k: s.get(k) for k in ('body', 'layout')}))
        if s.get('body') and not missing:
            s['status'] = 'filled'
            s.pop('data_requirements', None)
        else:
            s['status'] = 'drafted' if s.get('body') and has else 'ghost'
        if s['status'] == 'drafted':
            s.setdefault('sticker', STICKER)
        elif s.get('sticker') == STICKER:
            s.pop('sticker')
        lead = s.get('lead_message')
        if isinstance(lead, dict) and s.get('body') and s['status'] != 'ghost':
            declare_numbers(s, points)
            if 'highlights' not in lead and highlights(s['body']):
                lead['highlights'] = highlights(s['body'])

    slides = spec['slides']
    single = kind == 'slide'
    has = {s['role'] for s in slides}
    if not single:
        for role, sid in (('cover', 'c'), ('exec_summary', 'es'), ('end_page', 'end')):
            if role not in has and (role != 'end_page' or story.get('next_steps')) and (role != 'exec_summary' or summary):
                slides.append({'id': sid, 'role': role, 'status': 'filled'})
        content = [s for s in slides if s['role'] == 'content']
        if len(content) >= 10 and not has & {'section_divider', 'agenda_tracker'}:
            slides += [{'id': f'd{sec["id"]}'[:16], 'role': 'section_divider', 'section_id': sec['id'], 'status': 'filled'} for sec in sections if not sec.get('parent_id')]
        if any(s['role'] == 'backup' for s in slides) and 'appendix_divider' not in has:
            slides.append({'id': 'app', 'role': 'appendix_divider', 'status': 'filled'})
        rank = {sec['id']: i for i, sec in enumerate(sections)}
        first = {'cover': 0, 'problem_statement': 1, 'exec_summary': 2, 'appendix_divider': 5, 'backup': 6, 'end_page': 4}
        opens = {'section_divider': 0, 'agenda_tracker': 0}
        end_last = kind != 'deep'

        def place(s):
            group = first.get(s['role'], 3)
            if s['role'] == 'agenda_tracker' and not s.get('section_id'):
                group = 2.5
            if s['role'] == 'end_page' and end_last and any(x['role'] == 'backup' for x in slides):
                group = 4
            return group, rank.get(s.get('section_id'), 99) if group == 3 else 0, opens.get(s['role'], 1)
        slides.sort(key=place)
    for item in summary:
        mine = [s['id'] for s in slides if s['role'] == 'content' and any(sec['id'] == s.get('section_id') and sec['exec_item_id'] == item['id'] for sec in sections)]
        item['supports'] = mine
        for sub in item['sub_points']:
            if str(sub.get('slide_id')) not in {s['id'] for s in slides}:
                sub.pop('slide_id', None)

    # Numbers: the first slide that shows each one, and today as the day a page was opened.
    first_on: dict[str, str] = {}
    for s in slides:
        for ref in refs(shown(s)):
            first_on.setdefault(ref, s['id'])
    for _ in range(4):  # a number only used to work out another belongs where that one is
        for d in points.values():
            if d['id'] in first_on:
                for ref in d.get('derived_from', []) or []:
                    first_on.setdefault(ref, first_on[d['id']])
    fallback = next((s['id'] for s in slides if s['role'] == 'content'), slides[0]['id'] if slides else '1')
    known = {s['id'] for s in slides}
    for d in points.values():
        if d['id'] in first_on:
            d['slide_id'] = first_on[d['id']]
        elif d.get('slide_id') not in known:
            d['slide_id'] = fallback
        d.setdefault('unit', '')
    sources = spec.setdefault('sources', [])
    if any(d.get('calc') and not d.get('source_id') for d in points.values()) or any(d.get('source_id') == 'calc' for d in points.values()):
        if not any(s['id'] == 'calc' for s in sources):
            sources.append({'id': 'calc', 'kind': 'derived', 'name': 'Team analysis'})
        for d in points.values():
            if d.get('calc') and not d.get('source_id'):
                d['source_id'] = 'calc'
    for d in points.values():
        if d.get('calc') and not d.get('derived_from'):
            d['derived_from'] = [i for i in sorted(points, key=len, reverse=True) if i != d['id'] and re.search(rf'(?<![\w.]){re.escape(i)}(?![\w-])', d['calc'])]
        if d.get('calc') and not d.get('formula'):
            names = [points[i]['label'] for i in d['derived_from']]
            called = {i: points[i]['label'] + (f', {points[i]["period"]}' if names.count(points[i]['label']) > 1 and points[i].get('period') else '') for i in d['derived_from']}
            text = re.sub('|'.join(rf'(?<![\w.]){re.escape(i)}(?![\w-])' for i in sorted(called, key=len, reverse=True)) or r'(?!)', lambda hit: called[hit.group()], d['calc'])
            d['formula'] = text.replace('*', '×').replace(' / ', ' ÷ ').replace(' - ', ' − ')
    for s in sources:
        s.setdefault('kind', 'web' if s.get('url') else 'user_provided')
        if s['kind'] == 'web':
            s.setdefault('accessed', today)

    ghosts = [s for s in slides if s['role'] == 'content' and s['status'] == 'ghost']
    built = [s for s in slides if s['role'] == 'content' and s['status'] != 'ghost']
    mode = MODES.get(kind, 'deck_detailed')
    spec['mode'] = 'deck_flow' if mode == 'deck_detailed' and ghosts and not built else mode
    order = ['spec_version', 'mode', 'meta', 'inputs', 'compile', 'problem', 'issue_tree', 'storyline', 'decision_audit', 'sections', 'slides', 'data_points', 'sources']
    return {k: spec[k] for k in order if k in spec}
