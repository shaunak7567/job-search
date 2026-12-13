"""Find open jobs at the startups in data/cyber-startups.json.

Most startups post jobs through a hiring system with a public job-board feed:
Greenhouse, Ashby, Lever or Workable. For each startup we guess its board name
from the company name or website, then verify the match before trusting it:

  * the board's company name (Greenhouse, Ashby, Workable) must match the startup's;
    Lever boards don't report a name, so the posts must name the company instead;
  * if both websites are known (Ashby), the domains must match;
  * enough posts must read like they come from a security company, measured two ways:
    threat-style words (cyber, vulnerabilities, detection…) and general security words
    (security, privacy, compliance…). Security companies say this in every post's company
    blurb; other companies only in their own security-engineer roles. Thresholds were set
    from real boards: same-name non-security companies (e.g. "Zip", "Harmonic", "EON")
    score near zero, real security startups well above;
  * if the names only match after dropping words like "Security" or "AI" (e.g. "Zip" vs
    "Zip Security"), the posts must also use the startup's full name.

Results are cached in data/cyber-startup-jobs.json: known boards are re-read every run,
and startups with no board found are re-checked after NONE_RECHECK_DAYS.
"""
import concurrent.futures as cf
import datetime as dt
import html
import json
import re
import urllib.request

UA = 'Mozilla/5.0 (compatible; JobHunt3000-startup-jobs/1.0; personal job search; runs every 4 days)'
NONE_RECHECK_DAYS = 28
WORKERS = 16
GENERIC = {'security', 'ai', 'inc', 'labs', 'lab', 'technologies', 'technology', 'cyber', 'hq', 'io', 'co', 'the', 'ltd', 'llc', 'corp'}
# Words that show a company *sells* security (not words any company uses, like "compliance" or "secure")
SEC_RE = re.compile(r'\b(cyber\w*|threat\w*|vulnerabilit\w*|malware|ransomware|exploit\w*|pentest\w*|penetration test\w*|'
                    r'red team\w*|soc|siem|xdr|edr|zero[- ]trust|appsec|devsecops|detection and response|incident response|'
                    r'attack surface|attackers?|adversar\w*|breach\w*|phishing|security (?:platform|company|startup|solutions?|products?|teams?))\b', re.I)


def _get(url, data=None):
    req = urllib.request.Request(url, data=data, headers={'User-Agent': UA, 'Accept': 'application/json',
                                                          **({'Content-Type': 'application/json'} if data else {})})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode('utf-8', 'replace'))
    except Exception:
        return None


def _words(s):
    return re.findall(r'[a-z0-9]+', (s or '').lower())


def _norm(s):
    return ''.join(_words(s))


def _core(s):
    return ''.join(w for w in _words(s) if w not in GENERIC) or _norm(s)


def _domain(url):
    m = re.match(r'https?://(?:www\.)?([^/:]+)', url or '', re.I)
    return m.group(1).lower() if m else ''


def _text(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(fragment or '')))).strip()


def _name_match(board_name, company):
    """'exact' if the names match, 'core' if they only match without generic words, else None."""
    if not board_name:
        return None
    strip = lambda n: ''.join(w for w in _words(n) if w not in LEGAL)
    if strip(board_name) == strip(company['name']):
        return 'exact'
    if _core(board_name) == _core(company['name']) and len(_core(company['name'])) >= 3:
        return 'core'
    return None


WEAK_RE = re.compile(r'\b(security|secure|securing|protect\w*|privacy|compliance|identity|encrypt\w*|access control|trust)\b', re.I)
LEGAL = {'inc', 'llc', 'ltd', 'corp', 'co', 'gmbh', 'limited', 'company'}
NEEDED = {'exact': 0.1, 'core': 0.3, 'noname': 0.2}


def _security_ok(texts, strength):
    """Share of posts that read like they're from a security company."""
    posts = [t for t in texts if t and len(t) > 200][:25]
    if len(posts) < 2:
        return False  # too little to judge
    strong = sum(1 for t in posts if len(SEC_RE.findall(t)) >= 2) / len(posts)
    weak = sum(1 for t in posts if len(WEAK_RE.findall(t)) >= 4) / len(posts)
    return max(strong, weak) >= NEEDED[strength]


def _full_name_in(texts, company):
    pat = r'\b' + r'[\s.\-]*'.join(re.escape(w) for w in _words(company['name'])) + r'\b'
    return re.search(pat, ' '.join(texts)[:200000], re.I) is not None


