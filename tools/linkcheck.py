#!/usr/bin/env python3
"""동네픽 링크 검사: 앱에 들어간 바깥 링크가 열리는지 확인해요.
결과: ok(열림) / broken(404·410·주소 없음 → 빼야 함) / unknown(사이트가 자동 접속을 막아 확인 못 함 → 사람이 브라우저로 확인)
쓰는 법: python3 tools/linkcheck.py  (저장소 맨 위에서) → tools/linkcheck-report.json"""
import re, json, glob, os, sys, ssl, urllib.request, urllib.error, concurrent.futures as cf
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ['index.html', 'preview.html'] + sorted(glob.glob(os.path.join(ROOT, 'pk', '*.json'))) + sorted(glob.glob(os.path.join(ROOT, 'data', '*.json')))
URL = re.compile(r'https?://[^\s"\'<>`\\]+')
SKIP = ('${', 'google.com/maps', 'maps.googleapis', 'googleusercontent', 'gstatic', 'supabase.co', 'yeonhoso036-max.github.io', 'raw.githubusercontent',
        'cdn.jsdelivr.net', 'cdnjs.cloudflare.com', 'fonts.googleapis', 'fonts.gstatic', 'apis.data.go.kr', 'www.w3.org', 'upload.wikimedia.org/wikipedia/commons/thumb',
        'tile.openstreetmap', 'youtube-nocookie.com/embed', 'img.youtube.com', 'i.ytimg.com', 'example.com', 'api.met.no', 'open.er-api.com', 'unpkg.com', 'youtube-nocookie.com')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
def collect():
    found = {}
    for f in FILES:
        p = f if os.path.isabs(f) else os.path.join(ROOT, f)
        if not os.path.exists(p): continue
        t = open(p, encoding='utf-8', errors='ignore').read()
        for u in URL.findall(t):
            u = u.rstrip('.,;:]}').replace('&amp;', '&')
            while u.endswith(')') and u.count(')') > u.count('('): u = u[:-1]
            u = u.rstrip('.,;:]}')
            if '…' in u: continue
            if any(s in u for s in SKIP) or len(u) < 12: continue
            found.setdefault(u, set()).add(os.path.relpath(p, ROOT))
    return found
def check(u):
    ctx = ssl.create_default_context()
    for method in ('HEAD', 'GET'):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, method=method, headers={'User-Agent': UA, 'Accept-Language': 'ko,en;q=0.8', 'Accept': 'text/html,*/*'}), timeout=20, context=ctx)
            code, final = r.status, r.geturl()
            if code == 202 or code == 432 or 'challenge' in (r.headers.get('cf-mitigated') or ''): return ('unknown', code, final)
            if re.search(r'/(404|not-found|page-not-found|error)(\.html)?/?$', final, re.I): return ('broken', code, final)
            return ('ok', code, final)
        except urllib.error.HTTPError as e:
            if e.code in (404, 410): return ('broken', e.code, u)
            if method == 'HEAD' and e.code in (403, 405, 400, 429, 432, 501, 503): continue
            if e.code == 429 and 'wikimedia' in u:
                import time; time.sleep(3); continue
            if e.code in (401, 403, 429, 432, 503) or e.headers.get('cf-mitigated'): return ('unknown', e.code, u)
            return ('broken' if e.code >= 400 and e.code < 500 else 'unknown', e.code, u)
        except Exception as e:
            msg = str(e)
            if 'Name or service not known' in msg or '502 Bad Gateway' in msg or 'nodename nor servname' in msg or 'getaddrinfo' in msg: return ('broken', 'dns', u)
            if method == 'HEAD': continue
            return ('unknown', msg[:60], u)
    return ('unknown', '?', u)
if __name__ == '__main__':
    found = collect()
    with cf.ThreadPoolExecutor(6) as ex:
        res = dict(zip(found, ex.map(check, found)))
    rep = {'checked': len(res), 'ok': [], 'broken': [], 'unknown': []}
    for u, (st, code, final) in sorted(res.items()):
        rep[st].append({'url': u, 'code': code, 'final': final, 'in': sorted(found[u])})
    out = os.path.join(ROOT, 'tools', 'linkcheck-report.json')
    json.dump({k: (v if k == 'checked' else v) for k, v in rep.items()}, open(out, 'w'), ensure_ascii=False, indent=1)
    print(f"검사 {rep['checked']}개 · 열림 {len(rep['ok'])} · 깨짐 {len(rep['broken'])} · 확인 못 함 {len(rep['unknown'])}")
    for x in rep['broken']: print('  ✗', x['code'], x['url'], x['in'])
    for x in rep['unknown']: print('  ?', x['code'], x['url'][:100])
    sys.exit(1 if rep['broken'] else 0)
