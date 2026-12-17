import pandas as pd, math, json, sys
sys.path.insert(0,'/tmp'); from madley_spec import SPEC
g=pd.read_pickle('g.pkl').drop_duplicates('feature_id')
for c in ['prim_lat_dec','prim_long_dec','source_lat_dec','source_long_dec']: g[c]=pd.to_numeric(g[c],errors='coerce')
def km(a,b,c,d):
    r=math.radians; h=math.sin(r(c-a)/2)**2+math.cos(r(a))*math.cos(r(c))*math.sin(r(d-b)/2)**2; return 12742*math.asin(math.sqrt(h))
def off(la,lo,mi,brg):
    d=mi*1.609/6371; b=math.radians(brg); a=math.radians(la); o=math.radians(lo)
    a2=math.asin(math.sin(a)*math.cos(d)+math.cos(a)*math.sin(d)*math.cos(b)); o2=o+math.atan2(math.sin(b)*math.sin(d)*math.cos(a),math.cos(d)-math.sin(a)*math.sin(a2))
    return math.degrees(a2),math.degrees(o2)
def bearing(a,b,c,d):
    r=math.radians; y=math.sin(r(d-b))*math.cos(r(c)); x=math.cos(r(a))*math.sin(r(c))-math.sin(r(a))*math.cos(r(c))*math.cos(r(d-b)); return math.degrees(math.atan2(y,x))
PREF=['Populated Place','Civil','Lake','Reservoir','Valley','Basin','Area','Flat','Swamp','Cape','Gap','Summit','Range','Spring','Bend','Ridge']
def find(name,co,stream=False):
    m=g[g.feature_name.str.lower()==name.lower()]
    if co: m=m[m.county_name.isin(co)]
    if stream:
        m=m[m.feature_class=='Stream'].copy()
        if len(m)>1:
            m['len']=[km(r.prim_lat_dec,r.prim_long_dec,r.source_lat_dec,r.source_long_dec) if not math.isnan(r.source_lat_dec) else 0 for r in m.itertuples()]
            m=m.sort_values('len',ascending=False)
            if co is None: raise ValueError(f'ambiguous stream {name}: {len(m)}')
        if not len(m): raise ValueError(f'no stream {name} {co}')
        return m.iloc[0]
    m=m[m.feature_class!='Stream']
    if len(m)>1:
        m=m.assign(rank=[PREF.index(c) if c in PREF else 99 for c in m.feature_class]).sort_values('rank')
        if (m['rank']==m['rank'].iloc[0]).sum()>1 and (m.state_name=='California').sum()==1: m=m[m.state_name=='California']
        elif (m['rank']==m['rank'].iloc[0]).sum()>1: raise ValueError(f'ambiguous {name} {co}: '+'; '.join(f'{r.feature_class}/{r.county_name}/{r.feature_id}' for r in m.itertuples()))
    if not len(m): raise ValueError(f'no feature {name} {co}')
    return m.iloc[0]
def lab(r): return f"GNIS feature {r.feature_id}, {r.feature_name}"
out={}; errs=[]
for i,s in SPEC.items():
    mid=f'm-{i:03d}'
    if s is None or s=='EX': out[mid]=s; continue
    try:
        k=s[0]
        if k=='P': r=find(s[1],s[2]); la,lo,u,c=r.prim_lat_dec,r.prim_long_dec,s[3],lab(r)
        elif k=='H': r=find(s[1],s[2],True); la,lo,u,c=r.prim_lat_dec,r.prim_long_dec,s[3],lab(r)+', mouth'
        elif k=='S': r=find(s[1],s[2],True); la,lo,u,c=r.source_lat_dec,r.source_long_dec,s[3],lab(r)+', source'
        elif k=='M':
            r=find(s[1],s[2],True); la,lo=(r.prim_lat_dec+r.source_lat_dec)/2,(r.prim_long_dec+r.source_long_dec)/2
            u=max(5,round(km(r.prim_lat_dec,r.prim_long_dec,r.source_lat_dec,r.source_long_dec)/2,1)); c=lab(r)+', midpoint of mouth and source'
        elif k=='O':
            r=find(s[1],s[2],len(s)>6); la,lo=off(r.prim_lat_dec,r.prim_long_dec,s[3],s[4]); u=s[5]
            dirs={0:'north',90:'east',180:'south',315:'northwest'}; c=lab(r)+(', mouth' if len(s)>6 else '')+f'; {s[3]} miles {dirs[s[4]]}'
        elif k=='T':
            a=find(s[1],s[2]); b=find(s[3],s[4]); br=bearing(a.prim_lat_dec,a.prim_long_dec,b.prim_lat_dec,b.prim_long_dec)
            la,lo=off(a.prim_lat_dec,a.prim_long_dec,s[5],br); u=s[6]; c=f'{lab(a)}; {s[5]} miles toward {lab(b)}'
        elif k in('MID','MIDH','MIDS'):
            st=k!='MID'; a=find(s[1],s[2],st); b=find(s[3],s[4],st)
            pa=(a.source_lat_dec,a.source_long_dec) if k=='MIDS' else (a.prim_lat_dec,a.prim_long_dec)
            pb=(b.source_lat_dec,b.source_long_dec) if k=='MIDS' else (b.prim_lat_dec,b.prim_long_dec)
            la,lo=(pa[0]+pb[0])/2,(pa[1]+pb[1])/2; u=max(s[5],round(km(*pa,*pb)/2)); w={'MID':'','MIDH':' mouths','MIDS':' sources'}[k]
            c=f'{lab(a)} and {lab(b)}, midpoint' + (f' of the{w}' if w else '')
        elif k=='XY': la,lo,u,c=s[1],s[2],s[3],s[4]
        out[mid]=dict(lat=round(float(la),4),lon=round(float(lo),4),u=u,c=c)
    except Exception as e: errs.append(f'{mid}: {e}')
import csv
for r in csv.DictReader(open('madley_geo_corrections.csv',encoding='utf-8')):
    out[r['id']]=dict(lat=float(r['latitude']),lon=float(r['longitude']),u=float(r['uncertainty_km']),c=r['location_source']) if r['latitude'] else None
print('\n'.join(errs)); json.dump(out,open('madley_geo.json','w'),indent=0)
print(sum(1 for v in out.values() if isinstance(v,dict)),'located;',sum(1 for v in out.values() if v is None),'not found;',sum(1 for v in out.values() if v=='EX'),'excluded')
