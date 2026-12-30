#!/usr/bin/env python3
"""Everything the app and its agents do to a deck. Each command is an action in suite.yaml and answers with JSON.

    status                          whether the slide tools are ready on this computer
    prepare                         gets them ready (the first time only)
    start   <brief json>            makes a deck's folder from the New deck form
    ask     <deck> <questions json>  what the brief leaves out, for the person to answer
    answer  <deck> <answers json>    what they answered, one for each question
    build   <deck> <changes> <final> takes changes in, checks, draws, and says what to fix
    read    <deck> <places> <find>  a source's own words
    slide   <deck> <slide>          one slide with its numbers and sources
    types   <names>                 finished examples of slide types
    edit    <deck> <edits json>     titles, story and order, as typed in the app
    theme   <deck> <theme>          another look
    keep    <deck>                  notes the deck as it is now, before a change is asked for
    undo    <deck>                  the deck from before its last change, and back again
    remove  <deck>                  moves a deck to trash/

A deck is decks/<deck>/: deck.json (the storyline spec), the .pptx, the -sources.xlsx, preview/ and view.json.
"""

from __future__ import annotations

import contextlib
import datetime
import io
import json
import os
import re
import shutil
import sys
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / 'skills' / 'hire-your-mck'
DECKS, SAMPLES, TRASH = ROOT / 'decks', ROOT / 'samples', ROOT / 'trash'
sys.path.insert(0, str(ROOT / 'tools'))

from kit import env  # noqa: E402

LONGEST = 180  # characters in a title, as the skill's schema allows
NAME = re.compile(r'^[a-z0-9][a-z0-9-]{0,59}$')
SAME_RUN = 180  # seconds: a build this soon after another belongs to the same request


class Refused(Exception):
    """Something to tell the person or the agent, in one or two sentences."""


class WrongShape(Refused):
    """Parts of a change the spec can't hold: what is wrong with each, where, and the spec they were found in."""

    def __init__(self, lines: list[str], places: list[str], spec: dict):
        super().__init__('The deck was not changed, because these parts have the wrong shape:\n' + '\n'.join(f'- {line}' for line in lines))
        self.lines, self.places, self.spec = lines, places, spec


# ---------------------------------------------------------------- small helpers

