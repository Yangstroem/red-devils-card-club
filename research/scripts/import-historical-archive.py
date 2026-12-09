#!/usr/bin/env python3
"""Collect date-verified United photographs, keeping official season portraits first."""
import argparse,base64,concurrent.futures as futures,datetime as dt,gzip,hashlib,io,json,re,subprocess,threading,time,unicodedata,urllib.parse
from pathlib import Path
from lxml import html
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];KB=ROOT/'knowledge-base';BASE='https://www.sporting-heroes.net';RAW=KB/'raw/dated-archive';RAW.mkdir(exist_ok=True,parents=True)
PHOTO=KB/'raw/dated-archive-images';PHOTO.mkdir(exist_ok=True)
people=json.loads((KB/'people.json').read_text());cards=json.loads((KB/'cards.json').read_text());existing=json.loads((KB/'season-photo-curations.json').read_text());by_card={c['id']:c for c in cards};by_person={p['id']:p for p in people if 'player' in p['roles']}
anchors=json.loads((KB/'curations.json').read_text())['ratingAnchors'];priority=['ronaldo_cristiano','rooney_wayne','cantona_eric','beckham_david','giggs_ryan','scholes_paul','keane_roy','schmeichel_peter','robson_bryan','hughes_mark','bruce_steve','pallister_gary','irwin_denis','van_nistelrooy_ruud','ferdinand_rio','vidic_nemanja','van_der_sar_edwin','cole_andrew','yorke_dwight','sheringham_teddy','stam_jaap','neville_gary','solskjaer_ole_gunnar']
args=argparse.ArgumentParser();args.add_argument('--index',default=str(ROOT/'links.json'));args.add_argument('--limit',type=int,default=300);opt=args.parse_args()
def norm(s):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s.replace('ø','o').replace('æ','ae')).encode('ascii','ignore').decode().lower())
def text(el):return ' '.join(el.text_content().split())
def season(date):
 y,m,_=map(int,date.split('-'))
 if '2020-07-01'<=date<='2020-08-16':y=2019
 elif m<7:y-=1
 return str(y)+'-'+str(y+1)[2:]
def player_for(link):
 slug=re.search(r'/([^/]+)-\d+/',link).group(1);tokens=set(slug.split('-'));found=[]
 aliases={'andy-cole':'cole_andrew','david-may':'may_david','lee-martin':'martin_lee_01','paddy-mcnair':'mcnair_patrick','nani':'nani','anderson':'anderson_oliveira','manucho':'manucho','kleberson':'pereira_kleberson','chris-smalling':'smalling_chris','wes-brown':'brown_wesley','phil-bardsley':'bardsley_phillip','phil-neville':'neville_phillip','danny-higginbotham':'higginbotham_daniel','darren-fletcher':'fletcher_darren','darron-gibson':'gibson_darron'}
 if slug in aliases and aliases[slug] in by_person:return aliases[slug]
 for p in by_person.values():
  names=[p['englishName'],p.get('first','')+' '+p.get('last',''),*p.get('aliases',[])]
  if any(norm(n)==norm(slug) for n in names):found.append(p['id'])
 return found[0] if len(found)==1 else None
paused=threading.Event();lock=threading.Lock();last=0
def fetch(url,cache,limit=40):
 global last
 if cache.exists():return cache.read_bytes()
 if paused.is_set():raise RuntimeError('Source rate limited; paused')
 with lock:
  delay=.35-(time.monotonic()-last)
  if delay>0:time.sleep(delay)
  last=time.monotonic()
 temp=cache.with_suffix('.download')
 r=subprocess.run(['curl','-sSL','--compressed','--max-time',str(limit),'-A','Mozilla/5.0','-w','%{http_code}',url,'-o',str(temp)],capture_output=True,text=True)
 status=r.stdout[-3:]
 if status=='429':paused.set()
 if r.returncode or status!='200':
  temp.unlink(missing_ok=True);raise RuntimeError(f'HTTP {status}: {r.stderr[:100]}')
 temp.replace(cache);return cache.read_bytes()
def date_from(s):
 m=re.search(r'\b(\d{1,2}\s+[A-Za-z]+\s+(?:19|20)\d{2})',s)
 if not m:return None
 try:return dt.datetime.strptime(m[1],'%d %B %Y').date().isoformat()
 except ValueError:return None
