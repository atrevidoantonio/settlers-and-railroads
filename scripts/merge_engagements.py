import json, math, re, sys
from pathlib import Path
import pandas as pd
import shapefile
from shapely.geometry import shape, Point
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
HEIT = ROOT / 'data' / 'heitman'

reader = shapefile.Reader(str(ROOT / 'data' / 'boundaries' / 'cb_2018_us_state_20m.shp'))
states = [(rec['NAME'], shape(sh.__geo_interface__)) for sh, rec in zip(reader.shapes(), reader.records())]
tree = STRtree([s for _, s in states])

def state_at(lat, lon):
    p = Point(lon, lat)
    for i in tree.query(p):
        if states[i][1].contains(p):
            return states[i][0]
    hits = tree.query_nearest(p, max_distance=0.15)
    return states[hits[0]][0] if len(hits) else None

def km(a, b, c, d):
    r = math.radians
    h = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))

def clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return v

# Posts
gaz = pd.read_csv(HEIT / 'army_posts_gazetteer.csv')
gaz = gaz[gaz.latitude.notna()].copy()
east = {'Alabama', 'Georgia', 'South Carolina', 'North Carolina', 'Virginia', 'West Virginia', 'Tennessee',
        'Kentucky', 'Mississippi', 'Louisiana', 'Arkansas', 'Maryland', 'District of Columbia', 'Delaware',
        'Pennsylvania', 'New Jersey', 'New York', 'Ohio', 'Indiana', 'Illinois', 'Missouri', 'Massachusetts',
        'Connecticut', 'Rhode Island', 'New Hampshire', 'Vermont', 'Maine', 'Florida'}
civil_war_only = gaz.state.isin(east) & (gaz.established >= 1861) & (gaz.abandoned <= 1877)
excluded = gaz[civil_war_only]
gaz = gaz[~civil_war_only]

posts = []
for r in gaz.itertuples():
    posts.append(dict(n=r.name, k=r.type, st=r.state, a=int(r.established), b=int(r.abandoned),
                      lat=round(r.latitude, 4), lon=round(r.longitude, 4), ds='rg393',
                      loc=r.location_accuracy.split(';')[0], ls=clean(r.location_source)))

def near_existing(lat, lon, tol=3):
    return any(km(lat, lon, p['lat'], p['lon']) < tol for p in posts)

out1871 = pd.read_csv(HEIT / 'army_posts.csv')
out1871['latitude'] = pd.to_numeric(out1871.latitude, errors='coerce')
out1871['longitude'] = pd.to_numeric(out1871.longitude, errors='coerce')
for r in out1871.itertuples():
    if pd.isna(r.latitude) or near_existing(r.latitude, r.longitude):
        continue
    start = int(r.active_from) if str(r.active_from).isdigit() else 1871
    end = int(r.abandoned_year) if str(r.abandoned_year).replace('.0', '').isdigit() else 1871
    name = re.sub(r'\bMc([a-z])', lambda m: 'Mc' + m.group(1).upper(), r.post_name)
    name = re.sub(r'^Post Of ', 'Post of ', name)
    kind = 'camp' if name.startswith('Camp') else 'fort' if name.startswith('Fort') else 'post'
    posts.append(dict(n=name, k=kind, st=state_at(r.latitude, r.longitude), a=start, b=max(end, 1871),
                      lat=round(r.latitude, 4), lon=round(r.longitude, 4), ds='qm1871',
                      loc='documented', ls=None))

supp = pd.read_csv(HEIT / 'army_posts_supplement.csv')
supp['latitude'] = pd.to_numeric(supp.latitude, errors='coerce')
supp['longitude'] = pd.to_numeric(supp.longitude, errors='coerce')
for r in supp.itertuples():
    if pd.isna(r.latitude) or near_existing(r.latitude, r.longitude, 1):
        continue
    years = [int(y) for y in re.findall(r'\b(1[78]\d\d)', str(r.active_periods))]
    name = re.sub(r'\s*\(.*?\)', '', r.post_name).strip()
    name = re.sub(r',.*$', '', name)
    posts.append(dict(n=name, k='fort' if name.startswith('Fort') else 'camp' if name.startswith('Camp') else 'post',
                      st=state_at(r.latitude, r.longitude), a=min(years), b=max(years),
                      lat=round(r.latitude, 4), lon=round(r.longitude, 4), ds='doc',
                      loc='documented', ls=clean(r.source_citation), url=clean(r.source_url), per=r.active_periods))