def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def load(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return default


def save(path: Path, data, indent=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + '.part')
    part.write_text(json.dumps(data, ensure_ascii=False, indent=indent), encoding='utf-8', newline='\n')
    for turn in range(20):  # Windows refuses while something else has the file open
        try:
            return os.replace(part, path)
        except PermissionError:
            if turn == 19:
                raise
            time.sleep(0.05)


LOGGED = ('ask', 'build', 'read', 'slide', 'types', 'edit', 'theme', 'undo')


def log(data: dict) -> None:
    """What was asked of a deck and what came of it, in log.jsonl beside it: the last 200 calls, for finding out why."""
    name, *args = sys.argv[1:] or ['']
    deck = args[0].strip().removeprefix('decks/') if args else ''
    if name not in LOGGED or not NAME.match(deck) or not (DECKS / deck).is_dir():
        return
    with contextlib.suppress(OSError):
        path = DECKS / deck / 'log.jsonl'
        lines = path.read_text(encoding='utf-8').splitlines()[-199:] if path.exists() else []
        said = {k: data[k] for k in ('ok', 'problem', 'refused', 'fix', 'weigh', 'stage', 'sources_checked', 'seconds') if k in data}
        lines.append(json.dumps({'at': now(), 'do': name, 'with': [a[:400] for a in args[1:]], **said}, ensure_ascii=False))
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


def answer(data: dict, summary: str) -> int:
    log(data)
    text = json.dumps(data, ensure_ascii=False)
    out = os.environ.get('HALFDESK_OUTPUT')
    if out:
        Path(out).write_text(text, encoding='utf-8')
        print('RESULT: ' + ('ok - ' if data.get('ok', True) else 'failed - ') + summary)
    else:
        print(text)
    return 0


def settings() -> dict:
    """The suite's Settings (preferences.md), as far as anyone changed them."""
    path = ROOT / 'preferences.md'
    text = path.read_text(encoding='utf-8') if path.exists() else ''
    return {k: v.strip().strip('"\'') for k, v in re.findall(r'^(\w+):[ \t]*(.*)$', text, re.M) if v.strip()}


def folder_of(deck: str) -> Path:
    """A deck's folder. The first change to a sample copies it into decks/, so the sample itself stays as it is."""
    deck = deck.strip().replace('\\', '/').removeprefix('decks/').strip('/')
    if not NAME.match(deck):
        raise Refused(f'"{deck}" is not a deck. The decks are: {", ".join(names()) or "none yet"}.')
    folder = DECKS / deck
    if not folder.exists() and (SAMPLES / deck).exists():
        part = DECKS / f'.{deck}.part'  # the app sees it once it is whole
        shutil.rmtree(part, ignore_errors=True)
        shutil.copytree(SAMPLES / deck, part)
        os.replace(part, folder)
    if not folder.exists():
        raise Refused(f'There is no deck "{deck}". The decks are: {", ".join(names()) or "none yet"}.')
    return folder


def names() -> list[str]:
    return sorted({p.name for base in (DECKS, SAMPLES) if base.exists() for p in base.iterdir() if p.is_dir()})


@contextlib.contextmanager
def held(folder: Path):
    """One change to a deck at a time."""
    lock = folder / '.busy'
    until = time.time() + 60
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            with contextlib.suppress(FileNotFoundError):
                if time.time() - lock.stat().st_mtime > 90:
                    lock.unlink(missing_ok=True)
                    continue
            if time.time() > until:
                raise Refused('Another change to this deck is still being drawn. Try again in a moment.') from None
            time.sleep(0.15)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def doing(folder: Path, text: str) -> None:
    """One line on what is happening now, for the progress card."""
    save(folder / 'doing.json', {'text': text, 'at': now()})


def skill_modules():
    """The skill's own renderer and checks, imported as they are."""
    sys.path.insert(0, str(SKILL / 'scripts'))
    from renderer import grade, measure, pptx_render, tokens, xlsx_render
    import verify
    return pptx_render, xlsx_render, grade, measure, tokens, verify


# ---------------------------------------------------------------- checking and drawing

def run_checks(path: Path) -> tuple[list[dict], str | None]:
    """The skill's check.py on a spec: its findings, each {level, rule, slide, text}, and why it stopped, if it did."""
    script = SKILL / 'scripts' / 'check.py'
    space = {'__name__': '__main__', '__file__': str(script)}
    argv, sys.argv = sys.argv, ['check.py', str(path)]
    stopped = None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(script.read_text(encoding='utf-8'), str(script), 'exec'), space)  # noqa: S102 the skill's own script, unchanged
    except SystemExit:
        pass
    except Exception as e:  # a spec the schema already refuses can stop the later rules
        stopped = f'{type(e).__name__}: {e}'
    finally:
        sys.argv = argv
    found = [{'level': 'fix' if status == 'fail' else 'consider', 'rule': rule, 'slide': slide, 'text': text}
             for rule, status, slide, text in space.get('results', []) if status != 'pass']
    return found, stopped


def plain_shapes(spec: dict, broken: list[dict]) -> list[str]:
    """The schema's complaints, with the real cause where it only says that no kind of body fits."""
    import jsonschema
    schema = load(SKILL / 'scripts' / 'storyline.schema.json')
    names = {d['properties']['kind'].get('const'): name for name, d in schema['$defs'].items() if name.startswith('body_') and 'kind' in d.get('properties', {})}
    out = []

    def deep(error, at):
        while error.context:  # the closest of the shapes it could have had
            best = jsonschema.exceptions.best_match(error.context)
            if best is None:
                break
            error = best
            at += [str(x) for x in error.path]
        return f'{"/".join(at)}: {error.message[:220]}'

    def look(body, at):
        kind = body.get('kind') if isinstance(body, dict) else None
        if kind not in names:
            return out.append(f'{at}: kind "{kind}" is not one of {", ".join(sorted(k for k in names if k))}')
        checker = jsonschema.Draft202012Validator({'$defs': schema['$defs'], '$ref': f'#/$defs/{names[kind]}'})
        for error in sorted(checker.iter_errors(body), key=lambda e: list(map(str, e.path)))[:4]:
            if kind == 'panels' and len(error.path) >= 3 and error.path[2] == 'body':
                look(body['panels'][error.path[1]].get('body'), f'{at}/panels/{error.path[1]}/body')
            else:
                out.append(deep(error, [at, *map(str, error.path)]))
    for problem in broken:
        place, _, rest = problem['text'].partition(': ')
        hit = re.fullmatch(r'slides/(\d+)/body', place)
        slide = re.match(r'slides/(\d+)', place)
        if hit:
            row = spec['slides'][int(hit.group(1))]
            look(row['body'], f'slide {row["id"]} body')
        elif slide:
            out.append(f'slide {spec["slides"][int(slide.group(1))]["id"]}{place[slide.end():]}: {rest}')
        else:
            points = re.match(r'(data_points|sources)/(\d+)', place)
            out.append(f'{points.group(1)} {spec[points.group(1)][int(points.group(2))].get("id")}{place[points.end():]}: {rest}' if points else problem['text'])
    return list(dict.fromkeys(out))


