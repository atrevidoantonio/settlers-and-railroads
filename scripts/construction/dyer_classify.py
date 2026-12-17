import pandas as pd, re, sys
d=pd.read_csv(sys.argv[1])
d.insert(0,'dyer_id',[f"d-{i+1:03d}" for i in range(len(d))])
OUT={}
def out(idx,reason):
    for i in idx: OUT[i]=reason
out([20],'pursuit of Confederate sympathizers (Showalter\'s party)')
out([28],'California Column march against Confederates (Carleton\'s expedition)')
out([67],'occupation, no engagement')
out(range(88,110),'Civil War operations in eastern Kansas and on the Missouri border')
out([112,113,114,116,121,122,124,125,126],'Civil War operations in eastern Kansas and on the Missouri border')
out([175,176],'Confederate occupation of Arizona (Picacho Pass, Tucson)')
out([332,333,334,336,338],'abandonment or surrender of posts, no Indigenous party named')
out([335,337,346,347,348,349,350,351,353,354,355,356,357,358],'Confederate invasion of New Mexico (Sibley campaign)')
out([339,341,342,343,345],'Confederate front at Fort Craig, 1861 (Official Records, Series I, Vol. 4, pp. 26-29, for Canada Alamosa and Fort Thorn)')
out([123,136],'Civil War operations in eastern Kansas and on the Missouri border')
out([286],'Civil War operations in Indian Territory')
DUP={282:'d-284'}
MATCH={1:'429',2:'m-281',4:'m-283',5:'m-284',6:'m-286',7:'m-287',8:'m-288',9:'m-289',10:'m-290',11:'m-291',12:'m-293',13:'m-295',
 15:'454',26:'m-308',27:'m-308',29:'m-311',31:'m-313',34:'m-314',37:'m-315',39:'m-317',44:'m-321',45:'m-322',50:'m-331',51:'m-332',
 53:'m-335',60:'m-347',61:'m-348',64:'m-355',65:'m-356',68:'m-358',73:'m-360',87:'m-361',74:'m-363',76:'m-364',
 154:'w-battle-of-redwood-ferry',155:'w-battle-of-fort-ridgely',156:'w-battles-of-new-ulm',157:'w-battle-of-birch-coulee',158:'w-battle-of-birch-coulee',
 159:'w-attack-on-hutchinson',161:'w-battle-of-wood-lake',173:'w-first-battle-of-adobe-walls',398:'w-first-battle-of-adobe-walls',174:'w-battle-of-dove-creek',
 191:'891',192:'w-battle-of-fort-buchanan',211:'w-sand-creek-massacre',213:'w-battle-of-julesburg',214:'w-raid-on-godfrey-ranch',216:'w-american-ranch-massacre',
 235:'w-battle-of-big-mound',236:'w-battle-of-dead-buffalo-lake',237:'w-battle-of-stony-lake',240:'w-battle-of-whitestone-hill',244:'w-battle-of-killdeer-mountain',
 245:'w-battle-of-the-badlands',265:'w-battle-of-platte-bridge',266:'w-battle-of-bone-pile-creek',267:'w-powder-river-massacre',281:'w-tonkawa-massacre',
 297:'w-battle-of-mud-springs',298:'w-battle-of-rush-creek',325:'w-battle-of-mud-lake',331:'423',379:'w-battle-of-pecos-river',384:'w-battle-of-mount-gray',
 386:'w-skirmish-in-doubtful-canyon',420:'w-bear-river-massacre',421:'w-bear-river-massacre'}
NOTES={27:'Dyer lists Owens River Valley and Bishop\'s Creek separately for April 9, 1862, same company; treated as one engagement with d-027',
 50:'Madley dates the killing before March 22, 1863; Dyer March 21',51:'Madley March 23; Dyer March 24',76:'Madley May 2; Dyer May 1',45:'Madley August 24; Dyer August 23',
 60:'Madley July 8; Dyer July 9',65:'Madley December 25 to 27 at Christmas Prairie near Bald Mountain; Dyer places it at Fort Gaston',
 156:'Wikipedia dates the battles from August 19; Dyer August 25 to 26',214:'Wikipedia January 15; Dyer January 14',245:'Wikipedia August 7; Dyer August 8',
 267:'Wikipedia August 17; Dyer August 16',281:'Wikipedia October 24, 1862; Dyer October 21; see also Dyer\'s Texas entry "Wachita Indian Agency" (d-171)',
 386:'Wikipedia and the Official Records give May 3, 1864; Dyer prints May 15; same company (Co. I, 5th California Infantry)',
 420:'Dyer prints the Bear River fight twice, January 26 (with the losses) and January 29; Wikipedia and Madley-era sources date it January 29',
 398:'Dyer prints Adobe Walls twice: Texas, "Brent\'s Old Fort", November 24, and New Mexico, November 25',173:'see d-399',
 158:'Dyer prints Birch Coolie twice (September 2, and September 2 to 3)',1:'Heitman lists Detach B, 6th Infantry; Dyer 4th and 7th Infantry',
 15:'Heitman places it at Goose Lake; Dyer "Pitt Valley"',379:'Wikipedia January 4, 1864 (Navajo raiders); Dyer lists Apaches on the Army side',
 380:'possibly the same fight as d-380 (Wikipedia "Battle of Pecos River", January 4)',170:'possibly the Tonkawa massacre (Wikipedia, October 24, 1862) misdated',
 287:'listed under Indian Territory; losses equal to some reports of Sand Creek',282:'same date, place and regiment as d-284 one year later (11th Ohio Cavalry served in Wyoming from 1862); merged into d-284',132:'Dyer prints it under the 1865 heading; its place in the sequence and the index give 1864'}
