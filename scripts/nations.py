import csv, re

LAKOTA_BANDS = ['Oglala', 'Sicangu (Brulé)', 'Hunkpapa', 'Mnicoujou (Miniconjou)', 'Itazipco (Sans Arc)', 'Oohenumpa (Two Kettles)', 'Sihasapa (Blackfoot Lakota)']

NATIONS = {
    'Lakota': LAKOTA_BANDS,
    'Cheyenne': ['Northern Cheyenne', 'Southern Cheyenne', 'Dog Soldiers'],
    'Arapaho': ['Northern Arapaho', 'Southern Arapaho'],
    'Apache': ['Chiricahua', 'Chihenne (Warm Springs)', 'Mescalero', 'Jicarilla', 'Lipan', 'White Mountain', 'Cibecue', 'San Carlos', 'Tonto', 'Aravaipa', 'Pinal'],
    'Comanche': ['Nokoni', 'Kwahadi', 'Kotsoteka'],
    'Seminole': ['Miccosukee', 'Black Seminole'],
    'Ute': ['White River', 'Capote', 'Muache'],
    'Shoshone': ['Western Shoshone', 'Tukudeka (Sheepeater)'],
    'Blackfeet': ['Piikani (Piegan)'],
    'Muscogee': ['Red Sticks'],
    'Ojibwe': ['Pillager'],
}

