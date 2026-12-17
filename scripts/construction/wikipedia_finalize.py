import csv,json,os,re,unicodedata
csv.field_size_limit(10**9)
D=os.environ['HOME']+'/mnt/Great Sioux Nation/data/'
W=list(csv.DictReader(open('/tmp/wx/wiki_dedup.csv',encoding='utf-8')))
G=json.load(open('/tmp/wx/wiki_geo.json'))
EXTRA_MATCH={'Kidder fight':['1039'],"Battle of Solomon's Fork":['334'],'Bloody Island massacre':['237'],'Battle of Bear Paw':['1655']}
DATEFIX={'White massacre':('1849','10','','month; the article gives October 18, 27 and 28')}
def slug(t):
    s=unicodedata.normalize('NFKD',t).encode('ascii','ignore').decode().lower()
    return 'w-'+re.sub(r'[^a-z0-9]+','-',s).strip('-')
def force(w):
    t=' '.join([w['settler'],w['side1'],w['side2']])
    f=[]
    if re.search(r'United States Army|U\.S\. Army|Dragoons|United States Navy|U\.S\. Navy',t): f.append('regular')
    if re.search(r'Volunteers?\b',t): f.append('volunteer')
    if re.search(r'militia|Rangers',t,re.I): f.append('militia')
    if re.search(r'settlers|civilians|Civilian|prospectors|families|Ranchers|Cowboys|American citizens|freight train|emigrants',t): f.append('civilian')
    return f
def rng(a,b):
    a=a.replace('.0',''); b=b.replace('.0','')
    if not a and not b: return ''
    if a==b or not b: return a
    if not a: return b
    return f'{a}–{b}'
rows=[]
for w in W:
    t=w['title']
    s=w['start']; y,m,d=s[:4],(s[5:7].lstrip('0') if len(s)>=7 else ''),(s[8:10].lstrip('0') if len(s)>=10 else '')
    basis='start date in the article' if d else 'year in the article'
    if not d and t not in DATEFIX:
        M='January February March April May June July August September October November December'.split()
        mm=re.search(r'\b('+'|'.join(M)+r') (\d{1,2}),? '+y+r'\b',w['lead']) or re.search(r'\b(\d{1,2})(?:[–-]\d{1,2})? ('+'|'.join(M)+r'),? (?:in )?'+y+r'\b',w['lead'])
        if mm:
            a,b=mm.groups(); mon,day=(a,b) if a in M else (b,a)
            m,d,basis=str(M.index(mon)+1),day,'date in the article’s lead'
    if t in DATEFIX: y,m,d,basis=DATEFIX[t]
    match=(w['match'].split(';') if w['match'] else [])+EXTRA_MATCH.get(t,[])
    lat=lon=u=src=''; status=''
    cite=f"Wikipedia, “{t}”, {w['url']}"
    if match: status='merged with '+', '.join(match)
    elif w['lat']:
        lat,lon=round(float(w['lat']),4),round(float(w['lon']),4)
        dim=float(w['dim']) if w['dim'] else 0
        u=max(1,round(dim/1000)) if dim else 5
        src=cite+' (article coordinates)'; status='not in Heitman or Sheridan'
    elif t in G['located']:
        g=G['located'][t]; lat,lon,u=g['lat'],g['lon'],g['u']
        src=f"{cite} (place: {g['place_note']}); {g['gnis']}"; status='not in Heitman or Sheridan'
    else:
        src='not found'; status='not in Heitman or Sheridan'
    rows.append(dict(wikipedia_id=slug(t),title=t,url=w['url'],wikidata=w['qid'],year=y,month=m,day=d,date_basis=basis,start_date=w['start'],end_date=w['end'],
      place_as_printed=w['place'].strip(),indigenous_side=w['indig'],other_side=w['settler'],belligerents=' / '.join(filter(None,[w['settler'],w['side1'],w['side2']])),force=';'.join(force(w)) or 'not stated',
      indigenous_killed=rng(w['indigenous_killed_min'],w['indigenous_killed_max']),indigenous_wounded=rng(w['indigenous_wounded_min'],w['indigenous_wounded_max']),indigenous_captured=rng(w['indigenous_captured_min'],w['indigenous_captured_max']),
      other_killed=rng(w['settler_killed_min'],w['settler_killed_max']),other_wounded=rng(w['settler_wounded_min'],w['settler_wounded_max']),other_captured=rng(w['settler_captured_min'],w['settler_captured_max']),
      match_status=status,matched_row_ids=';'.join(match),latitude=lat,longitude=lon,uncertainty_km=u,location_source=src,lead=w['lead']))
