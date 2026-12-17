import sys,math,os,csv,re; sys.path.insert(0,'/tmp/sx'); from gload import load
import pandas as pd
g=load().drop_duplicates('FEATURE_ID'); g=g.set_index('FEATURE_ID',drop=False)
HOME=os.environ['HOME']
P=pd.read_csv(HOME+'/mnt/Great Sioux Nation/data/heitman/army_posts_gazetteer.csv')
P=P[P.latitude.notna()&~P.state.isin(['Virginia','District of Columbia','Mississippi','Alabama','Missouri','West Virginia','Tennessee','Massachusetts'])]
H=pd.read_csv(HOME+'/mnt/Great Sioux Nation/data/heitman/heitman_engagements_hostile_indians.csv').set_index('row_id')
DIRS={'north':0,'northeast':45,'north east':45,'east':90,'south east':135,'southeast':135,'south':180,'southwest':225,'south west':225,'west':270,'northwest':315,'north west':315}
def offset(lat,lon,miles,brg):
    d=miles*1.609/6371; b=math.radians(brg); la=math.radians(lat); lo=math.radians(lon)
    la2=math.asin(math.sin(la)*math.cos(d)+math.cos(la)*math.sin(d)*math.cos(b))
    lo2=lo+math.atan2(math.sin(b)*math.sin(d)*math.cos(la),math.cos(d)-math.sin(la)*math.sin(la2))
    return math.degrees(la2),math.degrees(lo2)
def km(a,b,c,d):
    r=math.radians; h=math.sin(r(c-a)/2)**2+math.cos(r(a))*math.cos(r(c))*math.sin(r(d-b)/2)**2; return 12742*math.asin(math.sqrt(h))
def gn(name,st,cls=None):
    m=g[(g.key==name.lower())&(g.STATE_ALPHA==st)]
    if cls: m=m[m.FEATURE_CLASS==cls]
    m=m[m.PRIM_LAT_DEC!=0]
    if len(m)!=1: raise ValueError(f'GNIS {name};{st};{cls}: {len(m)} hits')
    return m.iloc[0]
def anchor(a):
    # returns lat,lon,extra_u,citation
    parts=a.split('@'); base=parts[0]; extra=parts[1:]
    if base.startswith('P:'):
        m=P[P.name==base[2:]]
        if len(m)!=1: raise ValueError('post '+base+str(len(m)))
        r=m.iloc[0]; lat,lon,cit=r.latitude,r.longitude,f"{r['name']}, Army posts gazetteer ({r.location_source})"
    elif base.startswith('H:'):
        r=H.loc[int(base[2:])]; lat,lon,cit=r.latitude,r.longitude,f"location of Heitman row {base[2:]} ({r.location_source_citation})"
    elif base.startswith('LL:'):
        la,lo=base[3:].split(','); lat,lon,cit=float(la),float(lo),''
    elif base.startswith('IDM:'):
        r=g.loc[base[4:]]; lat=(r.PRIM_LAT_DEC+r.SOURCE_LAT_DEC)/2; lon=(r.PRIM_LONG_DEC+r.SOURCE_LONG_DEC)/2; cit=f"GNIS {r.FEATURE_ID} {r.FEATURE_NAME}, {r.COUNTY_NAME} County (midpoint of mouth and source)"
    elif base.startswith('ID:'):
        r=g.loc[base[3:]]; lat,lon=r.PRIM_LAT_DEC,r.PRIM_LONG_DEC; cit=f"GNIS {r.FEATURE_ID} {r.FEATURE_NAME}, {r.COUNTY_NAME} County"
        if lat==0: raise ValueError('no coords '+base)
    elif base[:3] in ('GM:','GS:','GP:') or base.startswith('G:'):
        kind,spec=base.split(':',1); f=spec.split(';'); r=gn(*f)
        cit=f"GNIS {r.FEATURE_ID} {r.FEATURE_NAME}, {r.COUNTY_NAME} County"
        if kind=='GM':
            lat=(r.PRIM_LAT_DEC+r.SOURCE_LAT_DEC)/2; lon=(r.PRIM_LONG_DEC+r.SOURCE_LONG_DEC)/2; cit+=' (midpoint of mouth and source)'
        elif kind=='GS': lat,lon=r.SOURCE_LAT_DEC,r.SOURCE_LONG_DEC; cit+=' (source)'
        else:
            lat,lon=r.PRIM_LAT_DEC,r.PRIM_LONG_DEC; cit+=(' (mouth)' if kind=='GP' or r.FEATURE_CLASS=='Stream' else '')
    else: raise ValueError('bad anchor '+a)
    eu=0
    if extra:
        mi=float(extra[0]); dr=extra[1] if len(extra)>1 else None
        if dr: lat,lon=offset(lat,lon,mi,DIRS[dr]); cit+=f'; {extra[0]} miles {dr}'
        else: eu=mi*1.609; cit+=f'; {extra[0]} miles, direction not given'
    return lat,lon,eu,cit
out=[];bad=[]
for l in open('geo_spec.txt'):
    k,a,u,*note=l.rstrip('\n').split('|'); note=note[0] if note else ''
    if a=='N': out.append(dict(key=k,lat='',lon='',u='',method='not found',cite='not found',note=note)); continue
    try:
        if a.startswith('MID:'):
            a1,a2=a[4:].split('/'); p1=anchor(a1); p2=anchor(a2)
            lat=(p1[0]+p2[0])/2; lon=(p1[1]+p2[1])/2; cit=p1[3]+' and '+p2[3]+' (midpoint)'; eu=km(p1[0],p1[1],p2[0],p2[1])/2
        else:
            lat,lon,eu,cit=anchor(a)
        if note.startswith('SRC:'): cit=note[4:]+(' | '+cit if cit else '')
        out.append(dict(key=k,lat=round(lat,4),lon=round(lon,4),u=round(max(float(u or 0),eu)),method='sheridan description',cite=cit,note=note))
    except Exception as e: bad.append((k,a,str(e)))
print(*bad,sep='\n'); print(len(out),'ok',sum(1 for o in out if o['lat']!=''),'not found',sum(1 for o in out if o['lat']==''))
w=csv.DictWriter(open('/tmp/sx/sheridan_geo.csv','w',newline=''),fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
