#!/usr/bin/env python3
"""Разовая диагностика: какие данные по рынку Узбекистана доступны с серверов GitHub.
Ничего не пишет в базу — только печатает отчёт в лог."""
import re, sys, time, urllib.request, urllib.error

UA = {'User-Agent': 'Mozilla/5.0 (compatible; finance-app-probe)', 'Accept-Language': 'ru'}

def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.status, r.headers.get('Content-Type', ''), r.read()
        except urllib.error.HTTPError as e:
            return e.code, '', b''
        except Exception as e:
            err = str(e)
            time.sleep(2 * (i + 1))
    return 0, err, b''

def text(b):
    return b.decode('utf-8', 'ignore')

KEYS = re.compile(r'(histor|trade|deal|result|dividend|report|financ|fact|isu_|bond|chart|volume|quote|market|stat|export|\.xlsx|\.csv|api)', re.I)

def links(html, base):
    out = set()
    for m in re.finditer(r'href="([^"#]+)"', html):
        u = m.group(1)
        if u.startswith('//'): u = 'https:' + u
        elif u.startswith('/'): u = base + u
        elif not u.startswith('http'): continue
        out.add(u)
    return sorted(out)

def probe(url, show=0, base=None, filt=True):
    code, ct, body = get(url)
    t = text(body)
    print(f'\n=== {url}\n  status={code} type={ct[:40]} bytes={len(body)}')
    if code != 200: return t
    if show: print('  head:', re.sub(r'\s+', ' ', re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S))[:show])
    if base:
        ls = [l for l in links(t, base) if (not filt or KEYS.search(l)) and base.split('//')[1].split('/')[0] in l]
        print(f'  links ({len(ls)}):')
        for l in ls[:60]: print('   ', l)
    return t

print('########## UZSE ##########')
home = probe('https://uzse.uz/', 400, 'https://uzse.uz')
stk = probe('https://uzse.uz/isu_infos/STK/', 0, 'https://uzse.uz')
# страница одного эмитента
m = re.search(r'(/isu_infos/STK\?isu_cd=[A-Z0-9]+|/isu_infos/STK/[^"\']*isu_cd=[A-Z0-9]+)', stk)
isin = re.search(r'isu_cd=([A-Z0-9]{12})', stk)
if isin:
    for u in (f'https://uzse.uz/isu_infos/STK?isu_cd={isin.group(1)}', f'https://uzse.uz/isu_infos/STK?isu_cd={isin.group(1)}&locale=ru'):
        probe(u, 1500, 'https://uzse.uz', filt=False)
for u in ('https://uzse.uz/trade_results', 'https://uzse.uz/trade_results/STK', 'https://uzse.uz/stock_exchange_results',
          'https://uzse.uz/market_stat', 'https://uzse.uz/dividends', 'https://uzse.uz/isu_infos/BND/',
          'https://uzse.uz/news', 'https://uzse.uz/reports'):
    probe(u, 300, 'https://uzse.uz')

print('\n########## OPENINFO ##########')
for u in ('https://openinfo.uz/ru/', 'https://openinfo.uz/ru/reports/', 'https://openinfo.uz/ru/facts/', 'https://openinfo.uz/ru/search/',
          'https://new.openinfo.uz/', 'https://openinfo.uz/api/', 'https://openinfo.uz/ru/issuers/'):
    probe(u, 400, 'https://openinfo.uz' if 'new.' not in u else 'https://new.openinfo.uz')

print('\n########## MACRO ##########')
probe('https://cbu.uz/ru/', 200, 'https://cbu.uz')
probe('https://cbu.uz/ru/monetary-policy/refinancing-rate/', 300)
probe('https://cbu.uz/ru/arkhiv-kursov-valyut/json/', 300)
probe('https://cbu.uz/oz/arkhiv-kursov-valyut/json/', 300)
print('\nDONE')
