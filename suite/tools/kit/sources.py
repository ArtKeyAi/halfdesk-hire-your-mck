"""Opens a source (a web page, a PDF, a spreadsheet, or a file in the suite) and answers its own words, so a number's
excerpt is copied from the page and never from memory. What was read is kept beside the deck, and the re-check of every
excerpt before a deck is finished runs on it."""

from __future__ import annotations

import csv
import datetime
import hashlib
import io
import ipaddress
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path

LIMIT = 40 * 1024 * 1024
KEEP = 4_000_000  # characters of one source kept beside the deck
FRESH = 24 * 3600
TEXT = {'.txt', '.md', '.markdown', '.json', '.html', '.htm', '.csv', '.tsv'}


class Unreadable(Exception):
    pass


# ---------------------------------------------------------------- the web

def _public(url: str) -> None:
    """Only the public web: never this computer or the network it sits in."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise Unreadable('only http and https addresses can be opened')
    try:
        found = {info[4][0] for info in socket.getaddrinfo(parts.hostname, parts.port or 443, proto=socket.IPPROTO_TCP)}
    except socket.gaierror:
        raise Unreadable(f'{parts.hostname} was not found') from None
    if not all(ipaddress.ip_address(ip.split('%')[0]).is_global for ip in found):
        raise Unreadable('that address is on a private network')


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _public(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url: str, agent: str, timeout: float = 20) -> tuple[bytes, str]:
    _public(url)
    split = urllib.parse.urlsplit(url)
    safe = urllib.parse.urlunsplit((split.scheme, split.netloc, urllib.parse.quote(split.path, safe="/%:@!$&'()*+,;=~-._"),
                                    urllib.parse.quote(split.query, safe="=&%:@!$'()*+,;/?~-._"), ''))
    req = urllib.request.Request(safe, headers={'User-Agent': agent, 'Accept': '*/*'})
    try:
        with urllib.request.build_opener(_Redirects).open(req, timeout=timeout) as res:
            body = res.read(LIMIT + 1)
            kind = (res.headers.get('Content-Type') or '').lower()
    except urllib.error.HTTPError as e:
        raise Unreadable(f'the site answered {e.code}' + (' and does not let scripts in: open it with your own page reader' if e.code in (401, 403, 429) else '')) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise Unreadable(f'could not be opened ({getattr(e, "reason", e)})') from None
    if len(body) > LIMIT:
        raise Unreadable('is over 40 MB')
    return body, kind


# ---------------------------------------------------------------- files into text

def _zip(body: bytes) -> zipfile.ZipFile:
    """An Office file is a zip: a damaged one, or one that unpacks to far more than a document holds, is refused."""
    try:
        z = zipfile.ZipFile(io.BytesIO(body))
    except zipfile.BadZipFile:
        raise Unreadable('is damaged, or not the kind of file its name says') from None
    if sum(item.file_size for item in z.infolist()) > 400 * 1024 * 1024:
        raise Unreadable('unpacks to over 400 MB')
    return z


def _xml_text(data: bytes, paragraph: str, run: str) -> str:
    text = data.decode('utf-8', 'replace')
    out = []
    for block in re.split(rf'</{paragraph}>', text):
        words = ''.join(unescape(t) for t in re.findall(rf'<{run}(?: [^>]*)?>([^<]*)</{run}>', block))
        if words.strip():
            out.append(words)
    return '\n'.join(out)


def _tables(body: bytes) -> list:
    from openpyxl import load_workbook
    book = load_workbook(io.BytesIO(body), read_only=True, data_only=True)
    return [[ws.title, [['' if c is None else str(c) for c in row] for row in ws.iter_rows(values_only=True)]] for ws in book.worksheets]


def parse(body: bytes, kind: str, name: str) -> dict:
    """{'pages': [text, ...]} or {'sheets': [[name, rows], ...]}, with a title and a date when the page says them."""
    low = name.lower().split('?')[0]
    ext = Path(low).suffix
    if body[:5] == b'%PDF-' or 'pdf' in kind or ext == '.pdf':
        from pypdf import PdfReader
        try:
            reader = PdfReader(io.BytesIO(body))
            pages = [re.sub(r'[ \t]+', ' ', page.extract_text() or '') for page in reader.pages]
        except Exception as e:  # pypdf raises many kinds on a damaged file
            raise Unreadable(f'is a PDF that could not be read ({type(e).__name__})') from None
        if not any(page.strip() for page in pages):
            raise Unreadable('is a scanned PDF with no text in it')
        return {'pages': pages, 'title': str((reader.metadata or {}).get('/Title') or ''), 'paged': True}
    if ext == '.docx':
        with _zip(body) as z:
            return {'pages': [_xml_text(z.read('word/document.xml'), 'w:p', 'w:t')]}
    if ext == '.pptx':
        with _zip(body) as z:
            slides = sorted((x for x in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml', x)), key=lambda x: int(re.search(r'\d+', x).group()))
            return {'pages': [_xml_text(z.read(x), 'a:p', 'a:t') for x in slides], 'paged': True}
    if ext in ('.xlsx', '.xlsm') or 'spreadsheet' in kind or (body[:2] == b'PK' and 'excel' in kind):
        _zip(body).close()
        try:
            return {'sheets': _tables(body)}
        except Exception as e:
            raise Unreadable(f'is a spreadsheet that could not be read ({type(e).__name__})') from None
    if ext == '.xls':
        raise Unreadable('is an old .xls file: save it as .xlsx first')
    text = body.decode('utf-8', 'replace')
    if ext in ('.csv', '.tsv') or 'csv' in kind:
        return {'sheets': [[Path(low).name or 'table', list(csv.reader(io.StringIO(text), delimiter='\t' if ext == '.tsv' else ','))]]}
    if '<html' in text[:3000].lower() or 'html' in kind or ext in ('.html', '.htm'):
        title = re.search(r'(?is)<title[^>]*>(.*?)</title>', text)
        dates = re.findall(r'(?i)(?:article:(?:published|modified)_time|datePublished|dateModified|dcterms\.date|citation_publication_date)"?[^0-9]{1,30}(\d{4}-\d{2}-\d{2})', text)
        # The same steps as the skill's verify.py, so what is quoted from here is found again by it.
        plain = re.sub(r'(?is)<(script|style|noscript)[^>]*>.*?</\1>', ' ', text)
        plain = unescape(re.sub(r'(?s)<[^>]+>', ' ', plain))
        plain = re.sub(r'\s+', ' ', plain).strip()
        if len(plain) < 200:
            raise Unreadable('shows its text only in a browser: open it with your own page reader')
        return {'pages': [plain], 'title': unescape(re.sub(r'\s+', ' ', title.group(1))).strip() if title else '', 'published': max(dates, default='')}
    if b'\0' in body[:2000]:
        raise Unreadable('is not a text, a PDF, a spreadsheet, a Word file or a PowerPoint file')
    return {'pages': [text]}


# ---------------------------------------------------------------- reading, and what was read before

def _kept(folder: Path, where: str) -> Path:
    return folder / f'{hashlib.sha1(where.encode()).hexdigest()[:16]}.json'


def load(where: str, root: Path, folder: Path | None, agent: str, timeout: float = 20) -> dict:
    """A source's text, from the copy read in the last day or from its place."""
    where = where.strip()
    web = re.match(r'https?://', where) is not None
    if folder is not None and web:
        copy = _kept(folder, where)
        if copy.exists() and time.time() - copy.stat().st_mtime < FRESH:
            return json.loads(copy.read_text(encoding='utf-8'))
    if web:
        body, kind = fetch(where, agent, timeout)
        got = parse(body, kind, urllib.parse.urlsplit(where).path)
    else:
        path = (root / where).resolve()
        if root.resolve() not in path.parents or not path.is_file():
            raise Unreadable('is not a file in this suite (added files are under inbox/)')
        if path.stat().st_size > LIMIT:
            raise Unreadable('is over 40 MB')
        got = parse(path.read_bytes(), '', path.name)
    got['where'] = where
    got['read'] = datetime.date.today().isoformat()
    if folder is not None and web:
        folder.mkdir(parents=True, exist_ok=True)
        text = json.dumps(got, ensure_ascii=False)
        if len(text) < KEEP:
            _kept(folder, where).write_text(text, encoding='utf-8')
    return got


