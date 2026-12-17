import re, glob, csv, sys
MON={'jan':1,'feb':2,'mch':3,'mar':3,'march':3,'apr':4,'april':4,'may':5,'june':6,'jun':6,'july':7,'jul':7,'aug':8,'sept':9,'sep':9,'oct':10,'nov':11,'dec':12}
def mon(tok):
    return MON.get(tok.lower().rstrip('.'))
def parse_date(year, s):
    s=s.replace("'65","1865")
    m=re.match(r"([A-Za-z]+)\.?\s*(\d+|—)?(?:\s*(?:and|-)\s*(?:([A-Za-z]+)\.?\s*)?(\d+))?(?:,\s*(\d{4}))?",s)
    m1=mon(m.group(1)); d1=m.group(2); d1=None if d1 in (None,'—') else int(d1)
    m2=mon(m.group(3)) if m.group(3) else (m1 if m.group(4) else None)
    d2=int(m.group(4)) if m.group(4) else None
    y2=int(m.group(5)) if m.group(5) else (year+1 if m2 and m1 and m2<m1 else year)
    return m1,d1,(y2 if m2 else None),m2,d2
rows=[]
for f in sorted([sys.argv[1]]):
    page=section=None
    for line in open(f,encoding='utf-8'):
        line=line.rstrip('\n')
        if not line.strip(): continue
        if line.startswith('#'):
            page,section=line[1:].split('|',1); continue
        y,date,nature,loc,troops=line.split('|')
        y=int(y); m1,d1,y2,m2,d2=parse_date(y,date)
        loss=re.search(r'(Union loss[^.]*(?:\.[^A-Z(]*)?(?:Total, \d+\.)?|Loss, [^.]*\.)',troops)
        rows.append(dict(section=section.split(' (')[0].replace(' index only',''),section_note=section,page=page,year=y,date_printed=date,month=m1,day=d1,end_year=y2,end_month=m2,end_day=d2,nature=nature,location=loc,troops=troops,union_loss=loss.group(1).strip() if loss else ''))
w=csv.DictWriter(open(sys.argv[2],'w',newline='',encoding='utf-8'),fieldnames=list(rows[0].keys()))
w.writeheader(); w.writerows(rows)
print(len(rows))
