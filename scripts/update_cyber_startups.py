#!/usr/bin/env python3
"""Refresh data/cyber-startups.json (recently funded cybersecurity startups)
and data/cyber-startup-jobs.json (their open jobs; see startup_jobs.py).

Sources (public pages, read once per run):
  - New Market Pitch: https://newmarketpitch.com/blogs/news/cybersecurity-list-deals
  - Funded Startups Daily: https://www.fundedstartupsdaily.com/raises/cybersecurity/

Runs every 4 days from .github/workflows/update-cyber-startups.yml, and can be run by hand:
    python3 scripts/update_cyber_startups.py
Standard library only. If a source can't be read, its entries from the previous run are kept,
so one broken source never empties the list.
"""
import datetime as dt
import html
import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'cyber-startups.json'
JOBS_OUT = ROOT / 'data' / 'cyber-startup-jobs.json'
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import startup_jobs  # noqa: E402
UA = 'Mozilla/5.0 (compatible; JobHunt3000-startup-list/1.0; personal job search; runs every 4 days)'

NMP = {'id': 'nmp', 'name': 'New Market Pitch', 'url': 'https://newmarketpitch.com/blogs/news/cybersecurity-list-deals'}
FSD = {'id': 'fsd', 'name': 'Funded Startups Daily', 'url': 'https://www.fundedstartupsdaily.com/raises/cybersecurity/'}
MONTHS = {m: i for i, m in enumerate(['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
                                      'september', 'october', 'november', 'december'], 1)}


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/html'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode('utf-8', errors='replace')


def text(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment))).strip()


def cells(row):
    return re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', row, re.S)


def rows_of(table):
    return re.findall(r'<tr[^>]*>(.*?)</tr>', table, re.S)


def key(name):
    n = name.lower()
    n = re.sub(r'\b(inc|llc|ltd|corp|co|technologies|technology|security|labs|ai|hq|io)\b', ' ', n)
    return re.sub(r'[^a-z0-9]', '', n) or re.sub(r'[^a-z0-9]', '', name.lower())


def parse_amount(s):
    m = re.search(r'\$\s*([\d.,]+)\s*([KMB])?', s or '', re.I)
    if not m:
        return None
    n = float(m.group(1).replace(',', ''))
    return int(n * {'K': 1e3, 'M': 1e6, 'B': 1e9}.get((m.group(2) or '').upper(), 1))


def fmt_amount(n):
    if not n:
        return 'Undisclosed'
    if n >= 1e9:
        return f'${n / 1e9:.1f}B'.replace('.0B', 'B')
    if n >= 1e6:
        return f'${n / 1e6:.1f}M'.replace('.0M', 'M')
    return f'${round(n / 1e3)}K'


def month_to_iso(label):
    m = re.match(r'\s*([A-Za-z]+)\s+(\d{4})', label or '')
    if m and m.group(1).lower() in MONTHS:
        return f'{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}'
    return ''


def clean(v):
    v = (v or '').strip()
    return '' if v.lower() in ('', 'not disclosed', 'n/a', 'unknown', '-', '—') else v


def parse_nmp(page):
    out = []
    for table in re.findall(r'<table.*?</table>', page, re.S):
        rows = rows_of(table)
        if not rows:
            continue
        header = [text(c).lower() for c in cells(rows[0])]
        if header[:2] != ['company', 'category'] or 'deal size' not in header:
            continue
        col = {h: i for i, h in enumerate(header)}
        for r in rows[1:]:
            c = [text(x) for x in cells(r)]
            if len(c) < len(header) or not c[0]:
                continue
            g = lambda h: c[col[h]] if h in col else ''
            amt = parse_amount(g('deal size'))
            out.append({
                'name': c[0], 'category': clean(g('category')), 'date': month_to_iso(g('date')),
                'stage': clean(g('stage')), 'amountUsd': amt, 'description': clean(g('what they do')),
                'region': clean(g('region')), 'country': clean(g('country')),
                'investors': clean(g('lead investors')), 'sources': [{'name': NMP['name'], 'url': NMP['url']}],
            })
    return out


