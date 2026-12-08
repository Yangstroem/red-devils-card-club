#!/usr/bin/env python3
"""Find dated, attributed United photos; no upload-date or undated fallbacks."""
import concurrent.futures as futures
import datetime as dt
import html,json,re,time,unicodedata,urllib.parse,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
INPUT=ROOT/'photo-people.json';OUT=ROOT/'photo-output';OUT.mkdir(exist_ok=True)
(OUT/'images').mkdir(exist_ok=True);(OUT/'sources').mkdir(exist_ok=True)
UA='RedDevilsCardClub/2.1 (Manchester United historical season-photo attribution; public fan project)'

def plain(s):return html.unescape(re.sub('<[^>]*>',' ',s or '')).strip()
def norm(s):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())
def fetch(url):
 for i in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=25) as r:return r.read()
  except Exception:
   if i==2:raise
   time.sleep(1+i)
def season(date):
 y,m,d=map(int,date.split('-'))
 if '2020-07-01'<=date<='2020-08-16':y=2019
 elif m<7:y-=1
 return str(y)+'-'+str(y+1)[2:]
def work(person):
 key=person['id'];cache=OUT/'sources'/(key+'.json')
 try:
  if cache.exists():query=json.loads(cache.read_text())
  else:
   args={'action':'query','format':'json','generator':'search','gsrsearch':'intitle:"'+person['name']+'" "Manchester United"','gsrnamespace':6,'gsrlimit':50,'prop':'imageinfo','iiprop':'url|size|extmetadata','iiurlwidth':480,'maxlag':5}
   query=json.loads(fetch('https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(args)));cache.write_text(json.dumps(query,ensure_ascii=False))
  if query.get('error'):raise ValueError(str(query['error']))
  found={}
  for page in query.get('query',{}).get('pages',{}).values():
   title=page['title'];info=page.get('imageinfo',[{}])[0];meta=info.get('extmetadata',{})
   value=lambda k:plain(meta.get(k,{}).get('value',''))
   date=re.search(r'\b((?:19|20)\d{2}-\d{2}-\d{2})\b',value('DateTimeOriginal'))
   if not date:continue
   date=date[1];s=season(date)
   if s not in person['seasons']:continue
   description=value('ImageDescription');context=title+' '+description
   if not re.search(r'Manchester[ _]United|Man[ _]Utd|Old[ _]Trafford',context,re.I):continue
   if norm(person['name']) not in norm(title):continue
   # Prefer a solo portrait or close crop, avoiding panoramic/team photographs.
   width,height=info.get('width',0),info.get('height',0)
   if height<250 or width<200 or width/height>1.05:continue
   if re.search(r'\band\b|\bvs\b|\bteam\b|\bwith\b',title,re.I):continue
   license=value('LicenseShortName');artist=value('Artist')
   if not license or not artist or not info.get('thumburl'):continue
   score=abs(width/height-.74)
   row={'cardId':'p:'+key+':'+s,'personId':key,'season':s,'takenDate':date,'sourceUrl':info.get('descriptionurl','https://commons.wikimedia.org/wiki/'+urllib.parse.quote(title)),'originalUrl':info['url'],'downloadUrl':info['thumburl'],'title':title,'description':description,'author':artist,'license':license,'licenseUrl':value('LicenseUrl'),'score':score,'provider':'Wikimedia Commons','status':'dated-candidate'}
   if s not in found or score<found[s]['score']:found[s]=row
  results=[]
  for row in found.values():
   name=row['cardId'].replace(':','__')+'.image';path=OUT/'images'/name
   try:
    if not path.exists():path.write_bytes(fetch(row['downloadUrl']))
    row['file']='images/'+name;results.append(row)
   except Exception as e:row['error']=str(e)
  print('PHOTOS',key,len(results),flush=True)
  return {'id':key,'photos':results}
 except Exception as e:
  print('SOURCE UNAVAILABLE',key,str(e),flush=True);return {'id':key,'photos':[],'error':str(e)}

def main():
 people=json.loads(INPUT.read_text());result=[]
 with futures.ThreadPoolExecutor(max_workers=2) as pool:
  for r in pool.map(work,people):
   result.append(r);(OUT/'season-photo-candidates.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
 print('TOTAL',sum(len(r['photos']) for r in result),'dated candidates',flush=True)
if __name__=='__main__':main()