# (pattern, nation, band)
PATTERNS = [
    (r'Oglala', 'Lakota', 'Oglala'),
    (r'Brul[ée]|Si[cč]h?a[nŋ][gǧ]u', 'Lakota', 'Sicangu (Brulé)'),
    (r'Hunkpapa', 'Lakota', 'Hunkpapa'),
    (r'Miniconjou|Mnicoujou', 'Lakota', 'Mnicoujou (Miniconjou)'),
    (r'Sans Arc|Itazipco', 'Lakota', 'Itazipco (Sans Arc)'),
    (r'Two Kettles|Oohenumpa', 'Lakota', 'Oohenumpa (Two Kettles)'),
    (r'Sihasapa', 'Lakota', 'Sihasapa (Blackfoot Lakota)'),
    (r'Mdewakanton', 'Dakota', 'Mdewakanton'),
    (r'Wahpekute', 'Dakota', 'Wahpekute'),
    (r'Sisseton', 'Dakota', 'Sisseton'),
    (r'Wahpeton', 'Dakota', 'Wahpeton'),
    (r'Yanktonai', 'Dakota', 'Yanktonai'),
    (r'Santee|Dakota \(Santee|\bDakota\b(?! (?:Territory|Terr|War of|Column))(?!,? Dak)', 'Dakota', None),
    (r'Lakota|(?<!Santee )(?<!Santee-)(?<!Sisseton )Sioux(?! *\(Santee)', 'Lakota', None),
    (r'Northern (?:& Southern )?Cheyenne|Northern Cheyenne', 'Cheyenne', 'Northern Cheyenne'),
    (r'Southern Cheyenne|Northern & Southern Cheyenne', 'Cheyenne', 'Southern Cheyenne'),
    (r'Dog Soldiers', 'Cheyenne', 'Dog Soldiers'),
    (r'Cheyenne', 'Cheyenne', None),
    (r'Northern Arapaho', 'Arapaho', 'Northern Arapaho'),
    (r'Southern Arapaho', 'Arapaho', 'Southern Arapaho'),
    (r'Arapaho', 'Arapaho', None),
    (r'Chiricahua', 'Apache', 'Chiricahua'),
    (r'Warm Springs|Chihenne', 'Apache', 'Chihenne (Warm Springs)'),
    (r'Mescalero', 'Apache', 'Mescalero'),
    (r'Jicarilla', 'Apache', 'Jicarilla'),
    (r'Lipan', 'Apache', 'Lipan'),
    (r'White Mountain', 'Apache', 'White Mountain'),
    (r'Cibecue', 'Apache', 'Cibecue'),
    (r'San Carlos', 'Apache', 'San Carlos'),
    (r'Tonto Apache|& Tonto|White Mountain & Tonto', 'Apache', 'Tonto'),
    (r'Aravaipa', 'Apache', 'Aravaipa'),
    (r'Pinal', 'Apache', 'Pinal'),
    (r'Apache', 'Apache', None),
    (r'Yavapai', 'Yavapai', None),
    (r'Nokoni', 'Comanche', 'Nokoni'),
    (r'Kwahadi', 'Comanche', 'Kwahadi'),
    (r'Kotsoteka', 'Comanche', 'Kotsoteka'),
    (r'Comanche', 'Comanche', None),
    (r'Kiowa', 'Kiowa', None),
    (r'Navajo|Navaho|Diné', 'Navajo (Diné)', None),
    (r'White River Ute', 'Ute', 'White River'),
    (r'Capote', 'Ute', 'Capote'),
    (r'Muache', 'Ute', 'Muache'),
    (r'\bUtes?\b', 'Ute', None),
    (r'Nez Perce|Nimiipuu', 'Nez Perce (Nimiipuu)', None),
    (r'Modoc', 'Modoc', None),
    (r'Northern Paiute|(?<!Owens Valley )(?<!Southern )Paiute(?! *,? *Southern)', 'Northern Paiute', None),
    (r'Southern Paiute', 'Southern Paiute', None),
    (r'Bannock', 'Bannock', None),
    (r'Western Shoshone', 'Shoshone', 'Western Shoshone'),
    (r'Sheepeater|Tukudeka', 'Shoshone', 'Tukudeka (Sheepeater)'),
    (r'Shoshone', 'Shoshone', None),
    (r'Miccosukee', 'Seminole', 'Miccosukee'),
    (r'Black Seminole', 'Seminole', 'Black Seminole'),
    (r'Seminole|Spanish Indians', 'Seminole', None),
    (r'Red Stick', 'Muscogee', 'Red Sticks'),
    (r'Muscogee|Creek(?! *Indian)|Lower Creek', 'Muscogee', None),
    (r'\bSauk\b', 'Sauk', None),
    (r'Meskwaki|\bFox\b', 'Meskwaki', None),
    (r'Kickapoo', 'Kickapoo', None),
    (r'Ho-Chunk|Winnebago', 'Ho-Chunk', None),
    (r'Potawatomi', 'Potawatomi', None),
    (r'\bMiami\b(?! (?:River|of))', 'Miami', None),
    (r'\bWea\b', 'Miami', None),
    (r'Shawnee', 'Shawnee', None),
    (r'Ponca', 'Ponca', None),
    (r'Delaware(?! River)|Lenape', 'Lenape (Delaware)', None),
    (r'Ottawa', 'Odawa (Ottawa)', None),
    (r'Pillager', 'Ojibwe', 'Pillager'),
    (r'Ojibwe|Chippewa', 'Ojibwe', None),
    (r'Wyandot', 'Wyandot', None),
    (r'Mingo', 'Mingo', None),
    (r'Cherokee', 'Cherokee', None),
    (r'Arikara|Arickaree Towns', 'Arikara', None),
    (r'Pomo', 'Pomo', None),
    (r'Achomawi|Pit River', 'Achomawi (Pit River)', None),
    (r'Takelma|Rogue River', 'Takelma and Rogue River peoples', None),
    (r'Tututni', 'Tututni', None),
    (r'Yakama|Yakima', 'Yakama', None),
    (r'Klickitat', 'Klickitat', None),
    (r'Palouse', 'Palouse', None),
    (r'Spokane', 'Spokane', None),
    (r"Coeur d'Alene", "Coeur d'Alene", None),
    (r'Cascade \(Watlala\)|Watlala', 'Cascade (Watlala)', None),
    (r'Nisqually', 'Nisqually', None),
    (r'Puyallup', 'Puyallup', None),
    (r'Muckleshoot', 'Muckleshoot', None),
    (r'Hualapai|Walapai', 'Hualapai', None),
    (r'Mojave|Mohave Indians', 'Mojave', None),
    (r'Piegan', 'Blackfeet', 'Piikani (Piegan)'),
    (r'\bCrow\b', 'Crow (Apsáalooke)', None),
    (r'Tlingit', 'Tlingit', None),
    (r'Yurok', 'Yurok', None),
    (r'Hupa', 'Hupa', None),
    (r'Chilula', 'Chilula', None),
    (r'Whilkut', 'Whilkut', None),
    (r'Wiyot', 'Wiyot', None),
    (r'Seneca', 'Haudenosaunee (Iroquois)', 'Seneca'),
    (r'Mohawk', 'Haudenosaunee (Iroquois)', 'Mohawk'),
    (r'Cayuga', 'Haudenosaunee (Iroquois)', 'Cayuga'),
    (r'Onondaga', 'Haudenosaunee (Iroquois)', 'Onondaga'),
    (r'Oneida', 'Haudenosaunee (Iroquois)', 'Oneida'),
    (r'Iroquois|Haudenosaunee', 'Haudenosaunee (Iroquois)', None),
    (r'Wintu', 'Wintu', None),
    (r'Konkow', 'Maidu', 'Konkow'),
    (r'Maidu', 'Maidu', None),
    (r'Klamath(?! (?:River|Lake|Falls|Mountains|County))', 'Klamath', None),
    (r'Tolowa', 'Tolowa', None),
    (r'\bYuki\b', 'Yuki', None),
    (r'Karankawa', 'Karankawa', None),
    (r'Tonkawa', 'Tonkawa', None),
    (r'Tawakoni|Kichai', 'Wichita', None),
    (r'Caddo(?! County)', 'Caddo', None),
    (r'Cayuse', 'Cayuse', None),
    (r'Umatilla(?! (?:River|County))', 'Umatilla', None),
    (r'Walla Walla (?:people|tribe|Indians)', 'Walla Walla', None),
    (r'Goshute', 'Goshute', None),
    (r'Timpanogos', 'Ute', 'Timpanogos'),
    (r'Tübatulabal|Tubatulabal', 'Tübatulabal', None),
    (r'Owens Valley Paiute', 'Owens Valley Paiute', None),
    (r'Haida', 'Haida', None),
]