def draw(folder: Path, spec: dict, brief: dict, state: dict, found: list[dict]) -> dict:
    """Renders the .pptx and the source workbook, draws the pictures, and writes view.json."""
    pptx, xlsx, grade, measure, tokens, _ = skill_modules()
    from kit import preview, sketch, tidy, view
    name = folder.name
    old = state.get('files') or {}
    fresh = folder / '.fresh'
    fresh.mkdir(exist_ok=True)
    try:
        made = pptx.render(sketch.shaped(spec, state.get('shapes')), str(fresh / 'deck.pptx'))
    except Exception:  # a shape is never worth a deck: without it, whatever still stops is the deck's own
        made = pptx.render(spec, str(fresh / 'deck.pptx'))
    xlsx.render(spec, str(fresh / 'sources.xlsx'), tokens.resolve(made['theme'])['primary'])
    for line in made['warnings']:
        hit = re.match(r'p\d+ \(slide ([^)]+)\): (.*)', line, re.S)
        found.append({'level': 'fix', 'rule': 'layout', 'slide': hit.group(1) if hit else None, 'text': hit.group(2) if hit else line})
    found += tidy.tidy(fresh / 'deck.pptx', [s['id'] for s in spec['slides']], measure)
    pictures = preview.draw(fresh / 'deck.pptx', folder / 'preview', measure)
    files = {}
    for key, source, last in (('pptx', 'deck.pptx', f'{name}.pptx'), ('xlsx', 'sources.xlsx', f'{name}-sources.xlsx')):
        for turn in range(1, 9):  # a file that is open in PowerPoint or Excel can't be replaced: the new one goes beside it
            target = last if turn == 1 else re.sub(r'(\.\w+)$', rf' ({turn})\1', last)
            try:
                os.replace(fresh / source, folder / target)
                files[key] = target
                break
            except PermissionError:
                continue
        else:
            raise Refused(f'{last} is open in another program. Close it, then try again.')
        if old.get(key) and old[key] != files[key]:
            with contextlib.suppress(OSError):
                (folder / old[key]).unlink()
    shutil.rmtree(fresh, ignore_errors=True)
    state['files'] = files
    state['built'] = now()
    seen = view.make(spec, R=pptx, grade=grade, pictures=pictures, problems=found, brief=brief, state=state, files=files)
    save(folder / 'state.json', state)
    save(folder / 'view.json', seen)
    return seen


def remember(folder: Path, label: str, spec: dict | None) -> None:
    """Keeps the deck from before a change that worked, so it can be taken back."""
    if spec:
        save(folder / 'before.json', {'label': label, 'at': now(), 'spec': spec})


def undrawable(spec: dict, folder: Path) -> dict[str, str]:
    """The slides that stop the drawing, each with why: draws again without the one that stopped it, until it works."""
    pptx = skill_modules()[0]
    spec, bad = json.loads(json.dumps(spec)), {}
    for _ in spec['slides']:
        try:
            pptx.render(spec, str(folder / '.fresh' / 'trial.pptx'))
            break
        except Exception as e:
            frames = [frame for frame, _ in traceback.walk_tb(e.__traceback__)]
            slide = next((f.f_locals.get('sl') for f in frames if f.f_code.co_name == 'render'), None)
            if not isinstance(slide, dict) or slide.get('id') in bad:
                return {}
            last = next((x for x in reversed(traceback.extract_tb(e.__traceback__)) if 'renderer' in x.filename), None)
            bad[slide['id']] = f'{type(e).__name__}: {e}' + (f', in {last.name}() at `{last.line[:110]}`' if last else '')
            slide.pop('body', None)
            slide['status'] = 'ghost'
    return bad


def ago(stamp: str) -> float:
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(stamp)).total_seconds()