def _slugs(company):
    w = _words(company['name'])
    core = [x for x in w if x not in GENERIC]
    out = [''.join(w), '-'.join(w)]
    if core and core != w:
        out += [''.join(core), '-'.join(core)]
    d = _domain(company.get('website'))
    if d:
        out.append(d.split('.')[0])
    seen = []
    for s in out:
        if s and s not in seen:
            seen.append(s)
    return seen[:5]


def _workplace(wt, loc, remote):
    wt = (wt or '').lower().replace('-', '').replace(' ', '')
    if remote or wt == 'remote':
        return 'Remote'
    if wt == 'hybrid' or 'hybrid' in (loc or '').lower():
        return 'Hybrid'
    if wt == 'onsite':
        return 'On-site'
    return ''


# ── which country a job is in, from its location text (and the board's own country fields) ──
_US_STATES = ('alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|illinois|'
              'indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|'
              'nebraska|nevada|new hampshire|new jersey|new mexico|new york|north carolina|north dakota|ohio|oklahoma|oregon|'
              'pennsylvania|rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|virginia|washington|west virginia|'
              'wisconsin|wyoming|district of columbia')
_US_PLACES = (r'united states|usa|u\.s\.a?|america|san francisco|sf|bay area|silicon valley|nyc|new york|seattle|austin|boston|chicago|'
              'dallas|houston|denver|atlanta|palo alto|san jose|san mateo|san diego|mountain view|sunnyvale|menlo park|milpitas|redwood city|'
              r'los angeles|la|el segundo|arlington|reston|mclean|chantilly|herndon|fort meade|columbia, md|baltimore|dc|d\.c|dmv|'
              r'philadelphia|pittsburgh|phoenix|tempe|scottsdale|portland|kansas city|st\.? louis|minneapolis|tampa|miami|sarasota|orlando|'
              'raleigh|durham|charlotte|nashville|knoxville|salt lake|provo|lehi|boise|madison|detroit|cleveland|columbus|cincinnati|'
              'east coast|west coast|pacific northwest|new england|midwest|northeast|southeast|southwest|mid-?atlantic|'
              'pst|pt|est|et|cst|ct|mst|mt|us time ?zones?')
_US_ABBR = 'AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC'
US_RE = re.compile(rf'\b(?:{_US_STATES}|{_US_PLACES})\b', re.I)
US_CODE_RE = re.compile(rf'(?:\bU\.?S\.?\b|\bUS(?=[-\s,/)]|$)|,\s*(?:{_US_ABBR})\b(?!\w))')  # case-sensitive: "US", "Austin, TX"
IN_RE = re.compile(r'\b(india|bengaluru|bangalore|hyderabad|gurugram|gurgaon|delhi|new delhi|ncr|noida|pune|mumbai|chennai|kolkata|'
                   r'ahmedabad|kochi|cochin|trivandrum|thiruvananthapuram|coimbatore|jaipur|chandigarh|indore|karnataka|telangana|'
                   r'maharashtra|tamil nadu|kerala|ist)\b', re.I)
# places whose state-style abbreviations would otherwise look American ("Toronto, CA", "Tel Aviv, IL")
NOT_US_RE = re.compile(r'\b(canada|toronto|vancouver|montreal|ottawa|calgary|ontario|quebec|british columbia|alberta|'
                       r'tel[- ]?aviv|israel|georgia \(country\)|tbilisi|perth|sydney|melbourne|india)\b', re.I)
ANYWHERE_RE = re.compile(r'^\W*(remote|anywhere|worldwide|global|any location|remote[\s\-–(]*(international|global|worldwide|anywhere)\)?'
                         r'|hybrid|on-?site|in office|home office|flexible)\W*$', re.I)


def _countries(loc, hints=()):
    """Codes for the countries a job is open in: 'US', 'IN', 'OT' (anywhere else). [] = not stated."""
    found = set()
    for h in hints:  # the board's own country fields ("US", "India", "United Kingdom"…)
        h = (h or '').strip()
        if h:
            found |= _countries(h if len(h) > 2 else {'US': 'United States', 'IN': 'India'}.get(h.upper(), 'Elsewhere'))
    for part in re.split(r'[;|]|\bor\b|/', loc or ''):
        part = part.strip()
        if not part or ANYWHERE_RE.match(part):
            continue
        hit = set()
        if IN_RE.search(part):
            hit.add('IN')
        if NOT_US_RE.search(part):
            if not hit:
                hit.add('OT')
            if re.search(r'\b(united states|usa|u\.s\.)\b', part, re.I) or re.search(r'\bUS\b', part):
                hit.add('US')
        elif US_RE.search(part) or US_CODE_RE.search(part):
            hit.add('US')
        if not hit and re.search(r'[A-Za-z]{2}', part) and not re.fullmatch(r'(?i)[\W\s]*(remote|hybrid|office|hq|metro|area|region|'
                                                                            r'east|west|central|north|south|\s|[\-–,()])*', part):
            hit.add('OT')
        found |= hit
    return found


