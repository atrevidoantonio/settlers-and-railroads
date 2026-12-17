import json,csv,os,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; D=str(ROOT/'data')
J=json.load(open(D+'/engagements_merged.json',encoding='utf-8'))
E=J['engagements']; P={p['id']:p['n'] for p in J['posts']}; C={c['key']:c['name'] for c in J['campaigns']}
S=list(csv.DictReader(open(D+'/sheridan/sheridan_engagements.csv',encoding='utf-8')))
W=list(csv.DictReader(open(D+'/wikipedia/wikipedia_engagements.csv',encoding='utf-8')))
M=list(csv.DictReader(open(D+'/madley/madley_engagements.csv',encoding='utf-8')))
MG=json.load(open(D+'/madley/madley_geo.json',encoding='utf-8')); MA={r['id']:r for r in M}
DY=list(csv.DictReader(open(D+'/dyer/dyer_engagements.csv',encoding='utf-8'))); DG=json.load(open(D+'/dyer/dyer_geo.json',encoding='utf-8'))
cols=['id','source','year','month','day','place','state_as_printed','present_state','troops','force','indian_scouts','nations','nation_attribution','indigenous_casualties','army_casualties','civilian_casualties','non_indigenous_casualties_side_not_stated','casualty_source','latitude','longitude','uncertainty_km','location_source','campaign','nearest_post','nearest_post_km','heitman_page','sheridan_pages','heitman_row_id','wikipedia_articles','wikipedia_cited_works','madley_appendix','madley_pages','dyer_pages']
NS={'account':'research note','heitman':'named by Heitman','sheridan':'named by Sheridan','wikipedia':'named in the Wikipedia article','campaign':'campaign and region','madley':'named by Madley','dyer':'named by Dyer'}
CS={'sheridan':'Sheridan','wikipedia':'Wikipedia'}
out=[]
for x in E:
    out.append(dict(id=x['id'],source='; '.join(x['src']),year=x['y'],month=x['m'] or '',day=x['d'] or '',place=x['p'],state_as_printed=x.get('ps') or '',present_state=x['st'],troops=x.get('t') or '',force='; '.join(x['force']) or 'not stated',indian_scouts='yes' if x.get('sc') else '',
      nations='; '.join(n+(f" ({', '.join(b)})" if b else '') for n,b in x.get('na') or []),nation_attribution=NS.get(x.get('ns'),''),
      indigenous_casualties=x.get('ci') or '',army_casualties=x.get('ca') or '',civilian_casualties=x.get('cv') or '',non_indigenous_casualties_side_not_stated=x.get('co') or '',casualty_source=CS.get(x.get('cs'),x.get('cs') or ('research note' if x.get('ci') else '')),
      latitude=x['lat'],longitude=x['lon'],uncertainty_km=x.get('u') or '',location_source=x.get('c') or '',campaign=C.get(x.get('cp'),''),nearest_post=P.get(x.get('np'),''),nearest_post_km=x.get('nd',''),
      heitman_page=x.get('pg') or '',sheridan_pages=', '.join(x.get('sp',[])),heitman_row_id=x['id'] if isinstance(x['id'],int) else '',
      wikipedia_articles='; '.join(u for _,u in x.get('wk',[])),madley_appendix=MA.get(str(x['id']),{}).get('madley_appendix',''),madley_pages='; '.join(x.get('mp',[])),dyer_pages='; '.join(x.get('dp',[]))))
def tal(r,cs,ws):
    v=[r[c] for c in cs]
    if not any(v): return ''
    if all(a in ('','0') for a in v): return 'None'
    return ', '.join(f'{a} {w}' for a,w in zip(v,ws) if a not in ('','0'))
