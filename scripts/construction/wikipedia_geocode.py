import pandas as pd, csv, math, json
g=pd.read_pickle('g.pkl')
g=g.drop_duplicates('FEATURE_ID').set_index('FEATURE_ID',drop=False)
EXTRA={'1265612':(44.4758181,-103.4268542,'Bear Butte','Meade')}
def feat(i):
    if i in EXTRA: la,lo,n,c=EXTRA[i]; return la,lo,None,None,n,c
    r=g.loc[i]; return float(r.PRIM_LAT_DEC),float(r.PRIM_LONG_DEC),float(r.SOURCE_LAT_DEC) if str(r.SOURCE_LAT_DEC) not in ('','nan','0') else None,float(r.SOURCE_LONG_DEC) if str(r.SOURCE_LONG_DEC) not in ('','nan','0') else None,r.FEATURE_NAME,r.COUNTY_NAME
def off(la,lo,mi,brg):
    d=mi*1.609/6371; b=math.radians(brg); a=math.radians(la); o=math.radians(lo)
    a2=math.asin(math.sin(a)*math.cos(d)+math.cos(a)*math.sin(d)*math.cos(b)); o2=o+math.atan2(math.sin(b)*math.sin(d)*math.cos(a),math.cos(d)-math.sin(a)*math.sin(a2))
    return math.degrees(a2),math.degrees(o2)
def km(a,b,c,d):
    r=math.radians; h=math.sin(r(c-a)/2)**2+math.cos(r(a))*math.cos(r(c))*math.sin(r(d-b)/2)**2; return 12742*math.asin(math.sqrt(h))
