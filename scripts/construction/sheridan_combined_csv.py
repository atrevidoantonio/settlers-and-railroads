import json,csv,os,collections
H=os.environ['HOME']; SITE=H+'/mnt/indian-wars-history'; D=H+'/mnt/Great Sioux Nation/data'
t=open(SITE+'/data/engagements.js',encoding='utf-8').read(); J=json.loads(t[t.index('=')+1:].rstrip().rstrip(';'))
E=J['engagements']; P={p['id']:p['n'] for p in J['posts']}; C={c['key']:c['name'] for c in J['campaigns']}
S=list(csv.DictReader(open(D+'/sheridan/sheridan_engagements.csv',encoding='utf-8')))
cols=['id','source','year','month','day','place','state_as_printed','present_state','troops','force','indian_scouts','nations','nation_attribution','indigenous_casualties','army_casualties','civilian_casualties','casualty_source','latitude','longitude','uncertainty_km','location_source','campaign','nearest_post','nearest_post_km','heitman_page','sheridan_pages','heitman_row_id']
NS={'account':'research note','heitman':'named by Heitman','sheridan':'named by Sheridan','campaign':'campaign and region'}
out=[]
for x in E:
    out.append(dict(id=x['id'],source='; '.join(x['src']),year=x['y'],month=x['m'] or '',day=x['d'] or '',place=x['p'],state_as_printed=x.get('ps') or '',present_state=x['st'],troops=x.get('t') or '',force='; '.join(x['force']) or 'not stated',indian_scouts='yes' if x.get('sc') else '',
      nations='; '.join(n+(f" ({', '.join(b)})" if b else '') for n,b in x.get('na') or []),nation_attribution=NS.get(x.get('ns'),''),
      indigenous_casualties=x.get('ci') or '',army_casualties=x.get('ca') or '',civilian_casualties=x.get('cv') or '',casualty_source='Sheridan' if x.get('cs') else ('research note' if x.get('ci') else ''),
      latitude=x['lat'],longitude=x['lon'],uncertainty_km=x.get('u') or '',location_source=x.get('c') or '',campaign=C.get(x.get('cp'),''),nearest_post=P.get(x.get('np'),''),nearest_post_km=x.get('nd',''),
      heitman_page=x.get('pg') or '',sheridan_pages=', '.join(x.get('sp',[])),heitman_row_id=x['id'] if isinstance(x['id'],int) else ''))
def tal(r,cs,ws):
    v=[r[c] for c in cs]
    if not any(v): return ''
    if all(a in ('','0') for a in v): return 'None'
    return ', '.join(f'{a} {w}' for a,w in zip(v,ws) if a not in ('','0'))
for r in S:
    if r['heitman_row_id'] or r['latitude']: continue
    out.append(dict(id=r['sheridan_id'],source='sheridan',year=r['year'],month=r['month'],day=r['day'],place=r['place_as_printed'][:1].upper()+r['place_as_printed'][1:] if r['place_as_printed'] else 'Place not stated',state_as_printed=r['state_as_printed'],present_state='',troops=r['units'][:1].upper()+r['units'][1:],force=r['force'].replace(';','; '),indian_scouts='',
      nations=r['nations'].replace('Sioux','Lakota'),nation_attribution='named by Sheridan' if r['nations'] else '',
      indigenous_casualties=tal(r,['indigenous_killed','indigenous_wounded'],['killed','wounded']),army_casualties=tal(r,['army_killed','army_wounded'],['killed','wounded']),civilian_casualties=tal(r,['citizens_killed','citizens_wounded','citizens_captured'],['killed','wounded','captured']),casualty_source='Sheridan',
      latitude='',longitude='',uncertainty_km='',location_source='not found',campaign='',nearest_post='',nearest_post_km='',heitman_page='',sheridan_pages=r['sheridan_page'],heitman_row_id=''))
out.sort(key=lambda o:(int(o['year']),int(o['month'] or 13),int(o['day'] or 32)))
for name,rows in [('engagements_heitman_sheridan.csv',out),('engagements_sheridan_only.csv',[o for o in out if o['source']=='sheridan'])]:
    w=csv.DictWriter(open(D+'/'+name,'w',newline='',encoding='utf-8-sig'),fieldnames=cols); w.writeheader(); w.writerows(rows)
so=[o for o in out if o['source']=='sheridan']
print(len(out),collections.Counter(o['source'] for o in out),'sheridan-only located',sum(1 for o in so if o['latitude']!=''),'not',sum(1 for o in so if o['latitude']==''))