deduped = []
for p in posts:
    twin = next((q for q in deduped if q['n'] == p['n'] and km(p['lat'], p['lon'], q['lat'], q['lon']) < 25), None)
    if twin:
        twin['a'], twin['b'] = min(twin['a'], p['a']), max(twin['b'], p['b'])
    else:
        deduped.append(p)
posts = deduped
posts.sort(key=lambda p: (p['a'], p['n']))
for i, p in enumerate(posts):
    p['id'] = i

# Engagements
e = pd.read_csv(HEIT / 'heitman_engagements_hostile_indians.csv')
status_label = {
    'place-name match': 'Placed from the place named in Heitman’s entry',
    'documented accounts': 'Identified from documented accounts of the engagement',
    'documented account': 'Identified from a documented account of the engagement',
    'Wikipedia': 'Identified from a published account of the engagement',
    'an article': 'Identified from a published account and placed at the site it names',
    'historical marker': 'Identified from a historical marker at the site',
}
def method(s):
    if s.startswith('place-name match'):
        return 'p'
    if 'Gemini' in s or 'documented account' in s:
        return 'd'
    if 'Wikipedia' in s or 'article' in s:
        return 'a'
    if 'marker' in s:
        return 'm'
    return 'd'

def tidy_cite(c):
    c = clean(c) or ''
    c = re.sub(r';?\s*identified with Gemini[^;]*', '', c)
    return c.strip(' ;')

eng = []
for r in e.itertuples():
    st = state_at(r.latitude, r.longitude)
    eng.append(dict(id=int(r.row_id), y=int(r.year), m=clean(r.month) and int(r.month), d=clean(r.day) and int(r.day),
                    p=r.place_as_printed.strip(), ps=clean(r.state_or_territory), t=clean(r.troops_engaged),
                    sc=bool(r.indian_scouts_present), w=r.conflict, pg=int(r.heitman_page), pdf=int(r.pdf_page),
                    lat=round(r.latitude, 4), lon=round(r.longitude, 4), u=clean(r.uncertainty_km),
                    mt=method(r.location_status), c=tidy_cite(r.location_source_citation),
                    st=st or 'Mexico'))

NOT_INDIGENOUS = {1829, 1830, 1831, 1832, 1833, 1834}
DUPLICATES = {453}
eng = [x for x in eng if x['id'] not in NOT_INDIGENOUS | DUPLICATES]
# Sheridan's Record of Engagements: sources, forces and engagements not in Heitman
SHER = ROOT / 'data' / 'sheridan'
FORCES = ['regular', 'volunteer', 'militia', 'civilian']
SCOUTS = re.compile(r'Indian scouts|Pawnee|Crow scouts|Seminole|Tonkawa|Navajo scouts|Shoshones|Pueblo scouts|Ree scouts', re.I)
sher = pd.read_csv(SHER / 'sheridan_engagements.csv', dtype=str, keep_default_na=False).to_dict('records')
pairs = pd.read_csv(HEIT / 'heitman_sheridan_pairs.csv', dtype=str, keep_default_na=False).to_dict('records')
sher_by_id = {r['sheridan_id']: r for r in sher}
page_key = lambda s: int(re.match(r'\d+', s).group())
cap = lambda s: s[:1].upper() + s[1:] if s else s
PLACE_FOR = {'s-125a': 'Pursuit from Fort Stanton'}

for x in eng:
    x['src'] = ['heitman']
    x['force'] = ['regular', 'civilian'] if x['t'] and re.search(r'citizen', x['t'], re.I) else ['regular']