def asked(folder: Path) -> tuple[dict | None, bool]:
    """For a build: the deck as it was when the app asked for the change now going on, and whether this build only goes on
    with work already under way. One request can take an agent several builds, and taking it back means all of them."""
    path = folder / 'log.jsonl'
    lines = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()] if path.exists() else []
    drawn = [ago(line['at']) for line in lines if line['do'] in ('build', 'edit', 'theme', 'undo') and line.get('ok')]
    going = bool(drawn) and drawn[-1] < SAME_RUN
    kept = load(folder / 'keep.json')
    if kept:
        since = [t for t in drawn if t <= ago(kept['at'])]
        steps = [*since, 0.0]
        if all(a - b < SAME_RUN for a, b in zip(steps, steps[1:])) if since else ago(kept['at']) < 900:
            return kept['spec'], going
    return None, going


def rebuild(folder: Path, spec: dict, state: dict, *, recheck: bool = False) -> tuple[dict, list[dict], dict | None]:
    """Fills in, checks and draws a spec, and saves it as the deck."""
    from kit import sources, spec as S
    brief = load(folder / 'brief.json', {})
    spec = S.fill(spec, brief, settings())
    checked = None
    if recheck:
        verify = skill_modules()[-1]
        checked = sources.recheck(spec, ROOT, folder / '.sources', verify)
    trial = folder / 'deck.json.part'
    trial.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    found, stopped = run_checks(trial)
    found += S.off_scale(spec)
    broken = [p for p in found if p['rule'] == 'schema']
    if broken:
        trial.unlink(missing_ok=True)
        raise WrongShape(plain_shapes(spec, broken)[:14], [p['text'].partition(': ')[0] for p in broken], spec)
    if stopped:
        trial.unlink(missing_ok=True)
        raise Refused(f'The deck was not changed: the check stopped ({stopped}). Look for an id that points at nothing.')
    try:
        seen = draw(folder, spec, brief, state, found)
    except Refused:
        raise
    except Exception as e:
        trial.unlink(missing_ok=True)
        bad = undrawable(spec, folder)
        if not bad:
            raise Refused(f'The deck was not changed: drawing it stopped ({type(e).__name__}: {e}).') from e
        raise WrongShape([f'slide {i} can\'t be drawn ({why}). Something in its body is empty or missing: slide-types shows a finished one.' for i, why in bad.items()],
                         [f'slides/{k}' for k, s in enumerate(spec['slides']) if s['id'] in bad], spec) from e
    os.replace(trial, folder / 'deck.json')
    return seen, found, checked


# ---------------------------------------------------------------- the commands

def cmd_status() -> int:
    ready = env.ready()
    return answer({'ok': True, 'ready': ready, 'python': '.'.join(str(n) for n in sys.version_info[:3]), 'old': sys.version_info < (3, 10)},
                  'The slide tools are ready' if ready else 'The slide tools are not on this computer yet')


def cmd_prepare() -> int:
    began = time.time()
    if env.ready():
        return answer({'ok': True, 'ready': True}, 'The slide tools are ready')
    print('Getting the slide tools', flush=True)
    if sys.version_info < (3, 10):
        raise Refused(f'This needs Python 3.10 or newer. The one here is {sys.version.split()[0]}: get a newer one at python.org.')
    env.make()
    return answer({'ok': True, 'ready': True, 'seconds': round(time.time() - began)}, 'The slide tools are ready')


def cmd_start(raw: str) -> int:
    """The New deck form: a folder with the brief, ready for the run that writes the storyline."""
    form = json.loads(raw)
    title = str(form.get('name') or '').strip()
    base = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:44].strip('-') or 'deck'
    slug, turn = base, 2
    while (DECKS / slug).exists() or (SAMPLES / slug).exists() or (TRASH / slug).exists():
        slug, turn = f'{base}-{turn}', turn + 1
    folder = DECKS / slug
    folder.mkdir(parents=True)
    pasted = str(form.pop('pasted', '') or '').strip()
    files = [str(f) for f in form.get('files') or []]
    if pasted:
        (folder / 'pasted.md').write_text(pasted, encoding='utf-8', newline='\n')
        files.append(f'decks/{slug}/pasted.md')
    brief = {k: v for k, v in {**form, 'name': title or 'Untitled deck', 'files': files, 'made': now()}.items() if v not in (None, '', [])}
    save(folder / 'brief.json', brief, 1)
    save(folder / 'view.json', {'title': brief['name'], 'kind': brief.get('kind', 'full'), 'stage': 'empty', 'finished': False, 'theme': brief.get('theme', 'navy'), 'audience': brief.get('audience', ''),
                                'slides': [], 'numbers': [], 'gaps': [], 'built': brief['made']})
    return answer({'ok': True, 'deck': slug}, f'Started {brief["name"]}')