def source_work(item):
 pid,url=item;key=re.search(r'_a(\d+)',url).group(1);cache=RAW/(key+'.html.gz')
 try:
  if cache.exists():raw=gzip.decompress(cache.read_bytes())
  else:
   candidate=RAW/(key+'.html');raw=fetch(BASE+url,candidate);cache.write_bytes(gzip.compress(raw));candidate.unlink()
  doc=html.fromstring(raw);h1=doc.xpath('//h1');main=doc.xpath('//a[contains(@id,"mainimgzoom")]');images=[]
  if not h1 or not main:raise ValueError('Missing photograph metadata')
  # Cross-check birth date wherever the archive supplies it.
  dob=by_person[pid]['birthDate'];flat=text(doc);birth=re.search(r'DATE OF BIRTH\s*([A-Za-z]+,?\s*\d{1,2}\s+[A-Za-z]+\s+\d{4})',flat)
  if birth:
   parsed=date_from(birth[1])
   if parsed and parsed!=dob:raise ValueError(f'Birth date mismatch {parsed} vs {dob}')
  title=main[0].get('title','');date=date_from(title)
  if date and date>='1986-11-06':
   images.append({'date':date,'url':BASE+main[0].get('href'),'sourceUrl':BASE+url,'basis':'photograph-caption'})
  for a in doc.xpath('//a[.//img[contains(@src,"recomended")]]'):
   href=a.get('href','');m=re.search(r'"([^\"]+)"',href)
   if not m or 'manchester-united' not in m[1]:continue
   holder=a.getparent().getparent();date=date_from(text(holder));img=a.xpath('.//img')[0]
   if date and date>='1986-11-06':images.append({'date':date,'url':BASE+img.get('src').replace('-recomended','-zoom'),'sourceUrl':BASE+m[1],'basis':'dated-chronology-caption','chronologyUrl':BASE+url})
  found=[]
  for im in images:
   s=season(im['date']);cid='p:'+pid+':'+s
   if cid not in by_card:continue
   if cid in existing and existing[cid]['status'] in ['season-roster','official-portrait','edition-portrait']:continue
   found.append({'cardId':cid,'personId':pid,'season':s,'takenDate':im['date'],'originalUrl':im['url'],'sourceUrl':im['sourceUrl'],'chronologyUrl':im.get('chronologyUrl'),'dateBasis':im['basis'],'credit':'George Herringshaw / sporting-heroes.net','provider':'Sporting Heroes 摄影档案','status':'dated-photo','kind':'match-photograph'})
  return {'personId':pid,'sourceUrl':BASE+url,'candidates':found}
 except Exception as e:return {'personId':pid,'sourceUrl':BASE+url,'error':str(e),'candidates':[]}
def image_work(row):
 key=re.search(r'/([0-9]+)-zoom',row['originalUrl']).group(1);path=PHOTO/(key+'.jpg')
 try:
  raw=fetch(row['originalUrl'],path,25);im=Image.open(io.BytesIO(raw));w,h=im.size
  if min(w,h)<180:raise ValueError('Too small')
  row.update({'rawFile':str(path.relative_to(ROOT)),'originalResolution':[w,h],'rawSha256':hashlib.sha256(raw).hexdigest()});return row
 except Exception as e:return {**row,'error':str(e)}
links=json.loads(Path(opt.index).read_text());matched=[];unmatched=[]
for url in links:
 pid=player_for(url)
 if pid:matched.append((pid,url))
 else:unmatched.append(url)
matched.sort(key=lambda item:(priority.index(item[0]) if item[0] in priority else 100,-max(c['rating'] for c in cards if c['personId']==item[0] and c['kind']=='player')))
matched=matched[:opt.limit]
print('DATED ARCHIVE',len(matched),'matched player pages;',len(unmatched),'unmatched directory entries',flush=True)
sources=[]
with futures.ThreadPoolExecutor(max_workers=3) as pool:
 for result in pool.map(source_work,matched):
  sources.append(result);print('SOURCE',result['personId'],len(result['candidates']),result.get('error',''),flush=True)
  (KB/'historical-archive-sources.json').write_text(json.dumps({'sources':sources,'unmatchedLinks':unmatched},ensure_ascii=False,indent=2)+'\n')
# One preferred photo per season; all metadata remains recorded.
selected={}
for item in sources:
 for row in item['candidates']:
  if row['cardId'] not in selected:selected[row['cardId']]=row
result=[]
with futures.ThreadPoolExecutor(max_workers=3) as pool:
 for row in pool.map(image_work,selected.values()):
  result.append(row)
  if len(result)%20==0:print('HISTORICAL IMAGES',len(result),'/',len(selected),flush=True)
  (KB/'historical-photo-candidates.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print('HISTORICAL COMPLETE',len(result),'season candidates;',sum('error' in r for r in result),'unavailable',flush=True)
