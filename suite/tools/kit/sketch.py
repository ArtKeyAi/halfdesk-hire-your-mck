"""The shape of a slide that has no data yet.

A storyline slide shows the chart it is going to be, with "?" where the numbers come. The storyline names what stands on
it (`shape`: labels and series); what it leaves out is drawn without names. The shapes only go into the pictures and the
.pptx: deck.json keeps the slide as it is, so the build starts clean.
"""
from __future__ import annotations

OPEN = {'placeholder': True}
# Types the skill's storyline slide has no drawing for, each as the nearest one it has.
NEAREST = {'estimate-model': 'data-table', 'bar-table': 'comparison-table', 'dumbbell': 'comparison-table', 'from-to': 'comparison-table', 'calculation-bridge': 'kpi-big-numbers',
           'donut': 'kpi-big-numbers', 'marimekko': 'stacked-100', 'cost-curve': 'column-time-series', 'map': 'bar-ranking', 'landscape': 'framework-pillars',
           'venn': 'framework-pillars', 'org-chart': 'issue-tree', 'initiative-one-pager': 'text-columns', 'statement': 'text-columns'}
CHARTS = {'bar-ranking': 'bar', 'survey-bars': 'survey_bar', 'column-time-series': 'column', 'line-trend': 'line', 'stacked-column': 'stacked_column', 'stacked-100': 'stacked_100',
          'waterfall-bridge': 'waterfall', 'scatter-bubble': 'scatter'}
COLUMNS = {'estimate-model': ['Value', 'Low', 'High'], 'dumbbell': ['Before', 'After'], 'from-to': ['From', 'To'], 'harvey-ball-table': ['Verdict']}


def words(value, most: int) -> list[str]:
    return [' '.join(str(x).split())[:60] for x in value if str(x).strip()][:most] if isinstance(value, list) else []


def blank(n: int) -> list[str]:
    """Names for things nobody has named: different to the chart, invisible to the reader."""
    return ['\u2009' * (i + 1) for i in range(n)]


def body(slide: dict, shape: dict | None = None) -> dict | None:
    """What the slide's exhibit looks like with every number open."""
    asked = slide.get('archetype', '')
    kind = NEAREST.get(asked, asked)
    shape = shape if isinstance(shape, dict) else {}
    labels, series = words(shape.get('labels'), 8), words(shape.get('series'), 8 if kind == 'timeline-roadmap' else 4)
    if kind in CHARTS:
        chart = CHARTS[kind]
        if chart == 'scatter':
            names = labels or blank(6)
            return {'kind': 'chart', 'chart_type': 'scatter', 'categories': names, 'x_label': series[0] if series else ' ', 'y_label': series[1] if len(series) > 1 else ' ',
                    'series': [{'name': name, 'points': [OPEN] * len(names)} for name in ('x', 'y')]}
        names = labels if len(labels) > 1 else blank(6 if chart == 'line' else 5)
        # Without values all lines lie on top of each other, so one stands for them.
        rows = (series or blank(3)) if chart.startswith('stacked') else blank(1)
        return {'kind': 'chart', 'chart_type': chart, 'categories': names, 'sort': 'none', 'series': [{'name': name, 'points': [OPEN] * len(names)} for name in rows]}
    if kind == 'kpi-big-numbers':
        return {'kind': 'kpi', 'items': [{'point': OPEN, 'caption': name} for name in (labels or blank(3))[:4]]}
    if kind in ('comparison-table', 'data-table', 'harvey-ball-table', 'heatmap', 'definition-table'):
        columns = (series or COLUMNS.get(asked) or blank(2))[:3]
        return {'kind': 'table', 'table_type': 'data' if kind == 'data-table' else 'comparison', 'columns': columns,
                'rows': [{'label': name, 'cells': [{'point': OPEN} for _ in columns]} for name in (labels or blank(4))[:8]]}
    if kind == 'multi-chart-panel':
        return {'kind': 'panels', 'panels': [{'header': name, 'body': {'kind': 'chart', 'chart_type': 'bar', 'categories': blank(4), 'sort': 'none', 'series': [{'name': ' ', 'points': [OPEN] * 4}]}}
                                             for name in (labels or blank(2))[:2]]}
    if kind == 'framework-pillars':
        return {'kind': 'framework', 'shape': 'pillars', 'items': [{'header': name, 'detail': []} for name in (labels or blank(3))[:4]]}
    if kind == 'process-flow':
        return {'kind': 'process', 'steps': [{'header': name, 'detail': []} for name in (labels or blank(4))[:4]]}
    if kind in ('text-columns', 'bullet-argument'):
        return {'kind': 'text', 'style': 'columns', 'columns': [{'header': name, 'detail': []} for name in (labels or blank(3))[:3]]}
    if kind == 'numbered-levers':
        return {'kind': 'levers', 'items': [{'code': str(i + 1), 'text': name, 'point': OPEN} for i, name in enumerate((labels or blank(4))[:5])]}
    if kind == 'timeline-roadmap':
        periods = series if len(series) > 1 else blank(4)
        rows = (labels or blank(4))[:6]
        return {'kind': 'timeline', 'periods': periods,
                'rows': [{'label': name, 'bars': [{'start': periods[min(i * len(periods) // len(rows), len(periods) - 1)], 'end': periods[min(i * len(periods) // len(rows) + 1, len(periods) - 1)]}]}
                         for i, name in enumerate(rows)]}
    if kind == 'matrix-2x2':
        spots = [(.75, .78), (.3, .7), (.62, .4), (.25, .25), (.85, .2), (.45, .55)]
        return {'kind': 'matrix', 'x_axis': {'label': series[0] if series else ' '}, 'y_axis': {'label': series[1] if len(series) > 1 else ' '},
                'items': [{'label': name, 'x': x, 'y': y} for name, (x, y) in zip((labels or blank(4))[:6], spots)]}
    if kind == 'issue-tree':
        return {'kind': 'tree', 'root': {'label': series[0] if series else ' ', 'point': OPEN, 'children': [{'label': name, 'point': OPEN} for name in (labels or blank(3))[:5]]}}
    if kind == 'case-example':
        return {'kind': 'case', 'situation': [], 'approach': [], 'impact': [{'point': OPEN, 'caption': name} for name in (labels or blank(2))[:2]]}
    if kind == 'quote-interview':
        return {'kind': 'text', 'style': 'quotes', 'quotes': [{'placeholder': True, 'text': 'What has to be asked', 'speaker': name} for name in (labels or ['Customer', 'Customer', 'Customer'])[:4]]}
    return None


def shaped(spec: dict, shapes: dict | None) -> dict:
    """The deck with a shape on every slide that has no body yet. A copy: the deck itself stays as it is."""
    slides = []
    for slide in spec['slides']:
        if slide.get('role', 'content') in ('content', 'backup') and slide.get('status') == 'ghost' and not slide.get('body'):
            made = body(slide, (shapes or {}).get(slide['id']))
            slide = {**slide, 'body': made} if made else slide
        slides.append(slide)
    return {**spec, 'slides': slides}
