import csv,pickle,os,shutil,pandas as pd
HOME=os.environ['HOME']; SH=HOME+'/mnt/Great Sioux Nation/data/sheridan/'; HT=HOME+'/mnt/Great Sioux Nation/data/heitman/'
src=pd.read_csv(SH+'sheridan_record_1868_1882.csv').set_index('record_id')
PAGEFIX={1:'38–39',3:'63',5:'65'}
def page(rid):
    p=int(src.loc[int(rid),'page_before']); return PAGEFIX.get(p,str(p)) if 220<=int(rid)<=355 else str(p)
NPS='the National Park Service, Washita Battlefield, September 1868, https://www.nps.gov/waba/learn/historyculture/september-1868.htm'
DATEFIX={'8a':('9','10','event; printed as August 10; Sully’s column left Fort Dodge on September 7, 1868 ('+NPS+')'),
 '9a':('9','12','event; printed as August 12; Sully’s column left Fort Dodge on September 7, 1868 ('+NPS+')'),
 '11a':('9','13','event; printed as August 13; Sully’s column left Fort Dodge on September 7, 1868 ('+NPS+')'),
 '48b':('10','9','event; printed as October 14, the date of Captain Penrose’s report; the train was attacked on October 9 (the National Park Service, Washita Battlefield, Clara Blinn, https://www.nps.gov/waba/learn/historyculture/clara-blinn.htm)')}
dec={o['key']:o for o in pickle.load(open('decide.pkl','rb'))}
geo={r['key']:r for r in csv.DictReader(open('sheridan_geo.csv'))}
ORDER=['regular','volunteer','militia','civilian']
rows=[]
for s in csv.DictReader(open('sheridan_engagements_draft.csv')):
    k=s['rid']+s['k']; d=dec[k]; g=geo.get(k,{})
    fo=[f for f in ORDER if f in s['force'].split('+')]
    rows.append({'sheridan_id':'s-'+k,'record_id':s['rid'],'clause':s['k'],'sheridan_page':page(s['rid']),
      'year':s['y'],'month':DATEFIX[k][0] if k in DATEFIX else s['m'],'day':DATEFIX[k][1] if k in DATEFIX else s['d'],'date_basis':DATEFIX[k][2] if k in DATEFIX else ('event' if s['db']=='e' else 'date of report'),
      'place_as_printed':s['place'],'state_as_printed':s['state'],'force':';'.join(fo) if fo else 'not stated','units':s['units'],'nations':s['nations'],
      'indigenous_killed':s['ik'],'indigenous_wounded':s['iw'],'army_killed':s['ak'],'army_wounded':s['aw'],
      'citizens_killed':s['ck'],'citizens_wounded':s['cw'],'citizens_captured':s['cc'],'note':s['note'],
      'reference_post':s['post'],'offset_miles':s['mi'],'offset_direction':s['dir'],
      'heitman_row_id':d['hid'] or '','match_status':d['status'] or ('not in Heitman' ),'match_basis':d['basis'],
      'latitude':g.get('lat','') if not d['hid'] else '','longitude':g.get('lon','') if not d['hid'] else '','uncertainty_km':g.get('u','') if not d['hid'] else '',
      'location_source':(g.get('cite','') if not d['hid'] else 'Heitman row location'),
      'record_text':src.loc[int(s['rid']),'text']})
