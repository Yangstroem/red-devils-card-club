#!/usr/bin/env python3
"""Fetch a bounded, prioritized set of public, dated football photograph sources."""
import json,re,time,urllib.request,urllib.parse,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'historical-output';OUT.mkdir(exist_ok=True)
(OUT/'images').mkdir(exist_ok=True);(OUT/'sources').mkdir(exist_ok=True)
UA='Mozilla/5.0 (compatible; RedDevilsCardClub/2.3; historical photo attribution)'
records=[];errors=[];blocked=set()
def fetch(url):
 host=urllib.parse.urlparse(url).hostname
 if host in blocked:raise RuntimeError('source rate limited')
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=15) as r:return r.read(8000000)
 except urllib.error.HTTPError as e:
  if e.code==429:blocked.add(host)
  raise
probes={
 'uefa-ronaldo08':'https://img.uefa.com/imgml/TP/players/1/2008/324x324/63706.jpg',
 'uefa-rooney10':'https://img.uefa.com/imgml/TP/players/1/2010/324x324/63711.jpg',
 'uefa-squad1999':'https://www.uefa.com/uefachampionsleague/history/seasons/1999/clubs/52682--man-utd/squad/',
 'uefa-squad2008':'https://www.uefa.com/uefachampionsleague/history/seasons/2008/clubs/52682--man-utd/squad/',
 'uefa-api2008':'https://comp.uefa.com/v2/teams/52682/players?competitionId=1&seasonYear=2008',
}
for key,url in probes.items():
 try:
  data=fetch(url);(OUT/'sources'/(key+('.jpg' if key.startswith('uefa-ronaldo') or key.startswith('uefa-rooney') else '.html'))).write_bytes(data);print('OFFICIAL',key,len(data),flush=True)
 except Exception as e:errors.append({'key':key,'url':url,'error':str(e)});print('UNAVAILABLE',key,str(e),flush=True)
inputs=json.loads((ROOT/'historical-input.json').read_text())
for row in inputs:
 if 'commons.wikimedia.org' in blocked:break
 args={'action':'query','format':'json','generator':'search','gsrsearch':row['query'],'gsrnamespace':6,'gsrlimit':20,'prop':'imageinfo','iiprop':'url|size|extmetadata','iiurlwidth':800,'maxlag':5}
 url='https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(args)
 try:
  time.sleep(1.5);data=fetch(url);query=json.loads(data);(OUT/'sources'/(row['key']+'.json')).write_bytes(data)
  count=0
  for page in query.get('query',{}).get('pages',{}).values():
   info=page.get('imageinfo',[{}])[0];meta=info.get('extmetadata',{});date=meta.get('DateTimeOriginal',{}).get('value','');m=re.search(r'\b((?:19|20)\d{2}-\d{2}-\d{2})\b',date)
   if not m:continue
   date=m[1]
   if not row['from']<=date<=row['to']:continue
   if not info.get('thumburl') or not meta.get('LicenseShortName') or not meta.get('Artist'):continue
   key=str(page['pageid']);path=OUT/'images'/(key+'.image')
   try:
    if not path.exists():path.write_bytes(fetch(info['thumburl']))
    records.append({'personId':row['personId'],'season':row['season'],'title':page['title'],'takenDate':date,'imageinfo':info,'file':'images/'+path.name});count+=1
   except Exception as e:errors.append({'key':key,'url':info['thumburl'],'error':str(e)})
  print('HISTORY',row['key'],count,'dated files',flush=True)
 except Exception as e:errors.append({'key':row['key'],'url':url,'error':str(e)});print('UNAVAILABLE',row['key'],str(e),flush=True)
 (OUT/'historical-photos.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
(OUT/'historical-photos.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
(OUT/'errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2))
print('TOTAL',len(records),'dated photographs',flush=True)