blank=dict(madley_appendix='',madley_pages='',dyer_pages='',non_indigenous_casualties_side_not_stated='',state_as_printed='',present_state='',troops='',indian_scouts='',latitude='',longitude='',uncertainty_km='',location_source='not found',campaign='',nearest_post='',nearest_post_km='',heitman_page='',sheridan_pages='',heitman_row_id='',wikipedia_articles='')
for r in S:
    if r['heitman_row_id'] or r['latitude']: continue
    out.append(blank|dict(id=r['sheridan_id'],source='sheridan',year=r['year'],month=r['month'],day=r['day'],place=r['place_as_printed'][:1].upper()+r['place_as_printed'][1:] if r['place_as_printed'] else 'Place not stated',state_as_printed=r['state_as_printed'],troops=r['units'][:1].upper()+r['units'][1:],force=r['force'].replace(';','; '),
      nations=r['nations'].replace('Sioux','Lakota'),nation_attribution='named by Sheridan' if r['nations'] else '',
      indigenous_casualties=tal(r,['indigenous_killed','indigenous_wounded'],['killed','wounded']),army_casualties=tal(r,['army_killed','army_wounded'],['killed','wounded']),civilian_casualties=tal(r,['citizens_killed','citizens_wounded','citizens_captured'],['killed','wounded','captured']),casualty_source='Sheridan',sheridan_pages=r['sheridan_page']))
for r in W:
    if r['matched_row_ids'] or r['latitude']: continue
    out.append(blank|dict(id=r['wikipedia_id'],source='wikipedia',year=r['year'],month=r['month'],day=r['day'],place=r['title'],force=r['force'].replace(';','; '),nations=r['indigenous_side'],nation_attribution='named in the Wikipedia article' if r['indigenous_side'] else '',
      indigenous_casualties=tal(r,['indigenous_killed','indigenous_wounded','indigenous_captured'],['killed','wounded','captured']),army_casualties='',civilian_casualties='',non_indigenous_casualties_side_not_stated=tal(r,['other_killed','other_wounded','other_captured'],['killed','wounded','captured']),casualty_source='Wikipedia',wikipedia_articles=r['url']))
for r in M:
    if not r['id'].startswith('m-') or MG.get(r['id']): continue
    out.append(blank|{k:r[k] for k in cols if k in r}|dict(location_source='not found'))
for r in DY:
    if r['classification'] not in ('named','theatre') or r['event_type']!='engagement' or DG.get(r['dyer_id']): continue
    out.append(blank|dict(id=r['dyer_id'],source='dyer',year=r['year'],month=r['month'].split('.')[0],day=r['day'].split('.')[0],place=r['location'][:1].upper()+r['location'][1:],state_as_printed=r['section'],troops=r['troops'],force=r['force'],nations='',nation_attribution='',indigenous_casualties='',army_casualties='',civilian_casualties='',casualty_source='',dyer_pages=r['page']))
WC={r['url']:r['cited_works'] for r in csv.DictReader(open(D+'/wikipedia/wikipedia_cited_works.csv',encoding='utf-8'))}
for o in out: o['wikipedia_cited_works']=' | '.join(WC.get(u,'') for u in o.get('wikipedia_articles','').split('; ') if WC.get(u))
out.sort(key=lambda o:(int(o['year']),int(o['month'] or 13),int(o['day'] or 32)))
files=[('engagements_combined.csv',out),('engagements_heitman_sheridan.csv',[o for o in out if 'heitman' in o['source'] or 'sheridan' in o['source']]),('engagements_sheridan_only.csv',[o for o in out if o['source']=='sheridan']),('engagements_wikipedia_only.csv',[o for o in out if o['source']=='wikipedia']),('engagements_madley_only.csv',[o for o in out if o['source']=='madley']),('engagements_dyer_only.csv',[o for o in out if o['source']=='dyer'])]
for name,rows in files:
    c=cols if name not in ('engagements_heitman_sheridan.csv','engagements_sheridan_only.csv') else [k for k in cols if k not in ('wikipedia_articles','wikipedia_cited_works','non_indigenous_casualties_side_not_stated','madley_appendix','madley_pages','dyer_pages')]
    try: fh=open(D+'/'+name,'w',newline='',encoding='utf-8-sig')
    except PermissionError: print(name,'locked, not written'); continue
    w=csv.DictWriter(fh,fieldnames=c,extrasaction='ignore'); w.writeheader(); w.writerows(rows); fh.close()
    print(name,len(rows),'unlocated',sum(1 for o in rows if o['latitude']==''))
print(collections.Counter(o['source'] for o in out))
