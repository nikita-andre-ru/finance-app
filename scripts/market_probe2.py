import re, sys, time, urllib.request, urllib.error
UA={'User-Agent':'Mozilla/5.0 (compatible; finance-app-probe)','Accept-Language':'ru'}
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40) as r:
            return r.status,r.headers.get('Content-Type',''),r.read().decode('utf-8','ignore')
    except urllib.error.HTTPError as e: return e.code,'',''
    except Exception as e: return 0,str(e),''
def clean(t):
    t=re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)
    return re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t))
def show(u,n=1800,pat=None):
    c,ct,t=get(u); print(f'\n=== {u}\n status={c} {ct[:30]} bytes={len(t)}')
    if c!=200: return t
    if pat:
        for m in list(re.finditer(pat,t,re.I))[:15]:
            s=max(0,m.start()-150); print('  ..',re.sub(r'\s+',' ',t[s:m.end()+250]))
    else: print(' text:',clean(t)[:n])
    return t
isin='UZ7005280001'
t=show(f'https://uzse.uz/isu_infos/STK?isu_cd={isin}',3000)
# ищем JSON/ajax/graph endpoints и таблицы сделок
for m in sorted(set(re.findall(r'["\'](/[a-z_/]*(?:json|ajax|chart|graph|trade|deal|price|history)[a-z_/?=&0-9A-Z.]*)["\']',t,re.I)))[:40]: print('  endpoint?',m)
print('  has <table>:',t.count('<table'),' highcharts/chart:',len(re.findall(r'Highcharts|chart',t,re.I)))
for u in ['https://uzse.uz/trade_results','https://uzse.uz/asking_prices','https://uzse.uz/dividends','https://uzse.uz/analytics/',
          'https://uzse.uz/boards/results/list/','https://uzse.uz/corporate/documents/essential_facts','https://uzse.uz/corporate/documents/dividends',
          'https://uzse.uz/bonds-uzs','https://uzse.uz/abouts/itogitorg/','https://uzse.uz/exchange/archival_rates']:
    show(u,1500)
print('\n######## OPENINFO')
t=show('https://openinfo.uz/ru/reports/',1500)
for m in sorted(set(re.findall(r'(?:https?://[^"\'\s]*)?/(?:api|_next/data)[^"\'\s<>]*',t)))[:30]: print('  api?',m)
for m in sorted(set(re.findall(r'https?://[a-z0-9.-]*(?:openinfo|api)[a-z0-9./_-]*',t)))[:30]: print('  host?',m)
for u in ['https://openinfo.uz/ru/search/?q=Кварц','https://api.openinfo.uz/','https://openinfo.uz/ru/disclosure/']:
    show(u,800)
print('\n######## CBU')
c,ct,t=get('https://cbu.uz/ru/monetary-policy/refinancing-rate/'); print(clean(t)[:100]); 
for m in list(re.finditer(r'(\d{1,2}[.,]\d{1,2}\s?%|\d{2}\.\d{2}\.\d{4})',clean(t)))[:12]: print('  ',m.group(0))
print('DONE')