out=SH+'sheridan_engagements.csv'
w=csv.DictWriter(open(out,'w',newline='',encoding='utf-8'),fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print('engagements',len(rows))
# exclusions and tallies
ex=[dict(zip(['record_id','clause','reason','summary'],l.rstrip('\n').split('|',3)))|{'sheridan_page':page(l.split('|')[0])} for l in open('exc_all.txt') if l.strip()]
REASON={'theft':'stock stolen, no one killed, wounded or captured','nocasualty':'attack with no one killed, wounded or captured','nofight':'pursuit, surrender or arrest without a fight','nodate':'no date given','duplicate':'same engagement recorded at another row','notindigenous':'opponents were not Indigenous','byindians':'capture or raid by other Indigenous people, not by U.S. forces','notus':'fought by Mexican troops','narrative':'narrative without an engagement','tally':'reported as a tally, see the tallies file'}
for e in ex: e['reason']=REASON[e['reason']]
w=csv.DictWriter(open(SH+'sheridan_excluded.csv','w',newline='',encoding='utf-8'),fieldnames=['record_id','clause','sheridan_page','reason','summary']); w.writeheader(); w.writerows(ex)
ta=[dict(zip(['record_id','year','month','area','figures'],l.rstrip('\n').split('|')))|{'sheridan_page':page(l.split('|')[0])} for l in open('tal_all.txt') if l.strip()]
w=csv.DictWriter(open(SH+'sheridan_tallies.csv','w',newline='',encoding='utf-8'),fieldnames=['record_id','sheridan_page','year','month','area','figures']); w.writeheader(); w.writerows(ta)
print('excluded',len(ex),'tallies',len(ta))
# pairs
pf=HT+'heitman_sheridan_pairs.csv'
bk=HT+'heitman_sheridan_pairs_before_sheridan_split.csv'
if not os.path.exists(bk): shutil.copy(pf,bk)
old=pd.read_csv(bk)
H=pd.read_csv(HT+'heitman_engagements_hostile_indians.csv').set_index('row_id')
pairs=[]
for r in rows:
    if not r['heitman_row_id']: continue
    h=H.loc[int(r['heitman_row_id'])]
    o=old[(old.heitman_row_id==int(r['heitman_row_id']))&(old.sheridan_record_id==int(r['record_id']))]
    pairs.append({'heitman_row_id':r['heitman_row_id'],'heitman_date':h.date_text,'heitman_place':h.place_as_printed,'heitman_troops':h.troops_engaged,
      'sheridan_id':r['sheridan_id'],'sheridan_record_id':r['record_id'],'sheridan_page':r['sheridan_page'],'sheridan_date':f"{r['year']}-{r['month']}-{r['day']}",
      'sheridan_place':r['place_as_printed'],'sheridan_units':r['units'],'match_status':r['match_status'],'match_basis':r['match_basis'],
      'previous_relation':o.sheridan_relation.iloc[0] if len(o) else ''})
EXTRA=[('97',1243,'Sheridan reports the village destroyed after a pursuit, without a fight'),('504',1692,'Sheridan reports a surrender without fighting'),('236',1497,'Sheridan reports the opponents as cattle thieves, not Indians')]
for rid,hid,why in EXTRA:
    h=H.loc[hid]; t=src.loc[int(rid)]
    pairs.append({'heitman_row_id':hid,'heitman_date':h.date_text,'heitman_place':h.place_as_printed,'heitman_troops':h.troops_engaged,'sheridan_id':'','sheridan_record_id':rid,'sheridan_page':page(rid),'sheridan_date':f"{int(t.year)}-{int(t.month)}-{int(t.day)}",'sheridan_place':t.location_raw,'sheridan_units':'','match_status':'same event; '+why,'match_basis':'date, place','previous_relation':(old[(old.heitman_row_id==hid)&(old.sheridan_record_id==int(rid))].sheridan_relation.iloc[0] if len(old[(old.heitman_row_id==hid)&(old.sheridan_record_id==int(rid))]) else '')})
w=csv.DictWriter(open(pf,'w',newline='',encoding='utf-8'),fieldnames=list(pairs[0])); w.writeheader(); w.writerows(pairs)
newset={(int(p['heitman_row_id']),int(p['sheridan_record_id'])) for p in pairs}
old['kept']=[(a,b) in newset for a,b in zip(old.heitman_row_id,old.sheridan_record_id)]
print('pairs',len(pairs)); print(old.groupby('sheridan_relation').kept.agg(['sum','count']))
print(old[~old.kept][['heitman_row_id','date','heitman_place','sheridan_record_id','sheridan_relation']].to_string())
