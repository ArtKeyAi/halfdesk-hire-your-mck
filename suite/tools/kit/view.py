"""view.json: a deck as the app's pages show it. Everything in it comes from the spec, the checks and the finished files."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from . import spec as S

KINDS = {
    'bar-ranking': 'Ranking', 'column-time-series': 'Columns over time', 'line-trend': 'Trend line', 'stacked-column': 'Stacked columns', 'stacked-100': 'Share of total',
    'waterfall-bridge': 'Waterfall', 'kpi-big-numbers': 'Big numbers', 'multi-chart-panel': 'Side by side', 'comparison-table': 'Comparison', 'harvey-ball-table': 'Harvey balls',
    'framework-pillars': 'Pillars', 'process-flow': 'Process', 'timeline-roadmap': 'Roadmap', 'matrix-2x2': '2 x 2 matrix', 'issue-tree': 'Issue tree', 'bullet-argument': 'Argument',
    'text-columns': 'Text columns', 'numbered-levers': 'Numbered moves', 'case-example': 'Case example', 'scatter-bubble': 'Scatter', 'heatmap': 'Heatmap', 'survey-bars': 'Survey',
    'cost-curve': 'Cost curve', 'data-table': 'Table', 'bar-table': 'Bar table', 'dumbbell': 'Before and after', 'map': 'Map', 'org-chart': 'Org chart', 'initiative-one-pager': 'Initiative',
    'definition-table': 'Definitions', 'quote-interview': 'Quotes', 'statement': 'Statement', 'calculation-bridge': 'Calculation', 'estimate-model': 'Estimate model',
    'marimekko': 'Marimekko', 'donut': 'Donut', 'landscape': 'Landscape', 'from-to': 'From, to', 'venn': 'Venn',
}
ROLES = {'cover': 'Cover', 'exec_summary': 'Executive summary', 'end_page': 'Next steps', 'agenda_tracker': 'Agenda', 'section_divider': 'Section', 'appendix_divider': 'Appendix', 'problem_statement': 'Key questions'}


def _plain(text: str) -> str:
    return re.sub(r'\*\*', '', text or '')


def _title(slide: dict, spec: dict) -> str:
    lead = (slide.get('lead_message') or {}).get('text')
    if lead:
        return lead
    if slide['role'] == 'cover':
        return spec['meta']['title']
    if slide['role'] == 'section_divider':
        return next((sec['title'] for sec in spec.get('sections', []) if sec['id'] == slide.get('section_id')), 'Section')
    return ROLES.get(slide['role'], slide['id'])


def tidy(problem: str) -> str:
    """A check's words without its codes, for people."""
    return re.sub(r'\s*\((?:[A-Z]{1,2}-\d+[a-z]?(?:, )?)+\)', '', problem).strip()