def short(value, most: int) -> str:
    text = ' '.join(str(value or '').split())
    return text if len(text) <= most else text[:most - 1].rstrip() + '…'


def cmd_ask(deck: str, raw: str) -> int:
    """Up to four things only the person knows. The app shows them; the run ends, and the next one has the answers."""
    folder = folder_of(deck)
    brief = load(folder / 'brief.json', {})
    if brief.get('answers') is not None:
        raise Refused('The person has answered already: see answers in brief.json. Don\'t ask again, go on with the storyline.')
    if brief.get('kind') == 'compile':
        raise Refused('A finished analysis is the source of truth: ask nothing, and put it on slides.')
    if (load(folder / 'deck.json') or {}).get('slides'):
        raise Refused('The storyline is written already. The time to ask is before it: decide, and say what you assumed.')
    try:
        asked = json.loads(raw)
    except json.JSONDecodeError as e:
        raise Refused(f'The questions are not valid JSON ({e}).') from None
    rows = asked.get('questions') if isinstance(asked, dict) else asked
    places = re.compile(r'^\W*(?:where|(?:in )?(?:which|what) (?:country|region|state|city|place|location|market))\b', re.I)
    questions = []
    for row in rows if isinstance(rows, list) else []:
        row = {'ask': row} if isinstance(row, str) else row
        if isinstance(row, dict) and str(row.get('ask') or '').strip():
            options = row.get('options') if isinstance(row.get('options'), list) else []
            questions.append({'ask': short(row['ask'], 180), 'options': [short(o, 60) for o in options if str(o).strip()][:4], **({} if places.match(str(row['ask'])) else {'assume': short(row.get('assume') or 'an estimate, with its basis on the slide', 180)})})
    if not questions:
        raise Refused('Send the questions as [{"ask": "...", "options": ["...", "..."], "assume": "..."}].')
    seen = load(folder / 'view.json', {})
    seen.update(stage='questions', questions=questions[:4])
    save(folder / 'view.json', seen)
    return answer({'ok': True, 'asked': len(questions[:4]), 'note': 'The person sees them now. End the run here, with one short sentence. The answers come with the next run.'}, f'Asked {len(questions[:4])}')


def cmd_answer(deck: str, raw: str) -> int:
    folder = folder_of(deck)
    given, seen, brief = json.loads(raw), load(folder / 'view.json', {}), load(folder / 'brief.json', {})
    questions = seen.pop('questions', None) or []
    if not questions:
        raise Refused('There is no open question on this deck.')
    given = [str(g or '').strip() for g in given] + [''] * len(questions)
    for q, g in zip(questions, given):
        if not g and not q.get('assume'):
            raise Refused(f'This one needs your answer: {q["ask"]}')
    brief['answers'] = [{'ask': q['ask'], **({'answer': g} if g else {'assume': q['assume']})} for q, g in zip(questions, given)]
    seen['stage'] = 'empty'
    save(folder / 'brief.json', brief, 1)
    save(folder / 'view.json', seen)
    return answer({'ok': True}, 'Answered')


def say_found(found: list[dict], ghosts: bool) -> dict:
    """What an agent gets of the checks: what to fix, and what to weigh, in few words."""
    line = lambda p: (f'slide {p["slide"]}: ' if p.get('slide') else '') + p['text']  # noqa: E731
    fix = [line(p) for p in found if p['level'] == 'fix']
    weigh = [line(p) for p in found if p['level'] == 'consider']
    out = {'fix': fix[:30]}
    if weigh and not ghosts:
        out['weigh'] = weigh[:14]
        if len(weigh) > 14:
            out['weigh'].append(f'and {len(weigh) - 14} more of the same kinds')
    return out


