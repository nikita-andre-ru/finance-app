#!/usr/bin/env python3
"""Сбор рыночных данных UZSE для анализа: дневная история (цена закрытия, кол-во, объём) по каждой бумаге
-> Supabase fin_docs {col:'market', id:'uzse_hist'}. Метрики считает аналитик (агент Claude) и приложение.
Запуск: 14 и 28 числа (см. .github/workflows/market.yml) и вручную."""
import html as H, json, re, sys, time, urllib.request
from datetime import date, datetime, timedelta, timezone

SB = 'https://eoumitbupghzhmhmknye.supabase.co'
KEY = 'sb_publishable_yjOIydvRrk2PVQm92WmaLQ_FU1VR4Uy'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; finance-app-market/1.0; personal use)', 'Accept-Language': 'ru'}
KEEP_DAYS = 200

def get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:
            last = e; time.sleep(3 * (i + 1))
    raise last

def sb_get(col, id_):
    req = urllib.request.Request(f'{SB}/rest/v1/fin_docs?col=eq.{col}&id=eq.{id_}&select=data',
                                 headers={'apikey': KEY, 'Authorization': f'Bearer {KEY}'})
    with urllib.request.urlopen(req, timeout=40) as r:
        j = json.load(r)
    return j[0]['data'] if j else None

def sb_put(col, id_, data):
    body = json.dumps({'col': col, 'id': id_, 'data': data}, ensure_ascii=False).encode()
    req = urllib.request.Request(f'{SB}/rest/v1/fin_docs', data=body, method='POST',
        headers={'apikey': KEY, 'Authorization': f'Bearer {KEY}', 'Content-Type': 'application/json',
                 'Prefer': 'resolution=merge-duplicates,return=minimal'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status

def num(s):
    t = re.sub(r'[^\d.\-]', '', s.replace(',', ''))
    try: return float(t)
    except ValueError: return None

def cells(row):
    return [re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', c))).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row, re.S)]

def daily(page):
    for tb in re.findall(r'<table.*?</table>', page, re.S):
        rows = re.findall(r'<tr.*?</tr>', tb, re.S)
        if not rows: continue
        h = ' '.join(cells(rows[0]))
        if 'Дата' in h and 'закрыт' in h:
            out = []
            for r in rows[1:]:
                c = cells(r)
                m = re.match(r'(\d{2})\.(\d{2})\.(\d{4})', c[0]) if c else None
                if not m or len(c) < 5: continue
                out.append([f'{m[3]}-{m[2]}-{m[1]}', num(c[1]), int(num(c[3]) or 0), round(num(c[4]) or 0, 2)])
            return out
    return []

def main():
    q = sb_get('quotes', 'uzse')
    if not q: sys.exit('нет quotes/uzse')
    old = sb_get('market', 'uzse_hist') or {'items': {}}
    hist = old.get('items', {})
    cut = (date.today() - timedelta(days=KEEP_DAYS)).isoformat()
    n_ok = n_fail = 0
    for it in q['items']:
        kind, isin = it['kind'], it['isin']
        try:
            page = get(f'https://uzse.uz/isu_infos/{kind}?isu_cd={isin}')
            rows = daily(page)
        except Exception as e:
            print('FAIL', isin, repr(e)); n_fail += 1; continue
        merged = {r[0]: r for r in hist.get(isin, {}).get('d', [])}
        for r in rows: merged[r[0]] = r
        d = sorted((r for r in merged.values() if r[0] >= cut), key=lambda r: r[0])
        hist[isin] = {'kind': kind, 'name': it.get('name'), 'ticker': it.get('ticker'), 'd': d}
        n_ok += 1
        time.sleep(0.4)
    data = {'updated': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'source': 'uzse.uz',
            'cols': ['date', 'close', 'qty', 'volume'], 'items': hist}
    print(f'ok={n_ok} fail={n_fail} with_history={sum(1 for v in hist.values() if v["d"])}')
    print('supabase status:', sb_put('market', 'uzse_hist', data))

main()