# title: (kind, ids, u_km, note)   kind: P point, M stream midpoint, MID midpoint of two, N north offset miles
SPEC={
"Westervelt massacre":('P',['487933'],5,"Broad Run at Floyds Fork, Jefferson County, Kentucky"),
"Brodhead's Coshocton expedition":('P',['1056840'],10,"Coshocton, Ohio"),
"Logan's raid":('M',['1066821'],40,"Shawnee towns on the Mad River, Ohio"),
"Battle of Kenapacomaqua":('P',['434037'],15,"Eel River at Logansport, Cass County, Indiana"),
"Battle of Hightower":('P',['356504'],5,"High Town, across the river from Rome, Georgia"),
"Copus massacre":('P',['1074016'],20,"Ashland County, Ohio"),
"Lively massacre":('P',['1785150'],20,"Washington County, Illinois"),
"Battle of Econfina River":('M',['293999'],20,"Econfina River, Taylor County, Florida"),
"Skull Creek massacre":('MID',['1347212','1347213'],35,"Skull Creek in Austin's colony, Texas"),
"Dressing Point massacre":('P',['1362277'],10,"near Matagorda at the mouth of the Colorado River, Texas"),
"San Sabá fight (1831)":('P',['1362610'],20,"San Saba River near the Mission Santa Cruz de San Saba, Texas"),
"Battle of the Neches":('P',['1378945'],5,"Redland, between Tyler and Ben Wheeler, Texas"),
"Battle of Bandera Pass":('P',['1351477'],3,"Bandera Pass, Texas"),
"Battle of Walker's Creek":('P',['1383915'],25,"Walker's Creek, Kendall County, Texas"),
"Sutter Buttes Massacre":('P',['1659929'],15,"Sacramento River near Sutter Buttes, California"),
"Konkow Maidu slaver massacre":('P',['1655890'],15,"near Chico, California"),
"Wagon Mound massacre":('P',['915913'],5,"near Wagon Mound, New Mexico"),
"Clark massacre":('P',['389024'],10,"mouth of the Raft River on the Snake River, Idaho"),
"Achulet massacre":('P',['222843'],5,"Achulet village near Lake Earl, Del Norte County, California"),
"Yontoket massacre":('P',['1660216'],3,"Yontocket, Del Norte County, California"),
"Halloway massacre":('P',['845730'],15,"near Wells, head of the Humboldt River, Nevada"),
"Battle of Peña Colorado Creek":('P',['1340927'],10,"Peña Colorado Creek near Marathon, Texas"),
"Gallinas massacre":('P',['1952037'],15,"Gallinas Mountains, Lincoln County, New Mexico"),
"Battle of Placito":('P',['923620'],3,"Placitas, now Lincoln, New Mexico"),
"Tonkawa massacre":('P',['1089618'],15,"near Anadarko, Oklahoma"),
"Wiseman massacre":('P',['835835'],30,"Cedar County, Nebraska"),
"Townsend Wagon Train Fight":('P',['1590292'],15,"Bozeman Trail near the Powder River and Kaycee, Wyoming"),
"Powder River Massacre":('MID',['1587205','1609064'],0,"Powder River between the mouth of Crazy Woman Creek and Arvada, Wyoming"),
"Sawyers Fight":('P',['1587386'],10,"Tongue River ford near Dayton, Wyoming"),
"Battle of Bone Pile Creek":('M',['1596780'],15,"Bone Pile Creek, Campbell County, Wyoming"),
"Battle of Rush Creek":('P',['835975'],10,"Rush Creek at the North Platte, Morrill County, Nebraska"),
"Battle of Packsaddle Mountain":('P',['1364680'],5,"Packsaddle Mountain, Llano County, Texas"),
"Wagnus massacre":('N',['1265612'],3,"two miles north of Bear Butte, South Dakota"),
"Skirmish at Fort Elliott":('P',['1384142'],10,"near Fort Elliott, Wheeler County, Texas"),
"Kelvin Grade massacre":('P',['24477'],10,"Kelvin Grade, Pinal County, Arizona"),
"Battle of Tipton's Island":('P',['443233'],10,"East Fork of the White River near Seymour, Indiana"),
"Battle of the Mimbres River":('M',['920647'],40,"Mimbres River, New Mexico"),
"Battle of Wild Cat Creek":('M',['446017'],30,"Wildcat Creek, Indiana"),
"Acton Incident":('P',['654561'],5,"Acton Township, Meeker County, Minnesota"),
"Grande Ronde massacre":('P',['1164099'],15,"Grande Ronde Valley, Union County, Oregon"),
"Goingsnake massacre":('P',['1101896'],5,"Goingsnake District, Adair County, Oklahoma"),
"Hillabee Massacre":('M',['151808'],20,"Hillabee Creek, Tallapoosa County, Alabama"),
"Zimmer massacre":('P',['1061521'],8,"Mifflin Township, Ashland County, Ohio"),
"Battle of Bishop Creek":('M',['257090'],10,"Bishop Creek, Inyo County, California"),
"Battle of Walla Walla":('P',['1512769'],20,"Walla Walla Valley, Washington"),
"White massacre":('P',['899853'],10,"Point of Rocks, between Rock Creek and the Whetstone Branch, New Mexico"),
"Padre Canyon incident":('P',['32622'],5,"Padre Canyon near Leupp, Arizona"),
}
NOTFOUND={"Kern and Sutter massacres","Rancheria Tulea massacre","Battle of Pecos River","Utter Party Massacre"}
out={}
for t,(k,ids,u,note) in SPEC.items():
    if k=='P': la,lo,_,_,n,c=feat(ids[0]); cite=f"GNIS feature {ids[0]}, {n}"
    elif k=='M':
        la,lo,sla,slo,n,c=feat(ids[0]); la,lo=(la+sla)/2,(lo+slo)/2; cite=f"GNIS feature {ids[0]}, {n} (midpoint of mouth and source)"
    elif k=='MID':
        a=feat(ids[0]); b=feat(ids[1]); la,lo=(a[0]+b[0])/2,(a[1]+b[1])/2; u=max(u,round(km(a[0],a[1],b[0],b[1])/2)); cite=f"GNIS features {ids[0]} and {ids[1]}, {a[4]} and {b[4]} (midpoint)"
    elif k=='N':
        la,lo,_,_,n,c=feat(ids[0]); la,lo=off(la,lo,2,0); cite=f"GNIS feature {ids[0]}, {n}; 2 miles north"
    out[t]=dict(lat=round(la,4),lon=round(lo,4),u=u,place_note=note,gnis=cite)
json.dump({'located':out,'notfound':sorted(NOTFOUND)},open('wiki_geo.json','w'),indent=0)
print(len(out)); [print(t,v['lat'],v['lon'],v['u']) for t,v in out.items() if t in('Powder River Massacre','Skull Creek massacre','Wagnus massacre')]