ALLY_CONTEXT = re.compile(r'\(\+[^)]*\)|allied [A-Za-z/ ]+scouts?|[A-Za-z]+ scouts', re.I)


def match(text):
    text = ALLY_CONTEXT.sub('', text or '')
    found = {}
    for pattern, nation, band in PATTERNS:
        if re.search(pattern, text):
            found.setdefault(nation, set())
            if band:
                found[nation].add(band)
    if 'Dakota' in found and 'Lakota' in found and not re.search(r'Lakota|Oglala|Brul|Hunkpapa|Miniconjou|Mnicoujou|Sans Arc|Two Kettle|Sihasapa|Teton', text):
        del found['Lakota']
    return found


HEITMAN_NAMED = {
    20: {'Lenape (Delaware)': set(), 'Miami': set()},
    366: {'Navajo (Diné)': set()},
    417: {'Navajo (Diné)': set()},
    422: {'Navajo (Diné)': set()},
    383: {'Apache': {'Pinal'}},
    1606: {'Lakota': set()},
    1626: {'Lakota': set()},
    1701: {'Lakota': set()},
    1688: {'Cheyenne': set()},
}


ARKANSAS = [[-106.38,39.22],[-106.22,39],[-106.07,38.64],[-105.8,38.42],[-105.62,38.41],[-105.45,38.48],[-105.29,38.44],[-105.11,38.43],[-104.88,38.31],[-104.61,38.26],[-104.45,38.27],[-104.29,38.26],[-103.94,38.15],[-103.75,38.12],[-103.54,38.02],[-103.36,38.08],[-103.18,38.1],[-102.91,38.09],[-102.73,38.11],[-102.56,38.13],[-102.33,38.12],[-102.16,38.06],[-101.95,38.04],[-101.68,37.97],[-101.52,37.94],[-101.35,37.89],[-101.18,37.96],[-101,37.99],[-100.83,37.96],[-100.64,37.88],[-100.36,37.81],[-100.16,37.79],[-99.94,37.74],[-99.75,37.68],[-99.57,37.7],[-99.35,37.96],[-99.09,38.18],[-98.86,38.31],[-98.68,38.36],[-98.5,38.31],[-98.27,38.21],[-97.95,38.04],[-97.57,37.87],[-97.4,37.79],[-97.23,37.44],[-97.06,36.69],[-96.9,36.81],[-96.74,36.56],[-96.57,36.39],[-96.36,36.25],[-96.19,36.16],[-96.03,36.15],[-95.85,35.94],[-95.68,35.92],[-95.5,35.81],[-95.31,35.8],[-95.13,35.52],[-94.85,35.35],[-94.67,35.33],[-94.51,35.31]]