def cmd_build(deck: str, raw: str = '', final: str = 'false') -> int:
    from kit import spec as S
    began = time.time()
    last = final.strip().lower() == 'true'
    folder = folder_of(deck)
    changes = S.read_changes(raw)
    with held(folder):
        state = load(folder / 'state.json', {})
        before = load(folder / 'deck.json')
        kept, going = asked(folder)
        first = bool(state.get('finished') and changes and (kept or not going))  # the first change of a new request
        if first:
            state['undo'] = 'back'
        doing(folder, 'Checking every source again' if last else 'Checking and drawing the slides')
        for row in changes.get('slides') or []:  # what a slide without data shows, kept beside the deck
            if isinstance(row, dict) and row.get('id') and 'shape' in row:
                state.setdefault('shapes', {})[str(row['id'])] = row.pop('shape')
        spec = S.merge(before or {}, changes)
        state['finished'] = last
        refused: list[str] = []
        try:
            seen, found, checked = rebuild(folder, spec, state, recheck=last)
        except WrongShape as e:  # what is fine goes in, so only the rest has to be sent again
            rest = S.without(changes, e.places, e.spec)
            if not rest:
                raise
            refused, last = e.lines, False
            state['finished'] = False
            try:
                seen, found, checked = rebuild(folder, S.merge(before or {}, rest), state)
            except Refused:
                raise e from None
        if before and seen['stage'] != 'storyline' and all(s['status'] == 'ghost' for s in before['slides'] if s['role'] == 'content'):
            # A storyline that becomes a deck is no change to take back: that would empty every slide.
            (folder / 'before.json').unlink(missing_ok=True)
            state.pop('undo', None)
            seen.pop('undo', None)
            save(folder / 'state.json', state)
            save(folder / 'view.json', seen)
        elif first:
            remember(folder, 'Last change', kept or before)
    c = seen['counts']
    ghosts = seen['stage'] == 'storyline' or seen['kind'] == 'storyline'
    if seen['stage'] == 'storyline':  # the answer is tested once there is data to test it with
        found = [p for p in found if not p['rule'].startswith('DA')]
    told = say_found(found, ghosts)
    result = {'ok': True, 'deck': folder.name, **({'refused': refused, 'note': 'Everything else was taken in. Send only these entries again.'} if refused else {}), 'stage': seen['stage'], 'slides': c['slides'], 'numbers': c['numbers'], **told,
              'open_numbers': [f'p. {g["page"]}: {g["what"]}' for g in seen['gaps']][:20] if not ghosts else [], 'seconds': round(time.time() - began, 1)}
    if checked:
        wrong = [f'{x["id"]} ({x["label"]}): "{(x.get("excerpt") or "")[:90]}"' for x in seen['numbers'] if x.get('checked') == 'not_found']
        result['sources_checked'] = {**checked, **({'not_on_their_page': wrong[:12]} if wrong else {})}
    if told['fix'] and last:
        result['note'] = 'Finished with things to fix. Fix them and build again with final true.'
    return answer(result, f'{c["slides"]} slides, {c["numbers"]} numbers, {len(told["fix"])} to fix')


def cmd_read(deck: str, places: str, find: str = '') -> int:
    from kit import sources
    wanted = [p for p in re.split(r'[\n\r]+|\s+(?=https?://)', places.strip()) if p.strip()][:8]
    if not wanted:
        raise Refused('Say what to read: one or more web addresses, or files such as inbox/report.pdf.')
    folder = None
    if deck.strip():
        folder = folder_of(deck)
        sites = list(dict.fromkeys(re.sub(r'^www\.', '', re.sub(r'https?://([^/]+).*', r'\1', p)) if p.startswith('http') else p.split('/')[-1] for p in wanted))
        doing(folder, 'Reading ' + ', '.join(sites[:3]) + (f' and {len(sites) - 3} more' if len(sites) > 3 else ''))
    got = sources.read_many([p.strip() for p in wanted], find, ROOT, folder / '.sources' if folder else None, skill_modules()[-1].UA)
    bad = sum(1 for g in got if g.get('problem'))
    return answer({'ok': True, 'sources': got}, f'Read {len(got) - bad} of {len(got)}')


