#!/usr/bin/env python3
"""Тянет справочник и котировки с uzse.uz (акции STK и облигации BND) и кладёт в Supabase:
fin_docs: col='quotes', id='uzse', data={updated, source, items:[...]}
Источник: https://uzse.uz (по условиям сайта при использовании нужна ссылка на www.uzse.uz)."""
import html as htmllib
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone

SB_URL = 'https://eoumitbupghzhmhmknye.supabase.co'
SB_KEY = 'sb_publishable_yjOIydvRrk2PVQm92WmaLQ_FU1VR4Uy'
PAGES = [('STK', 'https://uzse.uz/isu_infos/STK/'), ('BND', 'https://uzse.uz/isu_infos/BND/')]
UA = 'Mozilla/5.0 (compatible; finance-app-quotes/1.0; personal use)'


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ru,en;q=0.8'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode('utf-8', 'replace')


def num(s):
    if s is None:
        return None
    t = re.sub(r'[^\d.,\-]', '', s.replace('\xa0', ' '))
    t = t.replace(',', '')
    try:
        return float(t)
    except ValueError:
        return None


def strip_tags(h):
    h = re.sub(r'(?is)<(script|style).*?</\1>', ' ', h)
    h = re.sub(r'(?s)<[^>]+>', ' ', h)
    return re.sub(r'\s+', ' ', htmllib.unescape(h)).strip()


def parse(kind, page):
    # режем страницу по ссылкам на бумаги (isu_cd=ISIN)
    anchors = [m for m in re.finditer(r'<a\b[^>]*href="([^"]*isu_cd=([A-Z0-9]{12})[^"]*)"[^>]*>(.*?)</a>', page, re.S)
               if f'/isu_infos/{kind}' in m.group(1) or f'isu_infos/{kind}' in m.group(1)]
    items = {}
    for i, m in enumerate(anchors):
        isin = m.group(2)
        link_text = strip_tags(m.group(3))
        end = anchors[i + 1].start() if i + 1 < len(anchors) else len(page)
        chunk = strip_tags(page[m.end():end])
        tm = re.match(r'^(\S+)\s*<\s*(.+?)\s*>?$', link_text) or re.match(r'^(\S+)\s+(.+)$', link_text)
        ticker = (tm.group(1) if tm else link_text).strip()
        name = re.sub(r'\s+', ' ', re.sub(r'[()<>]', ' ', tm.group(2) if tm else '')).strip()
        close = re.search(r'Цена закрытия\s*:?\s*([\d\s\xa0.,]+)', chunk)
        dt = re.search(r'Дата последней сделки\s*:?\s*(\d{2})\.(\d{2})\.(\d{4})', chunk)
        last = re.search(r'Цена последн\w*\s+сделки\s*:?\s*([\d\s\xa0.,]+)', chunk)
        rec = {
            'isin': isin, 'ticker': ticker, 'name': name, 'kind': kind,
            'close': num(close.group(1)) if close else None,
            'last': num(last.group(1)) if last else None,
            'date': f'{dt.group(3)}-{dt.group(2)}-{dt.group(1)}' if dt else None,
        }
        old = items.get(isin)
        score = sum(v is not None and v != '' for v in rec.values())
        if not old or score > old[0]:
            items[isin] = (score, rec)
    return [v[1] for v in items.values()]


def sb_upsert(doc_id, data):
    body = json.dumps({'col': 'quotes', 'id': doc_id, 'data': data}, ensure_ascii=False).encode()
    req = urllib.request.Request(
        f'{SB_URL}/rest/v1/fin_docs', data=body, method='POST',
        headers={'apikey': SB_KEY, 'Authorization': f'Bearer {SB_KEY}', 'Content-Type': 'application/json',
                 'Prefer': 'resolution=merge-duplicates,return=minimal'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.status


def main():
    allitems = []
    for kind, url in PAGES:
        page = fetch(url)
        items = parse(kind, page)
        print(f'{kind}: {len(page)} bytes, parsed {len(items)} items')
        hrefs = sorted({re.sub(r'isu_cd=[A-Z0-9]+', 'isu_cd=*', h) for h in re.findall(r'href="([^"]*isu_cd=[^"]*)"', page)})
        print('  href patterns:', hrefs[:8])
        if not items:
            print('--- TEXT SAMPLE ---')
            print(strip_tags(page)[:1500])
            print('--- RAW SAMPLE ---')
            print(page[:1500])
        for it in items[:5]:
            print('  ', it)
        seen = {x['isin'] for x in allitems}
        allitems += [x for x in items if x['isin'] not in seen]
    if len(allitems) < 5:
        print('Слишком мало данных, в базу не пишу')
        sys.exit(1)
    data = {'updated': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'source': 'https://uzse.uz', 'items': allitems}
    print('supabase status:', sb_upsert('uzse', data))


if __name__ == '__main__':
    main()