def north_of_arkansas(lat, lon):
    if lon <= ARKANSAS[0][0]:
        return lat > ARKANSAS[0][1]
    if lon >= ARKANSAS[-1][0]:
        return lat > ARKANSAS[-1][1]
    for (x0, y0), (x1, y1) in zip(ARKANSAS, ARKANSAS[1:]):
        if x0 <= lon <= x1:
            return lat > y0 + (y1 - y0) * (lon - x0) / (x1 - x0)


ACCOUNTS = {
    411: {'Kiowa': set(), 'Comanche': set()},
}


def in_ids(x, *ranges):
    return isinstance(x['id'], int) and any(a <= x['id'] <= b for a, b in ranges)


def kw(x, *words):
    return any(w.lower() in x['p'].lower() for w in words)


def cluster(x):
    y, m, st, lat, lon = x['y'], x['m'] or 6, x['st'], x['lat'], x['lon']
    if st in ('Florida', 'Georgia', 'Alabama') and (1817 <= y <= 1818 or 1835 <= y <= 1842 or 1855 <= y <= 1858):
        out = {'Seminole': {'Miccosukee'} if y < 1835 else {'Miccosukee', 'Black Seminole'}}
        if y <= 1818:
            out['Muscogee'] = set()
        return out
    if x['id'] == 117:
        return {'Cherokee': set()}
    if st == 'Texas' and 1849 <= y <= 1860:
        if lon < -101.5 or kw(x, 'Pecos', 'Guadalupe', 'Davis'):
            return {'Apache': {'Mescalero'}, 'Comanche': set()}
        return {'Comanche': set(), 'Apache': {'Lipan'}, 'Kiowa': set()}
    if x['id'] in (225, 256, 258, 259, 272, 273, 274, 275):
        return {'Apache': {'Jicarilla'}, 'Ute': {'Capote', 'Muache'}}
    if st == 'California' and 1850 <= y <= 1861:
        if kw(x, 'Pitt River', 'Pit River'):
            return {'Achomawi (Pit River)': set()}
        if kw(x, 'Clear Lake'):
            return {'Pomo': set()}
        if kw(x, 'Mad River', 'Redwood', 'Boulder Creek', 'Bald Hills', 'Eel River', 'Humboldt'):
            return {'Yurok': set(), 'Hupa': set(), 'Chilula': set(), 'Whilkut': set(), 'Wiyot': set()}
        if kw(x, 'Goose Lake'):
            return {'Modoc': set(), 'Northern Paiute': set()}
    if 1855 <= y <= 1858:
        if st == 'Oregon' and lon < -122.4:
            return {'Takelma and Rogue River peoples': set()}
        if st == 'Washington' and lon < -121.5:
            return {'Nisqually': set(), 'Puyallup': set(), 'Muckleshoot': set()}
        if st in ('Washington', 'Idaho', 'Oregon') and lon >= -121.5:
            return {'Yakama': set(), 'Klickitat': set(), 'Palouse': set(), 'Spokane': set(), "Coeur d'Alene": set()}
    if 1858 <= y <= 1861 and st in ('New Mexico', 'Arizona') and (kw(x, 'Defiance', 'Fauntleroy', 'Chuska', 'Tunicha', 'Chelly', 'Navajo') or (lat > 35 and lon < -107.2)):
        return {'Navajo (Diné)': set()}
    if 1859 <= y <= 1860 and kw(x, 'Mojave', 'Mohave', 'Cady'):
        return {'Mojave': set(), 'Southern Paiute': set()}
    if 1866 <= y <= 1868 and (st in ('Idaho', 'Nevada') or (st == 'Oregon' and lon > -121.3) or (st == 'California' and lat > 40.5 and lon > -121.2)):
        return {'Northern Paiute': set(), 'Bannock': set(), 'Shoshone': {'Western Shoshone'}}
    if 1866 <= y <= 1868 and st in ('Wyoming', 'Montana') and (kw(x, 'Reno', 'Phil Kearny', 'C F Smith', 'C. F. Smith', 'Fetterman', 'Crazy Woman', 'Goose Creek', 'Pino', 'Bozeman') or (lat > 43.3 and -108.5 < lon < -104.5)):
        return {'Lakota': {'Oglala', 'Mnicoujou (Miniconjou)', 'Sicangu (Brulé)'}, 'Cheyenne': {'Northern Cheyenne'}, 'Arapaho': {'Northern Arapaho'}}
    if 1867 <= y <= 1869 and st == 'Arizona' and (lat > 34.3 and lon < -112.5 or kw(x, 'Willow Grove', 'Beale', 'Truxton', 'Toll Gate', 'Black Mountain', 'Walapai', 'Hualapai')):
        return {'Hualapai': set()}
    if 1867 <= y <= 1869 and (st in ('Kansas', 'Oklahoma') or (st == 'Colorado' and lon > -105) or (st == 'Nebraska' and lat < 41.5)):
        if north_of_arkansas(lat, lon):
            return {'Cheyenne': {'Southern Cheyenne', 'Dog Soldiers', 'Northern Cheyenne'}, 'Arapaho': set(), 'Lakota': {'Sicangu (Brulé)', 'Oglala'}}
        return {'Kiowa': set(), 'Comanche': set(), 'Cheyenne': {'Southern Cheyenne'}, 'Arapaho': {'Southern Arapaho'}}
    if 1866 <= y <= 1875 and st == 'Arizona':
        return {'Apache': {'Tonto', 'White Mountain', 'San Carlos', 'Aravaipa', 'Pinal'}, 'Yavapai': set()}
    if 1872 <= y <= 1873 and st in ('California', 'Oregon') and (kw(x, 'Lava', 'Tule Lake', 'Lost River', 'Soras', 'Modoc') or (41.2 < lat < 42.6 and -122.2 < lon < -120.8)):
        return {'Modoc': set()}
    if in_ids(x, (1526, 1585)) and st in ('Texas', 'Oklahoma', 'Kansas', 'New Mexico'):
        return {'Comanche': set(), 'Kiowa': set(), 'Cheyenne': {'Southern Cheyenne'}, 'Arapaho': {'Southern Arapaho'}}
    if (in_ids(x, (1597, 1639)) or x['id'] == 1647) and st in ('Montana', 'Wyoming', 'South Dakota', 'North Dakota', 'Nebraska'):
        return {'Lakota': set(), 'Cheyenne': {'Northern Cheyenne'}, 'Arapaho': {'Northern Arapaho'}}
    if x['id'] in (1641, 1642, 1643, 1644, 1645, 1646, 1648, 1649, 1652, 1653, 1655):
        return {'Nez Perce (Nimiipuu)': set()}
    if in_ids(x, (1666, 1681)) and y == 1878:
        return {'Bannock': set(), 'Northern Paiute': set(), 'Shoshone': set()}
    if in_ids(x, (1682, 1690)):
        return {'Cheyenne': {'Northern Cheyenne'}}
    if x['id'] in (3159, 1704, 1705, 1706, 1711, 1712, 1718):
        return {'Shoshone': {'Tukudeka (Sheepeater)'}}
    if 1879 <= y <= 1886 and (st == 'Mexico' or (st == 'New Mexico' and lat < 34.5) or (st == 'Arizona' and lat < 33.6 and lon > -111.6) or (st == 'Texas' and lon < -103)):
        return {'Apache': {'Chihenne (Warm Springs)', 'Chiricahua', 'Mescalero'}}
    if in_ids(x, (1820, 1827)):
        return {'Lakota': set()}
    if isinstance(x['id'], str) and x['id'].startswith('d-'):
        if st == 'Minnesota' or (st == 'North Dakota' and kw(x, 'Abercrombie')):
            return {'Dakota': set()}
        if st == 'California' and 1862 <= y <= 1865 and lat > 39.8 and lon < -123.3:
            return {'Yurok': set(), 'Hupa': set(), 'Chilula': set(), 'Whilkut': set(), 'Wiyot': set()}
        if 1864 <= y <= 1865 and (st in ('Kansas', 'Nebraska') or (st == 'Colorado' and lon > -105) or (st == 'Wyoming' and lon > -108)):
            if north_of_arkansas(lat, lon):
                return {'Cheyenne': {'Southern Cheyenne', 'Dog Soldiers'}, 'Arapaho': set(), 'Lakota': {'Sicangu (Brulé)', 'Oglala'}}
            return {'Kiowa': set(), 'Comanche': set()}
        if 1864 <= y <= 1865 and (st == 'Idaho' or (st == 'Oregon' and lon > -121.3)):
            return {'Northern Paiute': set(), 'Bannock': set(), 'Shoshone': set()}
    if isinstance(x['id'], str):
        ym = y * 100 + m
        if 187406 <= ym <= 187506 and st in ('Texas', 'Oklahoma', 'Kansas', 'New Mexico'):
            return {'Comanche': set(), 'Kiowa': set(), 'Cheyenne': {'Southern Cheyenne'}, 'Arapaho': {'Southern Arapaho'}}
        if 187602 <= ym <= 187705 and st in ('Montana', 'Wyoming', 'South Dakota', 'North Dakota', 'Nebraska'):
            return {'Lakota': set(), 'Cheyenne': {'Northern Cheyenne'}, 'Arapaho': {'Northern Arapaho'}}
    return {}


def attribute(engagements, note_csv):
    notes = {}
    with open(note_csv, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            notes[int(r['row_id'])] = r
    for x in engagements:
        note = notes.get(x['id'])
        found, source = {}, None
        if note:
            found, source = match(note['nations']), 'account'
        if not found and x['id'] in ACCOUNTS:
            found, source = ACCOUNTS[x['id']], 'account'
        if not found:
            found = HEITMAN_NAMED.get(x['id'], {})
            source = 'heitman' if found else None
        if not found and x.get('sn'):
            found = match(x['sn'])
            source = 'sheridan' if found else None
        if not found and x.get('wn'):
            found = match(x['wn'])
            source = 'wikipedia' if found else None
        if not found and x.get('mn'):
            found = match(x['mn'])
            source = 'madley' if found else None
        if not found and x.get('dn'):
            found = match(x['dn'])
            source = 'dyer' if found else None
        if not found:
            found = cluster(x)
            source = 'campaign' if found else None
        if found:
            x['na'] = [[n, sorted(b)] for n, b in sorted(found.items())]
            x['ns'] = source
        if note:
            x['ci'] = note['indigenous_casualties']
            x['ca'] = note['army_casualties']
            x['cn'] = note['note']
    return notes
