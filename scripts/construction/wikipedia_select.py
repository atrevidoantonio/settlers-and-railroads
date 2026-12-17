import csv,os,re,sys,shapefile
from shapely.geometry import shape,Point
HOME=os.environ['HOME']; D=HOME+'/mnt/Great Sioux Nation/data/'
rd=shapefile.Reader(D+'boundaries/cb_2018_us_state_20m.shp')
S=[(r.record['NAME'],shape(r.shape.__geo_interface__)) for r in rd.shapeRecords()]
def st(la,lo):
    p=Point(lo,la)
    for n,g in S:
        if g.contains(p): return n
    for n,g in S:
        if g.distance(p)<0.05: return n
    return None
NAMES=[n for n,_ in S]+['Dakota Territory','Indian Territory','Washington Territory','Oregon Territory','Arizona Territory','New Mexico Territory','Utah Territory','Nebraska Territory','Colorado Territory','Montana Territory','Wyoming Territory','Idaho Territory','Kansas Territory','Michigan Territory','Wisconsin Territory','Iowa Territory','Minnesota Territory','Florida Territory','Mississippi Territory','Northwest Territory','Ohio Country','Alta California','Republic of Texas','Dakota','Indian Territory']
ABR={'Ark':'Arkansas','Ariz':'Arizona','Calif':'California','Colo':'Colorado','Fla':'Florida','Ga':'Georgia','Ill':'Illinois','Ind':'Indiana','Kans':'Kansas','Kan':'Kansas','Ky':'Kentucky','Mich':'Michigan','Minn':'Minnesota','Mont':'Montana','Nebr':'Nebraska','Nev':'Nevada','N Mex':'New Mexico','Okla':'Oklahoma','Oreg':'Oregon','Tenn':'Tennessee','Tex':'Texas','Wash':'Washington','Wis':'Wisconsin','Wyo':'Wyoming'}
FOREIGN=re.compile(r'Canada|Upper Canada|Lower Canada|Ontario|Quebec|Québec|Nova Scotia|New Brunswick|Manitoba|Saskatchewan|Alberta|British Columbia|Mexico(?! Territory)|Chihuahua|Sonora|Coahuila|Durango|Nuevo Le|Tamaulipas|Baja|Yucat|Cuba|Philippines|Guam|Hawaii|Puerto Rico',re.I)
INDIG=re.compile(r'Indian|Native American|Indigenous|Apache|Sioux|Lakota|Dakota|Cheyenne|Arapaho|Comanche|Kiowa|Navajo|Ute|Shoshone|Bannock|Paiute|Nez Perce|Modoc|Seminole|Creek|Muscogee|Red Stick|Cherokee|Chickamauga|Shawnee|Miami|Delaware|Lenape|Wyandot|Potawatomi|Kickapoo|Sauk|Fox|Meskwaki|Ho-Chunk|Winnebago|Ojibwe|Chippewa|Ottawa|Odawa|Mohawk|Seneca|Iroquois|Haudenosaunee|Onondaga|Cayuga|Oneida|Yakama|Cayuse|Walla Walla|Palouse|Spokane|Coeur d|Rogue River|Takelma|Tututni|Klamath|Pomo|Wintu|Yana|Yuki|Wiyot|Hupa|Tolowa|Maidu|Miwok|Yokuts|Mojave|Mohave|Yavapai|Tonto|Pima|Tohono|Pueblo|Taos|Osage|Pawnee|Ponca|Omaha|Otoe|Kaw|Wichita|Caddo|Tonkawa|Lipan|Karankawa|Choctaw|Chickasaw|Natchez|Crow|Blackfeet|Piegan|Blood|Gros Ventre|Assiniboine|Arikara|Mandan|Hidatsa|Northern Cheyenne|Hunkpapa|Oglala|Brul|Minneconjou|Mescalero|Chiricahua|Jicarilla|Coyotero|Pinal|Aravaipa|Tlingit|Aleut|Alutiiq|Snake|Goshute|Timpanogos|Nisqually|Puyallup|Klickitat|Duwamish|Suquamish|Chehalis|Tillamook|Coquille|Massacre',re.I)
NOISE=re.compile(r'Wikidata battle item or Heitman row search$')
rows=list(csv.DictReader(open(D+'indian_wars/events.csv',encoding='utf-8-sig')))
out=[];drop=[]
for x in rows:
    why=None
    if x['record_type']!='engagement': why='war or campaign'
    elif x['article_kind']=='site': why='site article'
    else:
        try: y=int(float(x['start_year']))
        except: y=None
        if y is None: why='no year'
        elif y<1776: why='before 1776'
    if not why:
        try: la,lo=float(x['latitude']),float(x['longitude']); s=st(la,lo)
        except: la=lo=None; s=None
        txt=x['location_raw']+' '+x['event_title']
        if la is not None and s is None: why='outside present-day US'
        elif la is None and FOREIGN.search(txt) and not any(n in txt for n in NAMES): why='outside present-day US (text)'
        if la is not None and s in ('Hawaii',): why='Hawaii'
    if not why:
        blob=' '.join(x[k] for k in ('indigenous_side_raw','side_one_raw','side_two_raw','categories','event_title','lead_paragraph','discovered_via'))
        rel=(not NOISE.search(x['discovered_via'])) or x['indigenous_side_raw'] or x['category_victim_direction']
        if not rel and not INDIG.search(blob): why='no Indigenous party'
    x['_state']=s if not why else ''
    (drop if why else out).append((x,why))
print('kept',len(out),'dropped',len(drop))
import collections; print(collections.Counter(w for _,w in drop))
w=csv.writer(open('kept.tsv','w',newline=''),delimiter='\t')
for x,_ in out: w.writerow([x['start_date'] or x['start_year'][:4],x['event_title'],x['_state'],x['latitude'][:8],x['longitude'][:9],x['location_raw'][:60],x['indigenous_side_raw'][:50],x['settler_side_raw'][:50],x['discovered_via'][:60],x['event_url']])
import json
json.dump([[x['event_title'],w,x['start_year'][:4],x['location_raw'][:40],x['event_url']] for x,w in drop],open('dropped.json','w'))