NAMED_PAT=re.compile(r"Indian(s| attack| fight| Attack)|Snake|Sioux|Navajo|Ponca|Loyal Delawares|Indian prisoners",re.I)
def opp(r):
    t=f"{r.nature} {r.location} {r.troops}"
    if re.search(r'Indian Home Guard|Indian Scouts|Indpt\. Company Indian Scouts',t) and not re.search(r'against .*Indians|with Indians|Indian attack|Indian fight|Massacre by Indians|Indian Attack|Ponca Indians|Snake Indians|Sioux Indians|Navajo Indians',t): return ''
    m=re.findall(r'(?i)(Massacre by Indians|Indian fight|Indian [Aa]ttack[^.]*|against (?:Sioux |Snake |Navajo )?Indians[^.]*|with (?:Ponca )?Indians|with Indians|Loyal Indians|Loyal Delawares and Shawnees|Attack by Citizens on Indian prisoners)',t)
    return '; '.join(dict.fromkeys(m))
def force(t):
    t=str(t); f=[]
    if 'Confederate' in t: f.append('confederate')
    if re.search(r'UNITED STATES\s*—\s*(?!2d Vols|1st Infantry Vols|3d Volunteers|54th Colored|62d Colored|81st Colored)|U\. S\. Riflemen|Regulars|U\. S\. Forces|U\. S\. Troops|Crittenden',t): f.append('regular')
    if re.search(r'(CALIFORNIA|California|OREGON|WASHINGTON|NEVADA|NEW MEXICO|COLORADO|KANSAS|IOWA|NEBRASKA|MINNESOTA|DAKOTA|OHIO|MISSOURI|WISCONSIN|INDIANA|ARKANSAS)\s*—|Vols|Volunteers|Colored|INDEPENDENT SCOUTS|Indian Scouts|Pawnee Scouts|Omaha Scouts|Capt\. Henry Booth|Mounted Rangers|Renville Rangers',t): f.append('volunteer')
    if re.search(r'Militia|Home Guard(?! .*Indian)|Renville Home Guard|State Troops|Border Regiment',t) and 'Indian Home Guard' not in t.split('Renville')[0][-0:] : f.append('militia')
    if re.search(r'Citizens|Ranchmen|Settler|Train|Cattle Herders|wagon',t,re.I): f.append('civilian')
    if re.search(r'Citizens|Ranchmen|Cattle Herders|Settler',t): 
        if 'civilian' not in f: f.append('civilian')
    if re.search(r'\(Detachments?\) and Volunteers',t): f=['militia' if x=='volunteer' else x for x in f]+(['militia'] if 'volunteer' not in f else [])
    return '; '.join(dict.fromkeys(f)) or 'not stated'
def scouts(t):
    m=re.findall(r'(Pawnee Scouts|Omaha Scouts \([^)]*\)|Indpt\. Company Indian Scouts|Indian Scouts|Apaches and Citizens|Indian Home Guard[^.;]*|Loyal Delawares and Shawnees)',str(t))
    return '; '.join(dict.fromkeys(m))
CONTAINER=re.compile(r'^(Expedition|Scout|Scouts|Operations|Pursuit and capture|Pursuit|Occupation|Evacuation|Abandonment|Surrender|Seizure|Capture)$')
rows=[]
for i,r in d.iterrows():
    o=opp(r)
    if i in DUP: cls='duplicate'
    elif i in OUT: cls='out'
    elif i in MATCH: cls='matched'
    elif o: cls='named'
    else: cls='theatre'
    rows.append(dict(classification=cls,out_reason=OUT.get(i,''),opponent_in_entry=o,matched_id=MATCH.get(i,DUP.get(i,'')),
        event_type='expedition, scout or operations' if CONTAINER.match(r.nature) else 'engagement',
        force=force(r.troops),indian_scouts_or_allies=scouts(r.troops),note=NOTES.get(i,'')))
d=pd.concat([d,pd.DataFrame(rows)],axis=1)
# fix: Indian Home Guard regiments were federal volunteers
d.loc[d.troops.fillna('').str.contains('Indian Home Guard'),'force']=d.loc[d.troops.fillna('').str.contains('Indian Home Guard'),'force'].str.replace('; militia','').str.replace('militia','volunteer')
d['dyer_edition']='Frederick H. Dyer, A Compendium of the War of the Rebellion (Des Moines: Dyer Publishing Company, 1908), Part II'
d.to_csv(sys.argv[2],index=False,encoding='utf-8')
print(d.classification.value_counts()); print(pd.crosstab(d.section,d.classification))
print(d.force.value_counts())