def cmd_slide(deck: str, slide: str) -> int:
    from kit import spec as S
    folder = folder_of(deck)
    spec, seen = load(folder / 'deck.json', {}), load(folder / 'view.json', {})
    wanted = slide.strip()
    pages = seen.get('pages', {})
    row = next((s for s in spec.get('slides', []) if s['id'] == wanted), None) or next((s for s in spec.get('slides', []) if str(pages.get(s['id'])) == wanted.removeprefix('p.').strip()), None)
    if row is None:
        raise Refused(f'No slide "{wanted}". The slides are: ' + '; '.join(f'{s["id"]} (p. {pages.get(s["id"])})' for s in spec.get('slides', [])))
    used = dict.fromkeys(S.refs(row))
    points = {d['id']: d for d in spec.get('data_points', [])}
    for ref in list(used):
        used.update(dict.fromkeys(points.get(ref, {}).get('derived_from', []) or []))
    mine = [points[i] for i in used if i in points]
    sources = {d.get('source_id') for d in mine}
    return answer({'ok': True, 'slide': S.short_form(row), 'data_points': mine, 'sources': [s for s in spec.get('sources', []) if s['id'] in sources],
                   'page': pages.get(row['id']), 'notes': next((s.get('notes') for s in seen.get('slides', []) if s['id'] == row['id']), None) or [],
                   'governing_thought': spec.get('storyline', {}).get('governing_thought'),
                   'summary': [{k: item[k] for k in ('id', 'text', 'sub_points') if k in item} for item in spec.get('storyline', {}).get('exec_summary', []) if row['id'] in item.get('supports', [])],
                   'titles': [f'{s["id"]}: {s["title"]}' for s in seen.get('slides', []) if s['role'] in ('content', 'backup')]},
                  f'Slide {row["id"]}')