eid = {x['id']: x for x in eng}
for p in pairs:
    x = eid.get(int(p['heitman_row_id']))
    if x is None:
        continue
    if 'sheridan' not in x['src']:
        x['src'].append('sheridan')
    x['sp'] = sorted(set(x.get('sp', [])) | {p['sheridan_page']}, key=page_key)
    r = sher_by_id.get(p['sheridan_id'])
    if r:
        x.setdefault('_sher', []).append(r)
        x['force'] = [f for f in FORCES if f in x['force'] or f in r['force'].split(';')]
        if r['nations']:
            x['sn'] = '; '.join(filter(None, [x.get('sn'), r['nations']]))

def short_cite(s):
    if ' | ' in s:
        src, rest = s.split(' | ', 1)
        return src + '; ' + short_cite(rest)
    out = []
    for part in re.split(r' and (?=GNIS|location of|[A-Z][a-z]+ [A-Z])', s):
        g = re.match(r'GNIS (\d+) ([^,]+)', part)
        h = re.match(r'location of Heitman row (\d+)', part)
        if g:
            out.append(f'GNIS feature {g.group(1)}, {g.group(2)}')
        elif h:
            out.append(titled(int(h.group(1))))
        else:
            out.append(re.sub(r'\s*\(.*$', '', part) if 'Army posts gazetteer' in part else part)
    return '; '.join(out)

titled = lambda hid: 'location of Heitman’s entry “' + re.sub(r',\s*[A-Z][a-z]*\.?\s*[A-Z]?[a-z]*$', '', eid[hid]['p']).replace('Ft ', 'Fort ') + '”'

for r in sher:
    if r['heitman_row_id'] or not r['latitude']:
        continue
    lat, lon = float(r['latitude']), float(r['longitude'])
    x = dict(id=r['sheridan_id'], y=int(r['year']), m=int(r['month']) if r['month'] else None, d=int(r['day']) if r['day'] else None,
             p=PLACE_FOR.get(r['sheridan_id']) or cap(r['place_as_printed']), ps=r['state_as_printed'] or None,
             t=cap(r['units']) or None, sc=bool(SCOUTS.search(r['units'])), w=None, pg=None,
             lat=round(lat, 4), lon=round(lon, 4), u=float(r['uncertainty_km']), mt='s', c=short_cite(r['location_source']),
             st=state_at(lat, lon) or 'Mexico', src=['sheridan'], sp=[r['sheridan_page']],
             force=[f for f in FORCES if f in r['force'].split(';')], _sher=[r])
    if r['nations']:
        x['sn'] = r['nations']
    eng.append(x)

# Wikipedia articles: sources for matched rows, and engagements not in Heitman or Sheridan
WIKI = ROOT / 'data' / 'wikipedia'
import nations as _nat
wiki = pd.read_csv(WIKI / 'wikipedia_engagements.csv', dtype=str, keep_default_na=False).to_dict('records')
for r in wiki:
    link = [r['title'], r['url']]
    if r['matched_row_ids']:
        for mid in r['matched_row_ids'].split(';'):
            x = eid.get(int(mid)) if mid.isdigit() else next((o for o in eng if o['id'] == mid), None)
            if x is None:
                continue
            if 'wikipedia' not in x['src']:
                x['src'].append('wikipedia')
            x.setdefault('wk', []).append(link)
            if r['indigenous_side']:
                x['wn'] = '; '.join(filter(None, [x.get('wn'), r['indigenous_side']]))
        continue
    if not r['latitude']:
        continue
    lat, lon = float(r['latitude']), float(r['longitude'])
    x = dict(id=r['wikipedia_id'], y=int(r['year']), m=int(r['month']) if r['month'] else None, d=int(r['day']) if r['day'] else None,
             p=r['title'], ps=None, t=None, sc=False, w=None, pg=None,
             lat=round(lat, 4), lon=round(lon, 4), u=float(r['uncertainty_km']), mt='w', c=r['location_source'],
             st=state_at(lat, lon) or 'Mexico', src=['wikipedia'], wk=[link],
             force=[f for f in FORCES if f in r['force'].split(';')], _wiki=r)
    lead = re.sub(r'\b(?:[A-Z][\w’\']*\s)+Creek\b', '', r['lead'])
    if _nat.match(r['indigenous_side']):
        for word in re.findall(r'[A-Z][a-z]+', r['other_side']):
            if _nat.match(word):
                lead = re.sub(r'\b' + word + r's?\b', '', lead)
    x['wn'] = ' '.join([r['indigenous_side'], lead])
    eng.append(x)

