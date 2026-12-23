"""Builds samples/cobalt-ledger from the skill's own example (MIT), with the suite's tools. Run with the suite's private Python:
    ~/.hire-your-mck/venv/Scripts/python -X utf8 dev/make_sample.py
"""
import json
import shutil
import sys
from pathlib import Path

SUITE = Path(__file__).resolve().parent.parent / 'suite'
sys.path.insert(0, str(SUITE / 'tools'))
import deck  # noqa: E402

folder = SUITE / 'samples' / 'cobalt-ledger'
shutil.rmtree(folder, ignore_errors=True)
folder.mkdir(parents=True)
spec = json.loads((SUITE / 'skills/hire-your-mck/examples/cobalt-ledger.json').read_text(encoding='utf-8'))
brief = {'name': spec['meta']['title'], 'kind': 'full', 'brief': spec['meta']['purpose'], 'audience': 'CEO', 'theme': 'navy', 'material': 'web', 'sample': True}
deck.save(folder / 'brief.json', brief, 1)
deck.settings = lambda: {}
seen, found, checked = deck.rebuild(folder, spec, {'finished': True}, recheck='--recheck' in sys.argv)
print(seen['stage'], seen['counts'], [p for p in found if p['level'] == 'fix'], checked)
shutil.rmtree(folder / '.sources', ignore_errors=True)