ids=[r['wikipedia_id'] for r in rows]; assert len(ids)==len(set(ids))
w=csv.DictWriter(open(D+'wikipedia/wikipedia_engagements.csv','w',newline='',encoding='utf-8'),fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
import collections
print(len(rows),collections.Counter(r['match_status'][:6] for r in rows),'new located',sum(1 for r in rows if not r['matched_row_ids'] and r['latitude']!=''),'not found',sum(1 for r in rows if r['location_source']=='not found'))
print(collections.Counter(r['force'] for r in rows if not r['matched_row_ids']).most_common(12))
# exclusions
INTER={'Battle of Claremore Mound','Cutthroat Gap massacre','Tongue River Massacre (1820)','Battle at Blue Coat\'s Village','Battle of Pryor Creek','Battle of Pima Butte','Battle of Shakopee','Battle of the Brule'}
FOREIGN={'First Battle of Terrenate','First Battle of Tucson','Second Battle of Tucson','Third Battle of Tucson (1782)','Battle of the Catalina River','Fourth Battle of Tucson','Battle of the Pinal Mountains','Battle of Sitka','Pauma massacre','Temecula massacre','Peralta massacre','Tanori\'s Raid','Battle of the San Gabriels','Olowalu Massacre'}
NONENG={'Cherokee–American wars','Texas–Indian wars','Indian removal','Trail of Tears','Choctaw Trail of Tears','Potawatomi Trail of Death','California genocide','Outline of the California genocide','1862 Pacific Northwest smallpox epidemic','1862 Mankato mass execution','Native American genocide in the United States','Osage Indian murders','I Will Fight No More... Forever','Cherokee removal','Northern Cheyenne Exodus','Comanche campaign','Harmar campaign','Powder River Battles (1865)','Antelope Hills expedition','Round Valley Settler Massacres of 1856–1859','Mowry massacres','Cherry Creek campaign','Taos Revolt','Pigeon Roost State Historic Site','Battle of Tippecanoe order of battle','Ambush','Fort Smith Council','Land Run of 1892','Buffalo Soldier tragedy of 1877','Sulphur Crisis of 1840','Compromise of 1877'}
CIVIL={'First Battle of Cabin Creek','Second Battle of Cabin Creek','Battle of Round Mountain','Battle of Chusto-Talasah','Battle of Chustenahlah','Battle of Middle Boggy','Battle of Old Fort Wayne','Battle of Perryville (Indian Territory)','Battle of Locust Grove','Ambush of the steamboat J. R. Williams','Battle of Honey Springs'}
BRIT={'Siege of Detroit','Battle of Mackinac Island (1814)','Siege of Fort Mackinac','Siege of Fort Meigs','Battle of Fort Stephenson','Battle of Maguaga','Battle of Prairie du Chien','Battle of Thomas Creek','Baylor Massacre','Battle of Pensacola (1814)'}
HISP={'First Battle of Mora','Second Battle of Mora','Battle of Cañada','Battle of Embudo Pass','Goliad massacre','Dawson massacre'}
kept=set(r['title'] for r in rows)|{'Buffalo Soldier tragedy of 1877'}
dropped=json.load(open('/tmp/wx/dropped.json'))
exc=[]
for t,why,y,l,u in dropped:
    if t=='Battle of Port Gamble': continue
    exc.append(dict(title=t,url=u,year=y,reason=why.replace('war or campaign','a war or campaign, not an engagement').replace('site article','an article about a site, not an event').replace('no Indigenous party','no Indigenous party (Civil War, foreign or other non-Indigenous conflict)').replace(' (text)','')))
for i,t in csv.reader(open('/tmp/wx/excluded_titles.tsv'),delimiter='\t'):
    if t in kept: continue
    why=('fought between Indigenous nations' if t in INTER else 'Spanish, Mexican or Russian forces, before the United States held the area' if t in FOREIGN
      else 'not a single engagement (war, campaign, removal, execution, series or duplicate article)' if t in NONENG else 'Civil War battle in Indian Territory' if t in CIVIL
      else 'British-led engagement of the Revolutionary War or War of 1812' if t in BRIT else 'fought against Mexican or Hispano forces' if t in HISP
      else 'no Indigenous party (Civil War, Reconstruction, labor, foreign or other conflict)')
    exc.append(dict(title=t,url='',year='',reason=why))
exc.append(dict(title='Buffalo Soldier tragedy of 1877',url='',year='1877',reason='not a single engagement (war, campaign, removal, execution, series or duplicate article)'))
seen=set(); E2=[]
for e in exc:
    if e['title'] in seen: continue
    seen.add(e['title']); E2.append(e)
w=csv.DictWriter(open(D+'wikipedia/wikipedia_excluded.csv','w',newline='',encoding='utf-8'),fieldnames=['title','url','year','reason']); w.writeheader(); w.writerows(E2)
print('excluded',len(E2),collections.Counter(e['reason'][:40] for e in E2).most_common())