# Madley, An American Genocide (2016), appendices: sources for matched rows, and engagements in no other source
MADLEY = ROOT / 'data' / 'madley'
madley = pd.read_csv(MADLEY / 'madley_engagements.csv', dtype=str, keep_default_na=False).to_dict('records')
madley_geo = json.loads((MADLEY / 'madley_geo.json').read_text(encoding='utf-8'))
madley_cas = {}
for r in madley:
    if madley_geo.get(r['id'], '') == 'EX':
        continue
    pages = [p.strip() for p in r['madley_pages'].split(';')]
    if not r['id'].startswith('m-'):
        x = eid.get(int(r['id'])) if r['id'].isdigit() else next((o for o in eng if o['id'] == r['id']), None)
        if x is None:
            continue
        if 'madley' not in x['src']:
            x['src'].append('madley')
        x['mp'] = pages
        madley_cas[x['id']] = r
        continue
    g = madley_geo.get(r['id'])
    if not g:
        continue
    x = dict(id=r['id'], y=int(r['year']), m=int(r['month']) if r['month'] else None, d=int(r['day']) if r['day'] else None,
             p=r['place'], ps=r['state_as_printed'] or None, t=r['troops'] or None, sc=False, w=None, pg=None,
             lat=g['lat'], lon=g['lon'], u=float(g['u']), mt='g',
             c='; '.join(seg for seg in re.sub(r',\s*not [^;]*', '', re.sub(r'^Correction:\s*', '', g['c'])).split('; ') if not seg.startswith('Madley (2016)')),
             st=r['present_state'] or state_at(g['lat'], g['lon']), src=['madley'], mp=pages,
             force=[f for f in FORCES if f in r['force'].split('; ')])
    if r['nations']:
        x['mn'] = r['nations']
    madley_cas[x['id']] = r
    eng.append(x)

# Dyer, A Compendium of the War of the Rebellion (1908), Part II: sources for matched rows, and engagements in no other source
DYER = ROOT / 'data' / 'dyer'
dyer = pd.read_csv(DYER / 'dyer_engagements.csv', dtype=str, keep_default_na=False).to_dict('records')
dyer_geo = json.loads((DYER / 'dyer_geo.json').read_text(encoding='utf-8'))
FORCES.append('confederate')
STATE_WORD = re.compile(r'\b(UNITED STATES|CALIFORNIA|California|OREGON|WASHINGTON|NEVADA|NEW MEXICO|COLORADO|KANSAS|IOWA|NEBRASKA|MINNESOTA|DAKOTA|OHIO|MISSOURI|WISCONSIN|INDIANA|ARKANSAS|TEXAS)\s*—\s*')
def dyer_troops(t):
    t = re.sub(r'\s*(?:Union loss|Loss)[^.]*(?:\.[^A-Z(]*)?(?:Total, \d+\.)?', '', t)
    t = STATE_WORD.sub(lambda m: ('U.S.' if m.group(1) == 'UNITED STATES' else m.group(1).title()) + ' ', t)
    t = re.sub(r'\bINDEPENDENT SCOUTS\b', 'Independent Scouts', t).replace('“', '').replace('”', '').replace('"', '')
    t = re.sub(r'(?<!\bCo)(?<!\bCos)(?<!Arty)(?<!Vols)(?<!Capt)(?<!Lieut)(?<!Indpt)(?<!\bU\.S)(?<!\b[A-Z])\.\s+(?=[A-Z])', '; ', t).strip(' .;')
    return t[:1].upper() + t[1:] if t and t != '(No Reports)' else None
def dyer_loss(s):
    m = re.match(r'Union loss, (.*?)\.(?: Total, \d+\.)?$', s)
    return m.group(1) if m and re.search(r'\d', m.group(1)) else None