# ── per-system readers: return (board_name, website, jobs, texts_for_checks) or None ──

def _greenhouse(slug):
    meta = _get(f'https://boards-api.greenhouse.io/v1/boards/{slug}')
    if not meta or not meta.get('name'):
        return None
    data = _get(f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true') or {}
    jobs, texts = [], [_text(meta.get('content'))]
    for j in data.get('jobs', []):
        texts.append(_text(j.get('content'))[:3000])
        loc = (j.get('location') or {}).get('name', '')
        remote = 'remote' in loc.lower()
        jobs.append({'title': j.get('title', ''), 'location': loc, 'department': ', '.join(d.get('name', '') for d in j.get('departments') or []),
                     'remote': remote, 'workplace': _workplace('', loc, remote), 'url': j.get('absolute_url', ''), 'posted': (j.get('first_published') or j.get('updated_at') or '')[:10]})
    return meta['name'], '', jobs, texts


_ASHBY_Q = ('query ApiOrganizationFromHostedJobsPageName($organizationHostedJobsPageName: String!, $searchContext: OrganizationSearchContext) '
            '{ organization: organizationFromHostedJobsPageName(organizationHostedJobsPageName: $organizationHostedJobsPageName, searchContext: $searchContext) { name publicWebsite } }')


def _ashby(slug):
    data = _get(f'https://api.ashbyhq.com/posting-api/job-board/{slug}')
    if not data or not isinstance(data.get('jobs'), list):
        return None
    org = _get('https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiOrganizationFromHostedJobsPageName',
               json.dumps({'operationName': 'ApiOrganizationFromHostedJobsPageName', 'query': _ASHBY_Q,
                           'variables': {'organizationHostedJobsPageName': slug, 'searchContext': 'JobBoard'}}).encode())
    o = ((org or {}).get('data') or {}).get('organization') or {}
    jobs, texts = [], []
    for j in data['jobs']:
        if j.get('isListed') is False:
            continue
        texts.append((j.get('descriptionPlain') or '')[:3000])
        loc = j.get('location') or ''
        wt = (j.get('workplaceType') or '').lower()
        # Ashby sets isRemote on hybrid jobs too, so trust workplaceType when it's there
        remote = wt == 'remote' if wt else (bool(j.get('isRemote')) or 'remote' in loc.lower())
        jobs.append({'title': j.get('title', ''), 'location': loc, 'department': j.get('department') or j.get('team') or '',
                     'remote': remote, 'workplace': _workplace(wt, loc, remote), 'url': j.get('jobUrl', ''), 'posted': (j.get('publishedAt') or '')[:10],
                     '_hints': [((x.get('address') or {}).get('postalAddress') or {}).get('addressCountry')
                                for x in [j] + (j.get('secondaryLocations') or [])],
                     '_more': '; '.join(x.get('location') or '' for x in j.get('secondaryLocations') or [])})
    return o.get('name') or '', o.get('publicWebsite') or '', jobs, texts


def _lever(slug):
    data = _get(f'https://api.lever.co/v0/postings/{slug}?mode=json')
    if not isinstance(data, list) or not data:
        return None
    jobs, texts = [], []
    for j in data:
        texts.append((j.get('descriptionPlain') or '')[:3000] + ' ' + (j.get('additionalPlain') or '')[:1500])
        c = j.get('categories') or {}
        loc = c.get('location') or ''
        created = j.get('createdAt')
        wt = (j.get('workplaceType') or '').lower()
        remote = wt == 'remote' or (not wt or wt == 'unspecified') and 'remote' in loc.lower()
        jobs.append({'title': j.get('text', ''), 'location': loc, 'department': c.get('team') or c.get('department') or '',
                     'remote': remote, 'workplace': _workplace(wt, loc, remote),
                     '_hints': [j.get('country')], '_more': '; '.join(c.get('allLocations') or []),
                     'url': j.get('hostedUrl', ''), 'posted': dt.datetime.fromtimestamp(created / 1000, dt.timezone.utc).date().isoformat() if created else ''})
    return None, '', jobs, texts


def _workable(slug):
    data = _get(f'https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true')
    if not data or not data.get('name'):
        return None
    jobs, texts = [], [_text(data.get('description'))]
    for j in data.get('jobs', []):
        texts.append(_text(j.get('description'))[:3000])
        loc = ', '.join(x for x in (j.get('city'), j.get('state'), j.get('country')) if x)
        remote = bool(j.get('telecommuting'))
        jobs.append({'title': j.get('title', ''), 'location': ('Remote' + (', ' + loc if loc else '')) if remote and 'remote' not in loc.lower() else loc,
                     '_hints': [j.get('country')], 'department': j.get('department') or '', 'remote': remote, 'workplace': _workplace('', loc, remote),
                     'url': j.get('url') or j.get('application_url') or f'https://apply.workable.com/{slug}/', 'posted': (j.get('published_on') or j.get('created_at') or '')[:10]})
    return data['name'], '', jobs, texts


READERS = {'greenhouse': _greenhouse, 'ashby': _ashby, 'lever': _lever, 'workable': _workable}
BOARD_URL = {'greenhouse': 'https://job-boards.greenhouse.io/{}', 'ashby': 'https://jobs.ashbyhq.com/{}',
             'lever': 'https://jobs.lever.co/{}', 'workable': 'https://apply.workable.com/{}/'}


def _verify(company, ats, result):
    board_name, website, jobs, texts = result
    if not jobs:
        return False  # nothing to list, and nothing to verify against
    if not board_name:
        # Lever (and the odd Ashby board) don't report a name: the posts must use the full name
        if not _full_name_in(texts, company):
            return False
        strength = 'noname'
    else:
        strength = _name_match(board_name, company)
        if not strength:
            return False
        if strength == 'core' and not _full_name_in(texts, company):
            return False
    d1, d2 = _domain(company.get('website')), _domain(website)
    if d1 and d2 and d1 != d2:
        return False
    return _security_ok(texts + [board_name or ''], strength)


def _discover(company):
    for slug in _slugs(company):
        for ats, read in READERS.items():
            res = read(slug)
            if res and _verify(company, ats, res):
                return ats, slug, res
    return None


def _clean_jobs(company_key, company, ats, slug, jobs):
    out = []
    for j in jobs:
        if not j['title'] or not re.match(r'https?://', j['url'] or ''):
            continue
        hints, more = j.pop('_hints', ()), j.pop('_more', '')
        j['countries'] = sorted(_countries(j['location'] + '; ' + more, hints))
        out.append({'co': company_key, 'company': company['name'], 'ats': ats, **{k: (v.strip() if isinstance(v, str) else v) for k, v in j.items()}})
    return out


def collect(startups, key_fn, cache_path, today=None):
    """Return (jobs, boards) and annotate each startup with openings / careersUrl."""
    today = today or dt.date.today().isoformat()
    try:
        cache = json.loads(cache_path.read_text()).get('boards', {})
    except Exception:
        cache = {}

    def due(k):
        c = cache.get(k)
        if not c:
            return True
        if c.get('ats'):
            return True  # known boards are re-read every run
        try:
            return (dt.date.fromisoformat(today) - dt.date.fromisoformat(c.get('checked', '2000-01-01'))).days >= NONE_RECHECK_DAYS
        except ValueError:
            return True

    def work(s):
        k = key_fn(s['name'])
        c = cache.get(k) or {}
        if c.get('ats'):
            res = READERS[c['ats']](c['slug'])
            if res and res[2]:
                return k, {'ats': c['ats'], 'slug': c['slug'], 'checked': today}, _clean_jobs(k, s, c['ats'], c['slug'], res[2])
            # board still there with no openings right now, or a temporary error: keep it either way
            return k, {'ats': c['ats'], 'slug': c['slug'], 'checked': c.get('checked', today) if res is None else today}, []
        found = _discover(s)
        if found:
            ats, slug, res = found
            return k, {'ats': ats, 'slug': slug, 'checked': today}, _clean_jobs(k, s, ats, slug, res[2])
        return k, {'checked': today}, []

    todo = [s for s in startups if due(key_fn(s['name']))]
    boards = {k: v for k, v in cache.items() if not v.get('ats')}  # carry "none" entries that aren't due
    jobs = []
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        for k, board, js in ex.map(work, todo):
            boards[k] = board
            jobs += js

    by_co = {}
    for j in jobs:
        by_co[j['co']] = by_co.get(j['co'], 0) + 1
    for s in startups:
        k = key_fn(s['name'])
        b = boards.get(k) or {}
        s['openings'] = by_co.get(k, 0)
        s['careersUrl'] = BOARD_URL[b['ats']].format(b['slug']) if b.get('ats') else ''
    jobs.sort(key=lambda j: (j.get('posted') or ''), reverse=True)
    return jobs, boards
