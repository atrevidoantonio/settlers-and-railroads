import pickle,csv,os,pandas as pd
res=pickle.load(open('match.pkl','rb'))
H=pd.read_csv(os.environ['HOME']+'/mnt/Great Sioux Nation/data/heitman/heitman_engagements_hostile_indians.csv').set_index('row_id')
OV_YES={'1a':1111,'4a':1146,'10c':1166,'33a':1180,'41c':1188,'58a':1204,'59b':1205,'77a':1213,'102a':1247,'106a':1251,'112a':1260,'113a':1262,'113b':1263,
'123a':1269,'135a':1282,'140a':1295,'140b':1295,'151a':1318,'155a':1324,'155b':1325,'159c':1332,'161a':1336,'172a':1358,'175a':1358,'174a':1360,'185b':1377,
'191a':1397,'205a':1418,'217a':1439,'222a':1473,'224a':1480,'224b':1480,'225a':1483,'228a':1484,'228b':1484,'232a':1487,'247a':1521,'250a':1536,'260a':1543,
'261a':1546,'268a':1555,'274a':1562,'289a':1578,'351a':1606,'364a':1608,'373a':1617,'377a':1621,'432a':1652,'445a':1656,'474a':1679,'498a':1688,'499a':1688,
'499b':1688,'499c':1688,'499d':1688,'499e':1688,'501b':1688,'501a':1690,'505b':1694,'508a':1696,'521a':1703,'527a':1701,'552a':1714,'552b':1717,'557a':1730,
'559a':1731,'562b':1732,'566a':1735,'567b':1741,'567c':1742,'569a':1745,'570a':1747,'572a':1748,'573a':1749,'579a':1752,'584a':1755,'600a':1768,'601a':1771,
'607a':1781,'607b':1781,'608a':1783,'565a':1738,'564a':1733,'598d':1766,'598a':1763,'211a':1433,'207a':1429,'234a':1491,'234b':1490,'399b':1629,'404a':1633,
'406a':1638,'402a':1632,'553a':1723,'549a':1707,'34a':1179,'37a':1184,'31a':1176,'24a':1173,'195a':1402,'254a':1533,'555b':1728,'585a':1756,'600c':1770,'552c':1716,'8a':1179,'9a':1179,'11a':1179}
BASIS={k:'date, units; daily report of the fights Sheridan sums on p. 13' for k in ('8a','9a','11a')}
OV_NO={'162a','101a','159a','159b','160c','237a','560a','573b','103b','7a','541a','545a','598c','598e','571a','59a','41b'}
CIV_ONLY=lambda s: s['force']=='civilian'
out=[]
for s,b in res:
    key=s['rid']+s['k']
    hid=None; basis=''; status=''
    if key in OV_YES:
        hid=OV_YES[key]; status='confirmed by review'
        cand=[c for c in b if c[2]==hid]
        basis=BASIS.get(key) or ('date, '+('place, ' if cand and cand[0][6] else '')+('units' if cand and cand[0][7] else 'context')).strip(', ')
    elif key not in OV_NO and b:
        sc,dd,rid,pl,tr,hst,po,uo=b[0]
        lim=3 if s['db']=='r' else 1
        trn=isinstance(tr,str)
        if dd<=lim and sc>0 and (uo or po) and not (CIV_ONLY(s) and trn and not uo):
            hid=rid; status='confirmed'; basis='date, '+', '.join(x for x,v in (('place',po),('units',uo)) if v)
    out.append(dict(key=key,rid=s['rid'],k=s['k'],hid=hid,status=status,basis=basis))
import collections
print(collections.Counter(bool(o['hid']) for o in out))
hm=collections.Counter(o['hid'] for o in out if o['hid'])
print('heitman rows matched',len(hm),'multi',{k:v for k,v in hm.items() if v>1})
pickle.dump(out,open('decide.pkl','wb'))
# show auto matches for audit
S={s['rid']+s['k']:s for s,_ in res}
for o in (out if __import__("sys").argv[1:] else []):
    if o['hid'] and o['status']=='confirmed':
        s=S[o['key']]; h=H.loc[o['hid']]
        print(f"S{o['key']:5} {s['y']}-{s['m']}-{s['d']} {s['place'][:30]:30} | H{o['hid']} {h.date_text} {str(h.place_as_printed)[:30]:30} | {o['basis']}")