by_key = {str(x['id']): x for x in eng}
DYER_PLACE = {'d-242': 'Affair with Ponca Indians', 'd-410': 'Organ Mountains', 'd-170': 'Pecos River'}
for r in dyer:
    if r['classification'] not in ('matched', 'named', 'theatre') or r['event_type'] != 'engagement':
        continue
    forces = [f for f in r['force'].split('; ') if f in FORCES]
    loss = dyer_loss(r['union_loss'])
    if r['matched_id']:
        x = by_key.get(r['matched_id'])
        if x is None:
            continue
        if 'dyer' not in x['src']:
            x['src'].append('dyer')
        x['dp'] = sorted(set(x.get('dp', [])) | {r['page']})
        x.setdefault('_force0', list(x['force']))
        x['force'] = [f for f in FORCES if f in x['force'] or f in forces]
        if loss:
            x.setdefault('_dl', loss)
        continue
    g = dyer_geo.get(r['dyer_id'])
    if not g:
        continue
    num = lambda v: int(float(v)) if v else None
    x = dict(id=r['dyer_id'], y=int(r['year']), m=num(r['month']), d=num(r['day']),
             p=DYER_PLACE.get(r['dyer_id']) or (lambda v: v[:1].upper() + v[1:])(re.sub(r'^(?:on|in|at|of) ', '', r['location'])), ps=r['section'], t=dyer_troops(r['troops']),
             sc=bool(r['indian_scouts_or_allies']) and 'Apaches and Citizens' not in r['indian_scouts_or_allies'], w=None, pg=None,
             lat=g['lat'], lon=g['lon'], u=float(g['u']), mt=g.get('m', 'y'), c=g['c'],
             st=state_at(g['lat'], g['lon']) or 'Mexico', src=['dyer'], dp=[r['page']], force=forces)
    if loss:
        x['_dl'] = loss
    if r['opponent_in_entry']:
        x['dn'] = r['opponent_in_entry']
    eng.append(x)
by_key = {str(x['id']): x for x in eng}
for r in dyer:
    if r['classification'] == 'duplicate' and r['matched_id'] in by_key:
        x = by_key[r['matched_id']]
        x['dp'] = sorted(set(x.get('dp', [])) | {r['page']})

def wtally(r, side, words, cols):
    vals = [r[f'{side}_{c}'] for c in cols]
    if not any(vals):
        return None
    return ', '.join(f'{v} {w}' for v, w in zip(vals, words) if v and v != '0') or 'None'

def tally(rows, cols, words):
    vals = [sum(int(r[c]) for r in rows if r[c]) if any(r[c] for r in rows) else None for c in cols]
    if all(v is None for v in vals):
        return None
    if not any(vals):
        return 'None'
    return ', '.join(f'{v} {w}' for v, w in zip(vals, words) if v)

import nations as nation_attribution
nation_attribution.attribute(eng, HEIT / 'heitman_casualties_nations.csv')
for x in eng:
    rows = [r for r in x.pop('_sher', []) if 'daily report' not in r['match_basis']]
    wr = x.pop('_wiki', None)
    x.pop('wn', None)
    if wr and not x.get('ci') and not x.get('ca') and not x.get('cv'):
        x['ci'] = wtally(wr, 'indigenous', ['killed', 'wounded', 'captured'], ['killed', 'wounded', 'captured'])
        other = wtally(wr, 'other', ['killed', 'wounded', 'captured'], ['killed', 'wounded', 'captured'])
        if other:
            f0 = x.get('_force0', x['force'])
            x['cv' if f0 == ['civilian'] else 'ca' if f0 else 'co'] = other
        x['cs'] = 'wikipedia'
    x.pop('sn', None)
    if rows and not x.get('ci'):
        x['ci'] = tally(rows, ['indigenous_killed', 'indigenous_wounded'], ['killed', 'wounded'])
        x['ca'] = tally(rows, ['army_killed', 'army_wounded'], ['killed', 'wounded'])
        x['cv'] = tally(rows, ['citizens_killed', 'citizens_wounded', 'citizens_captured'], ['killed', 'wounded', 'captured'])
        x['cs'] = 'sheridan'
    for k in ('ci', 'ca', 'cv', 'co', 'sp'):
        if x.get(k) is None:
            x.pop(k, None)

for x in eng:
    r = madley_cas.get(x['id'])
    if r and r['indigenous_casualties']:
        x['ci'] = r['indigenous_casualties']
        x['cs'] = r['casualty_source']
        x.pop('mn', None)
    else:
        x.pop('mn', None)
    x.pop('dn', None)
    x.pop('_force0', None)
    loss = x.pop('_dl', None)
    if loss and not x.get('ca'):
        x['ca'] = loss