def make(spec: dict, *, R, grade, pictures: list[str], problems: list[dict], brief: dict, state: dict, files: dict) -> dict:
    model = R.Spec(spec)
    key = grade.key_refs(spec)
    slides_in = spec.get('slides', [])
    page_of = {s['id']: i for i, s in enumerate(slides_in, start=1)}
    sources = {s['id']: s for s in spec.get('sources', [])}
    pages: dict[str, list[int]] = {}
    for i, s in enumerate(slides_in, start=1):
        for ref in dict.fromkeys(S.refs(S.shown(s))):
            pages.setdefault(ref, []).append(i)

    numbers = []
    for d in spec.get('data_points', []):
        src = sources.get(d.get('source_id'), {})
        letter, why = grade.grade(model, d['id'], key)
        kind = 'estimate' if d.get('estimate') else {'web': 'web', 'user_provided': 'yours', 'derived': 'calculated'}.get(src.get('kind'), 'yours')
        numbers.append(S.drop_empty({
            'id': d['id'], 'label': d.get('label', ''), 'text': R.dp_fmt(model, {'data_ref': d['id']}) + (f' {d["unit"]}' if re.fullmatch(r'[A-Za-z][\w /-]*', str(d.get('unit', ''))) and d['unit'] not in ('x', 'pp', 'k', 'K', 'M', 'B', 'bn') else ''),
            'period': d.get('period'), 'kind': kind, 'grade': letter, 'why': why, 'pages': pages.get(d['id'], []), 'key': d['id'] in key,
            'source': src.get('name'), 'publisher': src.get('publisher'), 'url': src.get('url') if str(src.get('url', '')).startswith(('http://', 'https://')) else None,
            'site': urlsplit(src['url']).netloc.removeprefix('www.') if src.get('url') else None, 'published': src.get('published'),
            'excerpt': d.get('excerpt'), 'locator': d.get('locator'), 'formula': d.get('formula'), 'assumptions': d.get('assumptions'),
            'checked': (d.get('verified') or {}).get('result'),
        }))

    slides, gaps = [], []
    for i, s in enumerate(slides_in, start=1):
        missing = list(dict.fromkeys(S.gaps(S.shown(s))))
        needs = s.get('data_requirements') or []
        if s['role'] in ('content', 'backup') and s['status'] != 'filled':
            asks = [S.drop_empty({'what': need['description'], 'where': need.get('candidate_sources'), 'chart': need.get('recommended_exhibit')}) for need in needs] or [{'what': label or 'A number'} for label in missing]
            gaps += [{'page': i, 'slide': s['id'], **ask} for ask in asks]
        slides.append(S.drop_empty({
            'page': i, 'id': s['id'], 'role': s['role'], 'title': _title(s, spec), 'name': KINDS.get(s.get('archetype'), ROLES.get(s['role'], 'Slide')), 'status': s['status'],
            'section': s.get('section_id'), 'picture': f'preview/{pictures[i - 1]}' if i <= len(pictures) else None, 'gaps': len(missing) or (len(needs) if s['status'] == 'ghost' else 0),
            'numbers': [ref for ref in dict.fromkeys(S.refs(S.shown(s)))], 'proves': s.get('so_what') if s['status'] == 'ghost' else None,
            'notes': [tidy(p['text']) for p in problems if p.get('slide') == s['id']] or None,
        }))

    content = [s for s in slides_in if s['role'] == 'content']
    ghosts = [s for s in content if s['status'] == 'ghost']
    wants_story = brief.get('kind') == 'storyline'
    stage = 'empty' if not content else 'ready' if not ghosts or wants_story else 'storyline' if len(ghosts) == len(content) else 'part'
    story = spec.get('storyline', {})
    on_slides = [x for x in numbers if x['pages']]
    return {
        'title': spec['meta']['title'], 'subtitle': spec['meta'].get('subtitle', ''), 'kind': brief.get('kind', 'full'), 'stage': stage, 'finished': bool(state.get('finished')),
        'theme': spec['meta'].get('theme', 'navy'), 'audience': spec['meta'].get('audience', ''), 'date': spec['meta'].get('date', ''),
        'thought': story.get('governing_thought', ''),
        'summary': [{'id': item['id'], 'text': item['text'], 'points': [p.get('text', '') if isinstance(p, dict) else str(p) for p in item.get('sub_points', []) or []],
                     'slides': item.get('supports', [])} for item in story.get('exec_summary', [])],
        'next': story.get('next_steps', []),
        'sections': [{'id': sec['id'], 'title': sec.get('tracker_label') or sec['title'], 'item': sec['exec_item_id']} for sec in spec.get('sections', [])],
        'slides': slides, 'numbers': numbers, 'gaps': gaps,
        'counts': {'slides': len(slides), 'content': len(content), 'numbers': len(on_slides), 'sourced': sum(1 for x in on_slides if x['kind'] in ('web', 'yours')),
                   'calculated': sum(1 for x in on_slides if x['kind'] == 'calculated'), 'estimates': sum(1 for x in on_slides if x['kind'] == 'estimate'), 'gaps': len(gaps),
                   'sources': len({x['source'] for x in numbers if x['kind'] in ('web', 'yours') and x.get('source')}),
                   'checked': sum(1 for x in on_slides if x.get('checked') == 'match'), 'web': sum(1 for x in on_slides if x['kind'] == 'web')},
        'audit': audit(spec.get('decision_audit')),
        'problems': [tidy(p['text']) for p in problems if p['level'] == 'fix'],
        'files': files, 'pages': page_of, 'built': state.get('built'), 'undo': state.get('undo'),
    }


def audit(a: dict | None) -> dict | None:
    """The decision audit in a few lines: what the answer hangs on, the other option, and when to stop."""
    if not a:
        return None
    fail, cases = a.get('failure_threshold') or {}, a.get('cases') or {}
    return {
        'breaks': S.drop_empty({'driver': fail.get('driver'), 'threshold': fail.get('threshold')}),
        'other': [{'option': x.get('option', ''), 'verdict': x.get('verdict', ''), 'why': x.get('why', '')} for x in a.get('alternatives', [])],
        'base': cases.get('base', ''), 'stress': cases.get('stress', ''), 'holds': cases.get('holds_in_stress'),
        'gates': [{'metric': g.get('metric', ''), 'threshold': g.get('threshold', ''), 'when': g.get('when', ''), 'response': g.get('response', '')} for g in a.get('gates', [])],
    }