def _terms(find: str) -> list[str]:
    small = {'the', 'and', 'for', 'with', 'from', 'that', 'this', 'are', 'was', 'were', 'has', 'have', 'its', 'by', 'of', 'in', 'on', 'to', 'a', 'an', 'or', 'as', 'at', 'is'}
    return [t for t in dict.fromkeys(re.findall(r'[\w$%.,-]*\w%?', find.lower())) if len(t) > 1 and t not in small]


def _passages(pages: list[str], find: str, size: int, most: int, paged: bool) -> list[str]:
    terms = _terms(find)
    scored = []
    for p, page in enumerate(pages):
        low = page.lower()
        for start in range(0, max(1, len(page)), size // 2):
            part = low[start:start + size]
            hits = sum(1 for t in terms if t in part)
            if hits:
                scored.append((hits + min(3, len(re.findall(r'\d+(?:[.,]\d+)?\s?(?:%|percent|million|billion)', part))) * 0.3, p, start))
    scored.sort(key=lambda s: (-s[0], s[1], s[2]))
    taken: list[tuple[int, int]] = []
    out = []
    for _, p, start in scored:
        if any(p == q and abs(start - s) < size for q, s in taken):
            continue
        taken.append((p, start))
        page = pages[p]
        a = page.rfind(' ', 0, start) + 1 if start else 0
        b = page.find(' ', min(len(page), start + size))
        out.append((f'[p. {p + 1}] ' if paged else '') + re.sub(r'\s+', ' ', page[a:b if b > 0 else None]).strip())
        if len(out) >= most:
            break
    return out


def _rows(sheets: list, find: str, most: int) -> list[dict]:
    """The rows that match, with their numbers, from the sheets where most does. A wide sheet shows its first columns and
    the ones `find` names."""
    terms = _terms(find)
    out = []
    for name, rows in sheets:
        filled = [(i, r) for i, r in enumerate(rows, start=1) if any(c.strip() for c in r)]
        if not filled:
            continue
        head = next((k for k, (_, r) in enumerate(filled[:12]) if sum(1 for c in r if c.strip()) >= 3), 0)  # titles may stand above the headings
        heads = filled[head][1]
        wide = [k for k in range(len(heads)) if k < 16 or any(t == heads[k].strip().lower() for t in terms)]
        left = len(heads) - len(wide)
        ranked = sorted(((sum(1 for t in terms if t in ' '.join(r).lower()), i, r) for i, r in filled[head + 1:]), key=lambda x: (-x[0], x[1]))
        best = ranked[0][0] if ranked else 0
        picked = [(i, r) for hits, i, r in ranked if hits and hits >= best - 1][:most] if terms else filled[head + 1:head + 1 + most]
        line = lambda i, r: f'{i}: ' + ' | '.join((r[k] if k < len(r) else '')[:80] for k in wide)  # noqa: E731
        out.append((best, {'sheet': name, 'rows': len(filled), 'heading': line(*filled[head]), 'found': [line(i, r) for i, r in picked],
                           **({'more_columns': f'{left} more: {", ".join(h for k, h in enumerate(heads) if k not in wide)[:300]}. Name one in find to see it.'} if left else {})}))
    top = max((hits for hits, _ in out), default=0)
    return [sheet for hits, sheet in out if not terms or (hits and hits >= top - 1)][:3]


def show(got: dict, find: str, room: int = 5200) -> dict:
    """What an agent sees of a source: the passages that match, word for word, or its start."""
    out = {'where': got['where'], **{k: got[k] for k in ('title', 'published') if got.get(k)}, 'read': got['read']}
    if 'sheets' in got:
        found = _rows(got['sheets'], find, 8)
        out['sheets'] = found or [{'sheet': name, 'rows': len(rows)} for name, rows in got['sheets']][:20]
        out['quote_as'] = 'row labels in quotes, then the column and the cell: "Private industry workers"; column 2025 = "4.1%"'
        return out
    pages = got['pages']
    whole = '\n'.join(pages)
    paged = bool(got.get('paged'))
    out['length'] = f'{len(pages)} pages' if paged else f'{len(whole)} characters'
    if len(whole) <= room:
        out['text'] = whole
        return out
    hits = _passages(pages, find, 620, max(3, room // 700), paged) if find.strip() else []
    if hits:
        out['passages'] = hits
    else:
        out['start'] = whole[:room if not find.strip() else 1500]
        if find.strip():
            out['note'] = 'None of those words are in it.'
    return out


def read_many(places: list[str], find: str, root: Path, folder: Path | None, agent: str) -> list[dict]:
    room = 5200 if len(places) < 3 else 3400

    def one(where):
        try:
            return show(load(where, root, folder, agent), find, room)
        except Unreadable as e:
            return {'where': where, 'problem': str(e)}
    with ThreadPoolExecutor(6) as pool:
        return list(pool.map(one, places))


def recheck(spec: dict, root: Path, folder: Path, verify) -> dict:
    """V-05: looks for every web number's excerpt on its page again, with the skill's own matching. Pages go in parallel."""
    kinds = {s['id']: s for s in spec.get('sources', [])}
    todo: dict[str, list] = {}
    for d in spec.get('data_points', []):
        src = kinds.get(d.get('source_id'), {})
        if src.get('kind') == 'web' and src.get('url') and d.get('excerpt') and not d.get('estimate') and (d.get('verified') or {}).get('by') not in ('verifier', 'user'):
            todo.setdefault(src['url'], []).append(d)

    def page(url):
        try:
            got = load(url, root, folder, verify.UA, 15)
            return url, ([rows for _, rows in got['sheets']] if 'sheets' in got else ' '.join(got['pages'])), None
        except Unreadable as e:
            return url, None, str(e)
    counts = {'match': 0, 'not_found': 0, 'unreachable': 0}
    with ThreadPoolExecutor(8) as pool:
        for url, text, problem in pool.map(page, todo):
            for d in todo[url]:
                result = 'unreachable' if text is None else 'match' if verify.find(d['excerpt'], text) else 'not_found'
                counts[result] += 1
                d['verified'] = {'result': result, 'at': datetime.date.today().isoformat(), 'by': 'verify.py', **({'note': problem[:120]} if problem else {})}
    return counts