# Nearest post with Army records in the year of the engagement
for x in eng:
    best = None
    for p in posts:
        if p['a'] <= x['y'] <= p['b']:
            dkm = km(x['lat'], x['lon'], p['lat'], p['lon'])
            if best is None or dkm < best[0]:
                best = (dkm, p['id'])
    if best and best[0] <= 250:
        x['np'] = best[1]
        x['nd'] = round(best[0])

# Campaigns: explicit date windows and present-day states
def ym(x):
    return x['y'] * 100 + (x['m'] or 6)

CAMPAIGNS = [
    ('northwest', 'Northwest Indian War', 'Miami, Shawnee, Delaware and allied nations', 179000, 179512, {'Ohio', 'Indiana', 'Michigan'}),
    ('seminole', 'Second Seminole War', 'Seminole and Black Seminole', 183512, 184208, {'Florida', 'Georgia', 'Alabama'}),
    ('blackhawk', 'Black Hawk War', 'Sauk and Meskwaki', 183204, 183208, {'Illinois', 'Wisconsin', 'Iowa'}),
    ('pacific', 'Wars in the Pacific Northwest', 'Yakama, Rogue River, Cayuse, Spokane, Coeur d’Alene and others', 185501, 185812, {'Washington', 'Oregon', 'Idaho'}),
    ('southern-plains', 'Southern Plains, 1867–1869', 'Cheyenne, Arapaho, Kiowa and Comanche', 186701, 186912, {'Kansas', 'Colorado', 'Nebraska', 'Oklahoma', 'Texas'}),
    ('redcloud', 'Red Cloud’s War', 'Lakota, Cheyenne and Arapaho', 186606, 186811, {'Wyoming', 'Montana'}),
    ('snake', 'Snake War', 'Northern Paiute, Bannock and Shoshone', 186601, 186812, {'Oregon', 'Idaho', 'Nevada', 'California'}),
    ('modoc', 'Modoc War', 'Modoc', 187211, 187306, {'California', 'Oregon'}),
    ('redriver', 'Red River War', 'Comanche, Kiowa, Southern Cheyenne and Arapaho', 187406, 187506, {'Texas', 'Oklahoma', 'Kansas', 'New Mexico'}),
    ('greatsioux', 'Great Sioux War', 'Lakota and Northern Cheyenne', 187602, 187709, {'Montana', 'Wyoming', 'South Dakota', 'North Dakota', 'Nebraska'}),
    ('nezperce', 'Nez Perce War', 'Nimiipuu', 187706, 187710, {'Idaho', 'Montana', 'Wyoming'}),
    ('apache', 'Apache Wars', 'Chiricahua, Western Apache, Mescalero and Yavapai', 186601, 188612, {'Arizona', 'New Mexico', 'Mexico'}),
    ('woundedknee', 'Ghost Dance and Wounded Knee', 'Lakota', 189011, 189102, {'South Dakota', 'North Dakota', 'Nebraska'}),
]
camp_out = []
for key, name, nations, a, b, sts in CAMPAIGNS:
    ids = [x['id'] for x in eng if a <= ym(x) <= b and x['st'] in sts and not (x['src'] == ['madley'] and (x['lon'] < -121.5 or x['lat'] < 40.5))]
    for x in eng:
        if x['id'] in ids:
            x.setdefault('cp', key)
    camp_out.append(dict(key=key, name=name, nations=nations, a=a // 100, b=b // 100, ids=ids))
    print(key, len(ids))

posts_used = sorted({x['np'] for x in eng if 'np' in x})
print('posts', len(posts), 'excluded', len(excluded), 'used as nearest', len(posts_used))

payload = dict(engagements=eng, posts=posts, campaigns=camp_out, nations=nation_attribution.NATIONS)
(ROOT / 'data' / 'engagements_merged.json').write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
excluded[['name', 'type', 'state', 'established', 'abandoned']].to_csv(ROOT / 'data' / 'army_posts_excluded.csv', index=False)
