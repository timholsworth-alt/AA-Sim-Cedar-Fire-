"""Fetch freely licensed aircraft photos from Wikimedia Commons.

Reads tools/photos/photos.json.
  search: {key: [query, ...]}  -> tools/photos/candidates/<key>-<n>.jpg (320 px)
                                  and tools/photos/candidates.json (license, author, source)
  pick:   {id: "File:Name.jpg"} -> images/<id>.jpg or .png (1000 px wide at most)
                                  and images/credits.json
Files whose license is not public domain, CC0, CC BY or CC BY-SA are skipped.
"""
import json, os, re, sys, time, html, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = os.path.join(ROOT, 'tools', 'photos', 'photos.json')
CAND_DIR = os.path.join(ROOT, 'tools', 'photos', 'candidates')
IMG_DIR = os.path.join(ROOT, 'images')
API = 'https://commons.wikimedia.org/w/api.php'
UA = 'ATGS-trainer-photo-fetch/1.0 (GitHub Actions; training aid)'
LOG = []

def log(s):
    print(s); LOG.append(s)

def get(url, binary=False):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            return data if binary else json.loads(data.decode('utf-8'))
        except Exception as e:
            wait = 30 * (2 ** i) if '429' in str(e) else 3 * (i + 1)
            log('  retry %d in %ds %s: %s' % (i + 1, wait, url[:90], e)); time.sleep(wait)
    raise RuntimeError('failed ' + url)

def strip(s):
    s = re.sub(r'<[^>]+>', '', s or '')
    return html.unescape(s).strip()

FREE = re.compile(r'^(public domain|pd|cc0|cc[- ]by(-sa)?[- ]?\d)', re.I)

def meta(page):
    ii = (page.get('imageinfo') or [{}])[0]
    em = ii.get('extmetadata') or {}
    v = lambda k: strip((em.get(k) or {}).get('value', ''))
    lic = v('LicenseShortName')
    return {
        'title': page.get('title'),
        'license': lic,
        'license_url': v('LicenseUrl'),
        'free': bool(FREE.match(lic)) or v('Copyrighted').lower() == 'false',
        'artist': v('Artist'),
        'credit': v('Credit'),
        'attribution_required': v('AttributionRequired'),
        'description': v('ImageDescription')[:400],
        'date': v('DateTimeOriginal')[:40],
        'categories': v('Categories')[:300],
        'page': ii.get('descriptionurl'),
        'thumb': ii.get('thumburl'),
        'width': ii.get('width'), 'height': ii.get('height'),
    }

def search(q, n=6, width=320):
    p = {'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': 'filetype:bitmap ' + q,
         'gsrnamespace': '6', 'gsrlimit': str(n), 'prop': 'imageinfo',
         'iiprop': 'url|extmetadata|size', 'iiurlwidth': str(width)}
    d = get(API + '?' + urllib.parse.urlencode(p))
    pages = sorted((d.get('query') or {}).get('pages', {}).values(), key=lambda x: x.get('index', 0))
    return [meta(x) for x in pages]

def info(title, width=1000):
    p = {'action': 'query', 'format': 'json', 'titles': title, 'prop': 'imageinfo',
         'iiprop': 'url|extmetadata|size', 'iiurlwidth': str(width)}
    d = get(API + '?' + urllib.parse.urlencode(p))
    return meta(list(d['query']['pages'].values())[0])

def main():
    cfg = json.load(open(CFG))
    if cfg.get('search'):
        os.makedirs(CAND_DIR, exist_ok=True)
        cj = os.path.join(ROOT, 'tools', 'photos', 'candidates.json')
        out = json.load(open(cj)) if os.path.exists(cj) else {}
        seen = set(m['title'] for v in out.values() for m in v)
        for key, qs in cfg['search'].items():
            if out.get(key):
                log('%s: kept %d earlier candidates' % (key, len(out[key]))); continue
            out[key] = []
            n = 0
            for q in qs:
                try: res = search(q)
                except Exception as e: log('search failed %s: %s' % (q, e)); continue
                for m in res:
                    if m['title'] in seen or not m['thumb']: continue
                    seen.add(m['title']); n += 1
                    m['file'] = '%s-%d.jpg' % (key, n)
                    m['query'] = q
                    try:
                        time.sleep(2)
                        open(os.path.join(CAND_DIR, m['file']), 'wb').write(get(m['thumb'], True))
                    except Exception as e: log('thumb failed %s: %s' % (m['title'], e)); continue
                    out[key].append(m)
                time.sleep(8)
            log('%s: %d candidates' % (key, len(out[key])))
        json.dump(out, open(os.path.join(ROOT, 'tools', 'photos', 'candidates.json'), 'w'), indent=1)
    if cfg.get('pick'):
        os.makedirs(IMG_DIR, exist_ok=True)
        cr = os.path.join(IMG_DIR, 'credits.json')
        credits = json.load(open(cr)) if os.path.exists(cr) else {}
        for pid, title in cfg['pick'].items():
            old = credits.get(pid) or {}
            if old.get('title') == title and os.path.exists(os.path.join(IMG_DIR, old.get('file', ''))): continue
            try: m = info(title)
            except Exception as e: log('info failed %s: %s' % (title, e)); continue
            if not m['free']:
                log('SKIP %s: license %r is not free' % (title, m['license'])); continue
            ext = (os.path.splitext(urllib.parse.urlparse(m['thumb']).path)[1] or '.jpg').lower()
            m['file'] = pid + ext
            try:
                open(os.path.join(IMG_DIR, m['file']), 'wb').write(get(m['thumb'], True))
            except Exception as e: log('download failed %s: %s' % (title, e)); continue
            credits[pid] = m
            log('picked %s <- %s (%s)' % (pid, title, m['license']))
            time.sleep(8)
        json.dump(credits, open(os.path.join(IMG_DIR, 'credits.json'), 'w'), indent=1)
    open(os.path.join(ROOT, 'tools', 'photos', 'last-run.log'), 'w').write('\n'.join(LOG) + '\n')

if __name__ == '__main__':
    main()
