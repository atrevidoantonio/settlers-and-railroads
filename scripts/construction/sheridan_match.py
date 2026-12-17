import csv,re,datetime,collections
import pandas as pd
H=pd.read_csv('/'.join([__import__('os').environ['HOME'],'mnt/Great Sioux Nation/data/heitman/heitman_engagements_hostile_indians.csv']))
H=H[(H.year>=1867)&(H.year<=1883)].copy()
S=list(csv.DictReader(open('sheridan_engagements_draft.csv')))
ST={'Kansas':'Kans','New Mexico':'N Mex','Indian Territory':'Ind T','Dakota':'Dak','Montana':'Mont','Wyoming':'Wyo','Colorado':'Colo','Nebraska':'Nebr','Texas':'Tex','Mexico':'Mexico','Idaho':'Idaho','Arizona':'Ariz'}
STOP=set('near the of on at and a an river creek fork forks mountains mountain mts mt from in to miles mile about head mouth valley canon canyon springs spring station settlements settlement camp fort ft between north south east west northeast northwest southeast southwest n s e w nr r cr co county main little big branch along trail road place not stated lake hills bluffs pass city town upper lower its'.split())
def toks(s):
    s=s if isinstance(s,str) else ''
    s=s.lower().replace("'s",'').replace('cimmaron','cimarron').replace('purgatoire','purgatory').replace('guadaloupe','guadalupe').replace('miembres','mimbres').replace('popoagie','popo agie')
    return {w for w in re.findall(r"[a-z]+",s) if w not in STOP and len(w)>2}
def units(s):
    s=s if isinstance(s,str) else ''
    s=s.lower()
    out=set()
    for n,arm in re.findall(r'(\d+)(?:st|d|nd|rd|th)?\s*(cav|cavalry|inf|infantry|art|artillery)',s):
        out.add((int(n),arm[:3]))
    return out
def hdate(r):
    return (int(r.year), int(r.month) if r.month==r.month else None, int(r.day) if r.day==r.day else None)
res=[]
for s in S:
    y=int(s['y']); m=int(s['m']) if s['m'] else None; d=int(s['d']) if s['d'] else None
    su=units(s['units']); stk=toks(s['place'])|toks(s['note'])
    best=[]
    for r in H.itertuples():
        hy,hm,hd=hdate(r)
        if hy!=y: continue
        if m and hm and abs(hm-m)>1: continue
        if m and hm and d and hd:
            dd=abs((datetime.date(y,m,d)-datetime.date(hy,hm,hd)).days)
        elif m and hm and hm==m: dd=15
        elif not m: dd=40
        else: dd=99
        if dd>3 and not (dd in (15,40)): continue
        hst=str(r.state_or_territory).replace('N. Mex','N Mex')
        stok = (not s['state']) or ST.get(s['state'])==hst
        htk=toks(r.place_as_printed)
        po=stk&htk
        uo=su&units(r.troops_engaged)
        score=(3 if dd==0 else 2 if dd<=1 else 1 if dd<=3 else 0)+(2 if stok and s['state'] else 0)-(3 if not stok else 0)+2*len(po)+2*bool(uo)
        best.append((score,dd,r.row_id,r.place_as_printed,r.troops_engaged,hst,sorted(po),sorted(uo)))
    best.sort(key=lambda t:-t[0])
    res.append((s,best[:3]))
import pickle; pickle.dump(res,open('match.pkl','wb'))
for s,b in res:
    top=b[0] if b else None
    print(f"S{s['rid']}{s['k']} {s['y']}-{s['m']}-{s['d']} {s['state'][:6]:6} {s['force'][:8]:8} {s['place'][:38]:38} | "+(f"H{top[2]} sc{top[0]} dd{top[1]} {top[3][:34]} [{str(top[4])[:22]}] p{top[6]} u{len(top[7])}" if top else '-')+(f" || 2nd H{b[1][2]} sc{b[1][0]} {b[1][3][:20]}" if len(b)>1 and b[1][0]>=top[0]-1 else ''))
