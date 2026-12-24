import re, urllib.request, urllib.error
UA={'User-Agent':'Mozilla/5.0 (compatible; finance-app-probe)','Accept-Language':'ru'}
def get(u,h=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**(h or {})}),timeout=40) as r:
            return r.status,r.headers.get('Content-Type',''),r.read().decode('utf-8','ignore')
    except urllib.error.HTTPError as e: return e.code,'',''
    except Exception as e: return 0,str(e),''
def ctx(t,pat,w=400,n=6):
    for m in list(re.finditer(pat,t))[:n]: print('  >>',re.sub(r'\s+',' ',t[max(0,m.start()-w//2):m.end()+w]))
def tables(t,n=2,cap=1500):
    for tb in re.findall(r'<table.*?</table>',t,flags=re.S)[:n]:
        print('  TABLE:',re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',tb))[:cap])
isin='UZ7005280001'
c,ct,t=get(f'https://uzse.uz/isu_infos/STK?isu_cd={isin}')
print('issuer page',c,len(t)); tables(t,3)
print('-- JS contexts'); ctx(t,r'trade_results/',500); ctx(t,r'(?:series|data)\s*:\s*\[',500,4); ctx(t,r'price_indices',300,2)
print('\n-- candidate endpoints')
for u in [f'https://uzse.uz/trade_results/?isu_cd={isin}',f'https://uzse.uz/trade_results/STK?isu_cd={isin}',
          f'https://uzse.uz/trade_results/{isin}',f'https://uzse.uz/trade_results.json?isu_cd={isin}',
          f'https://uzse.uz/trade_results/export_status',f'https://uzse.uz/price_indices/upi']:
    c,ct,b=get(u,{'X-Requested-With':'XMLHttpRequest','Accept':'application/json, text/javascript, */*'})
    print(u,'->',c,ct[:30],len(b)); print('   ',re.sub(r'\s+',' ',b)[:500] if 'json' in ct or len(b)<2000 else '')
    if c==200 and 'html' in ct: tables(b,2,1200)
print('\n-- dividends page'); c,ct,t=get('https://uzse.uz/dividends'); tables(t,2,1500)
print('\n-- bonds-uzs'); c,ct,t=get('https://uzse.uz/bonds-uzs'); tables(t,1,1200)
print('\n-- essential_facts'); c,ct,t=get('https://uzse.uz/corporate/documents/essential_facts'); tables(t,1,1200); ctx(t,r'\.pdf',300,3)
print('\n-- openinfo reports'); c,ct,t=get('https://openinfo.uz/ru/reports/'); 
ctx(t,r'(?:Отчёт|Отчет|Квартал|Годов)',300,5); print(' hrefs:',sorted(set(re.findall(r'href="(/ru/[^"]+)"',t)))[:40])
print('\nDONE')