def cmd_types(wanted: str) -> int:
    """Finished examples of slide types from the skill's own example decks."""
    from kit import spec as S
    asked = [w for w in re.split(r'[\s,]+', wanted.strip()) if w][:6]
    out, missing = {}, []
    decks = [load(p, {}) for p in sorted((SKILL / 'examples').glob('*.json'), key=lambda p: p.stat().st_size)]
    for name in asked:
        hits = [(len(json.dumps(s)), s, d) for d in decks for s in d.get('slides', []) if s.get('archetype') == name and s.get('body') and s.get('status') == 'filled']
        if not hits:
            missing.append(name)
            continue
        hits.sort(key=lambda h: h[0])
        _, slide, deck = hits[len(hits) // 2]
        points = {d['id']: d for d in deck.get('data_points', [])}
        keep = [i for i in dict.fromkeys(S.refs(slide)) if i in points]
        keep.sort(key=lambda i: not (points[i].get('calc') or points[i].get('estimate')))
        out[name] = {'slide': S.short_form({k: v for k, v in slide.items() if k not in ('message_type', 'rationale', 'status')}),
                     'some_data_points': [{k: v for k, v in points[i].items() if k not in ('slide_id', 'used_in', 'verified', 'corroboration')} for i in keep[:3]]}
    return answer({'ok': True, 'examples': out, **({'no_example_for': missing} if missing else {})}, f'{len(out)} examples')


def cmd_edit(deck: str, raw: str) -> int:
    """What a person typed on the Storyline page: titles, the answer, the summary, the order. No AI."""
    from kit import spec as S
    edits = json.loads(raw)
    folder = folder_of(deck)
    with held(folder):
        spec, state = load(folder / 'deck.json'), load(folder / 'state.json', {})
        if not spec:
            raise Refused('This deck has no storyline yet.')
        before = json.loads(json.dumps(spec))
        state['undo'] = 'back'
        for text in (edits.get('titles') or {}).values():
            if len(str(text).strip()) > LONGEST:
                raise Refused(f'That line has {len(str(text).split())} words. A title holds 21 on two lines, and {LONGEST} characters at most: "{str(text)[:60]}…"')
        changes: dict = {'slides': [{'id': i, 'lead_message': {'text': str(t).strip()}} for i, t in (edits.get('titles') or {}).items() if str(t).strip()]}
        spec = S.merge(spec, changes)
        story = spec['storyline']
        if str(edits.get('thought') or '').strip():
            story['governing_thought'] = edits['thought'].strip()
        if str(edits.get('name') or '').strip():
            spec['meta']['title'] = edits['name'].strip()
        for item in story.get('exec_summary', []):
            text = str((edits.get('summary') or {}).get(item['id']) or '').strip()
            item['text'] = text or item['text']
        slides = {s['id'] for s in spec['slides']}
        gone = {i for i in edits.get('remove') or [] if i in slides}
        spec['slides'] = [s for s in spec['slides'] if s['id'] not in gone]
        for key in ('decision_audit', 'compile'):
            S.forget(spec.get(key), gone)
        if edits.get('order'):
            place = {i: k for k, i in enumerate(edits['order'])}
            spec['slides'].sort(key=lambda s: place.get(s['id'], 999))
        seen, found, _ = rebuild(folder, spec, state)
        remember(folder, edits.get('label') or 'Your edit', before)
        (folder / 'keep.json').unlink(missing_ok=True)
    touched = set(edits.get('titles') or {})
    notes = [f'p. {seen["pages"].get(p["slide"])}: {p["text"]}' for p in found if p.get('slide') in touched and (p['level'] == 'fix' or p['rule'] in ('A-03', 'units'))]
    return answer({'ok': True, 'notes': notes[:6]}, 'Saved')


def cmd_theme(deck: str, theme: str) -> int:
    from kit import spec as S
    if theme not in S.THEMES:
        raise Refused(f'The looks are: {", ".join(S.THEMES)}.')
    folder = folder_of(deck)
    with held(folder):
        spec, state = load(folder / 'deck.json'), load(folder / 'state.json', {})
        if not spec:
            raise Refused('This deck has no slides yet.')
        before = json.loads(json.dumps(spec))
        # Trying looks one after the other counts as one change: back is the look from before.
        trying = state.get('undo') == 'back' and (load(folder / 'before.json') or {}).get('label') == 'Look'
        state['undo'] = 'back'
        spec['meta']['theme'] = theme
        spec['meta'].pop('font_pair', None)
        rebuild(folder, spec, state)
        (folder / 'keep.json').unlink(missing_ok=True)
        if not trying:
            remember(folder, 'Look', before)
    return answer({'ok': True, 'theme': theme}, f'The deck is in {theme.capitalize()}')


def cmd_keep(deck: str) -> int:
    folder = DECKS / deck.strip().removeprefix('decks/')
    spec = load(folder / 'deck.json') if NAME.match(folder.name) else None
    if spec:
        save(folder / 'keep.json', {'at': now(), 'spec': spec})
    return answer({'ok': True}, 'Noted')


def cmd_undo(deck: str) -> int:
    folder = folder_of(deck)
    with held(folder):
        kept, state = load(folder / 'before.json'), load(folder / 'state.json', {})
        if not kept:
            raise Refused('There is no earlier version of this deck.')
        current = load(folder / 'deck.json')
        state['undo'] = 'forward' if state.get('undo') != 'forward' else 'back'
        state['finished'] = True
        rebuild(folder, kept['spec'], state)
        (folder / 'keep.json').unlink(missing_ok=True)
        save(folder / 'before.json', {**kept, 'at': now(), 'spec': current})
    return answer({'ok': True}, 'Back to the version before' if state['undo'] == 'forward' else 'The change is back')


def cmd_remove(deck: str) -> int:
    deck = deck.strip()
    if not NAME.match(deck):
        raise Refused('That is not a deck.')
    if (DECKS / deck).exists():
        TRASH.mkdir(exist_ok=True)
        target, turn = TRASH / deck, 2
        while target.exists():
            target, turn = TRASH / f'{deck}-{turn}', turn + 1
        shutil.move(str(DECKS / deck), str(target))
    return answer({'ok': True}, 'Moved to the trash folder')


COMMANDS = {'status': cmd_status, 'prepare': cmd_prepare, 'start': cmd_start, 'ask': cmd_ask, 'answer': cmd_answer, 'build': cmd_build, 'read': cmd_read, 'slide': cmd_slide, 'types': cmd_types,
            'edit': cmd_edit, 'theme': cmd_theme, 'keep': cmd_keep, 'undo': cmd_undo, 'remove': cmd_remove}
PLAIN = {'status', 'prepare', 'start', 'ask', 'answer', 'keep', 'remove'}  # these need no packages


def main() -> int:
    if sys.argv[1:] == ['--args-from-stdin']:
        sys.argv[1:] = sys.stdin.buffer.read().decode('utf-8').split('\0')
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8')
    name, *args = sys.argv[1:] or ['']
    if name not in COMMANDS:
        print(__doc__)
        return 2
    try:
        if name not in PLAIN:
            env.rerun_inside()
        return COMMANDS[name](*args)
    except Refused as e:
        return answer({'ok': False, 'problem': str(e)}, str(e).splitlines()[0])
    except Exception as e:
        from_changes = type(e).__name__ == 'BadChanges'
        if not from_changes and os.environ.get('MCK_TRACE'):
            raise
        return answer({'ok': False, 'problem': str(e) if from_changes else f'{type(e).__name__}: {e}'}, str(e).splitlines()[0][:200] if str(e) else type(e).__name__)


if __name__ == '__main__':
    sys.exit(main())