def parse_fsd(page):
    out = []
    tables = re.findall(r'<table.*?</table>', page, re.S)
    for table in tables:
        rows = rows_of(table)
        header = [text(c).lower() for c in cells(rows[0])] if rows else []
        if 'company' not in header or 'raised' not in header:
            continue
        col = {h: i for i, h in enumerate(header)}
        for r in rows[1:]:
            raw = cells(r)
            if len(raw) < len(header):
                continue
            co = raw[col['company']]
            name_m = re.search(r'<a[^>]*>(.*?)</a>', co, re.S)
            name = text(name_m.group(1)) if name_m else text(co)
            if not name:
                continue
            divs = [text(d) for d in re.findall(r'<div[^>]*>(.*?)</div>', raw[col.get('founder / ceo', 0)], re.S)]
            sig = raw[col['signals']] if 'signals' in col else ''
            signals = [text(s) for s in re.findall(r'</div>([^<]+)</div>', sig)]
            links = re.findall(r'<a[^>]+href="(https?://[^"]+)"[^>]*>([^<]*)</a>', raw[col['links']]) if 'links' in col else []
            website = next((u for u, label in links if label.strip().lower() == 'web'), '')
            linkedin = next((u for u, label in links if label.strip().lower() == 'li'), '')
            article = next((u for u, label in links if label.strip().lower() == 'src'), '')
            d = re.search(r'/(20\d\d)/(\d\d)/(\d\d)/', article)
            src = [{'name': FSD['name'], 'url': FSD['url']}]
            if article:
                src.append({'name': 'Announcement', 'url': article})
            out.append({
                'name': name, 'stage': clean(text(raw[col['stage']])) if 'stage' in col else '',
                'amountUsd': parse_amount(text(raw[col['raised']])),
                'date': f'{d.group(1)}-{d.group(2)}-{d.group(3)}' if d else '',
                'country': clean(text(raw[col['region']])) if 'region' in col else '',
                'founder': divs[0] if divs else '', 'founderTitle': divs[1] if len(divs) > 1 else '',
                'website': website, 'linkedin': linkedin,
                'signals': [s for s in signals if s and s.lower() != 'hiring' and s != text(raw[col.get('stage', 0)])],
                'hiring': any(s.lower() == 'hiring' for s in signals), 'sources': src,
            })
    return out


def merge(a, b):
    """Fill gaps in a with b; keep the more specific date and combine sources/signals."""
    for k, v in b.items():
        if k == 'sources':
            seen = {s['url'] for s in a.get('sources', [])}
            a['sources'] = a.get('sources', []) + [s for s in v if s['url'] not in seen]
        elif k == 'signals':
            a['signals'] = sorted(set(a.get('signals', [])) | set(v))
        elif k == 'hiring':
            a['hiring'] = a.get('hiring', False) or v
        elif k == 'date':
            if len(v or '') > len(a.get('date') or ''):
                a['date'] = v
        elif not a.get(k) and v:
            a[k] = v
    return a


def main():
    today = dt.date.today().isoformat()
    previous = {}
    if OUT.exists():
        try:
            previous = json.loads(OUT.read_text())
        except ValueError:
            previous = {}
    prev_by_key = {key(s['name']): s for s in previous.get('startups', [])}

    status, records = [], []
    for src, parser in ((NMP, parse_nmp), (FSD, parse_fsd)):
        try:
            got = parser(fetch(src['url']))
            if not got:
                raise ValueError('no rows found (page layout may have changed)')
            records += got
            status.append({'name': src['name'], 'url': src['url'], 'ok': True, 'count': len(got)})
        except Exception as e:  # keep last run's entries from this source
            kept = [s for s in previous.get('startups', []) if any(x['name'] == src['name'] for x in s.get('sources', []))]
            records += [dict(s, _kept=True) for s in kept]
            status.append({'name': src['name'], 'url': src['url'], 'ok': False, 'count': len(kept), 'error': str(e)[:200]})
            print(f'WARNING: {src["name"]}: {e}; kept {len(kept)} entries from the last run', file=sys.stderr)

    merged, rounds = {}, {}
    for r in records:
        k = key(r['name'])
        if not r.get('_kept') and any(x['name'] == NMP['name'] for x in r.get('sources', [])):
            rounds[k] = rounds.get(k, 0) + 1  # New Market Pitch lists each round as its own row
        merged[k] = merge(merged[k], r) if k in merged else r

    startups = []
    for k, s in merged.items():
        s.pop('_kept', None)
        s['amount'] = fmt_amount(s.get('amountUsd'))
        s['rounds'] = max(rounds.get(k, 0), s.get('rounds', 0) if k not in rounds else 0, 1)
        s['firstSeen'] = prev_by_key.get(k, {}).get('firstSeen') or s.get('firstSeen') or today
        s.setdefault('signals', [])
        s.setdefault('hiring', False)
        startups.append(s)
    # newest first: by date, then by when we first saw it, then by size
    startups.sort(key=lambda s: (s.get('date') or '', s['firstSeen'], s.get('amountUsd') or 0), reverse=True)

    if not startups:
        print('ERROR: no startups parsed from any source; leaving the existing file unchanged', file=sys.stderr)
        return 1

    # Open jobs at these startups, from their public job boards (also sets openings / careersUrl on each)
    jobs, boards = startup_jobs.collect(startups, key, JOBS_OUT, today)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    JOBS_OUT.write_text(json.dumps({'updatedAt': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                                    'count': len(jobs), 'companies': sum(1 for s in startups if s.get('openings')),
                                    'jobs': jobs, 'boards': boards}, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'Wrote {len(jobs)} openings at {sum(1 for s in startups if s.get("openings"))} startups to {JOBS_OUT.relative_to(ROOT)}')
    data = {'updatedAt': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'refreshEveryDays': 4, 'sources': status, 'count': len(startups), 'startups': startups}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    print(f'Wrote {len(startups)} startups to {OUT.relative_to(ROOT)} '
          + ', '.join(f'{s["name"]}: {s["count"]}{"" if s["ok"] else " (kept from last run)"}' for s in status))
    return 0


if __name__ == '__main__':
    sys.exit(main())
