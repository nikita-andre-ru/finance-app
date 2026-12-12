#!/usr/bin/env python3
"""Тянет справочник и котировки с uzse.uz (акции STK и облигации BND) и кладёт в Supabase:
fin_docs: col='quotes', id='uzse', data={updated, source, items:[...]}
Источник: https://uzse.uz (по условиям сайта при использовании нужна ссылка на www.uzse.uz)."""
import html as htmllib
import io
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timedelta, timezone

SB_URL = 'https://eoumitbupghzhmhmknye.supabase.co'
SB_KEY = 'sb_publishable_yjOIydvRrk2PVQm92WmaLQ_FU1VR4Uy'
PAGES = [('STK', 'https://uzse.uz/isu_infos/STK/')]
# Таблица облигаций на странице грузится скриптом, поэтому берём выгрузку XLSX
BOND_XLSX = [('UZS', 'https://uzse.uz/bonds-uzs.xlsx?locale=ru'), ('USD', 'https://uzse.uz/bonds-usd.xlsx?locale=ru')]
UA = 'Mozilla/5.0 (compatible; finance-app-quotes/1.0; personal use)'


def _get(url, timeout, accept_lang=True):
    import time
    last = None
    for attempt in range(1, 5):  # сайт иногда не отвечает — повторяем
        try:
            headers = {'User-Agent': UA}
            if accept_lang:
                headers['Accept-Language'] = 'ru,en;q=0.8'
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            print(f'  попытка {attempt} не удалась для {url}: {e!r}')
            time.sleep(5 * attempt)
    raise last


def fetch(url):
    return _get(url, 30).decode('utf-8', 'replace')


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


def fetch_bytes(url):
    return _get(url, 40, False)


def read_xlsx(data):
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    z = zipfile.ZipFile(io.BytesIO(data))
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall(ns + 'si'):
            ss.append(''.join(t.text or '' for t in si.iter(ns + 't')))
    sheet = sorted(n for n in z.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml$', n))[0]
    rows = []
    for r in ET.fromstring(z.read(sheet)).iter(ns + 'row'):
        row = {}
        for c in r.findall(ns + 'c'):
            col = re.match(r'[A-Z]+', c.get('r')).group(0)
            t, v = c.get('t'), c.find(ns + 'v')
            if t == 's' and v is not None:
                val = ss[int(v.text)]
            elif t == 'inlineStr':
                val = ''.join(x.text or '' for x in c.iter(ns + 't'))
            else:
                val = v.text if v is not None else None
            row[col] = val
        rows.append(row)
    return rows


def xl_date(v):
    if v is None:
        return None
    try:
        f = float(v)
        if f > 20000:
            return (date(1899, 12, 30) + timedelta(days=int(f))).isoformat()
    except ValueError:
        pass
    m = re.match(r'(\d{2})\.(\d{2})\.(\d{4})', str(v))
    return f'{m.group(3)}-{m.group(2)}-{m.group(1)}' if m else str(v)


def parse_bonds(cur, data):
    rows = read_xlsx(data)
    hdr_i = next((i for i, r in enumerate(rows) if any((x or '').strip().upper() == 'ISIN' for x in r.values())), None)
    if hdr_i is None:
        print('  нет строки заголовков с ISIN; первые строки:', rows[:3])
        return []
    hdr = {col: (txt or '').strip().lower() for col, txt in rows[hdr_i].items()}
    print('  заголовки:', hdr)

    def pick(r, *keys):
        for col, name in hdr.items():
            if any(k in name for k in keys):
                return r.get(col)
        return None
    out = []
    for r in rows[hdr_i + 1:]:
        isin = (pick(r, 'isin') or '').strip()
        if not re.match(r'^[A-Z0-9]{12}$', isin):
            continue
        out.append({
            'isin': isin, 'ticker': (pick(r, 'тикер') or '').strip(), 'name': re.sub(r'\s+', ' ', re.sub(r'[<>]', ' ', pick(r, 'эмитент') or '')).strip(),
            'kind': 'BND', 'currency': cur, 'face': num(pick(r, 'номинал')), 'coupon': num(pick(r, 'купон')),
            'maturity': xl_date(pick(r, 'погашения')), 'status': (pick(r, 'статус') or '').strip(),
            'close': None, 'last': None, 'date': None,
        })
    return out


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
        try:
            page = fetch(url)
        except Exception as e:
            print(f'{kind}: не удалось загрузить: {e!r}')
            continue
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
    for cur, url in BOND_XLSX:
        try:
            items = parse_bonds(cur, fetch_bytes(url))
        except Exception as e:  # не роняем всё из-за облигаций
            print(f'BND {cur}: ошибка {e!r}')
            continue
        print(f'BND {cur}: parsed {len(items)} items')
        for it in items[:3]:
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
