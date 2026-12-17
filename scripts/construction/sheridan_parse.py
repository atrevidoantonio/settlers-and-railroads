import csv,sys
cols='rid k y m d db place state force units nations ik iw ak aw ck cw cc post mi dir note'.split()
rows=[];probs=[]
for l in open('eng_all.txt'):
    f=l.rstrip('\n').split('|')
    head=f[:10]; tail=f[10:]
    nations=tail[0]; post,mi,dr,note=tail[-4:]; counts=tail[1:-4]
    while len(counts)>7:
        if counts[-1]!='': probs.append(('drop',f[0],f[1],counts)); break
        counts.pop()
    while len(counts)<7: counts.append('')
    r=dict(zip(cols,head+[nations]+counts[:7]+[post,mi,dr,note]))
    for c in 'ik iw ak aw ck cw cc y m d'.split():
        if r[c] and not r[c].isdigit(): probs.append(('num',r['rid'],r['k'],c,r[c]))
    if r['mi'] and not r['mi'].replace('.','').isdigit(): probs.append(('mi',r['rid'],r['k'],r['mi']))
    for fo in r['force'].split('+'):
        if fo not in ('regular','volunteer','militia','civilian','unknown'): probs.append(('force',r['rid'],r['k'],r['force']))
    if r['db'] not in 'er' or not r['db']: probs.append(('db',r['rid'],r['k'],r['db']))
    rows.append(r)
keys=[(r['rid'],r['k']) for r in rows]
dups={k for k in keys if keys.count(k)>1}
print('rows',len(rows),'dups',dups); print(*probs,sep='\n')
w=csv.DictWriter(open('sheridan_engagements_draft.csv','w',newline=''),fieldnames=cols); w.writeheader(); w.writerows(rows)
