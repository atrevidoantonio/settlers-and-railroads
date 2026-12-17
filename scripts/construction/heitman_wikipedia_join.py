"""Join Heitman (1903) Indian-engagement rows to Wikipedia and National Register articles.

A pair is a match only when all three agree: the date (day-level overlap, one day of slack), the state (point inside the
row's period states, or the period state named in the article's place text when the article has no point), and the place
or the units (Heitman's specific place name in the article title, infobox place or Wikidata location; or a regiment
Heitman lists named in the article). A row with two or more distinct matched articles goes to review, not to the output.
Usage: python heitman_wikipedia_join.py <data_folder> <work_folder> <output_folder>"""
import json
import re
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
from rapidfuzz import fuzz

data_folder, work_folder, output_folder = (Path(argument) for argument in sys.argv[1:4])
rows = pd.read_csv(work_folder / 'heitman_rows_with_intervals.csv', parse_dates=['heitman_start', 'heitman_end'])
wikidata_candidates = pd.read_csv(work_folder / 'candidate_events.csv', keep_default_na=False)
title_map = json.loads((work_folder / 'title_map.json').read_text())
search_results = {}
for path in work_folder.glob('search_results_shard*.json'):
    search_results.update(json.loads(path.read_text()))
coordinates_path = work_folder / 'wikidata_coordinates.json'
wikidata_coordinates = json.loads(coordinates_path.read_text()) if coordinates_path.exists() else {}
GNIS_REFERENCE = {'Q136736', 'P590'}
states = gpd.read_file(data_folder / 'boundaries/cb_2018_us_state_20m.shp')[['STUSPS', 'NAME', 'geometry']].to_crs(4326)
states_equal_area = states.to_crs(5070)

STATE_NAMES = dict(zip(states.STUSPS, states.NAME))
TERRITORY_NAMES = {'ND': ['Dakota Territory'], 'SD': ['Dakota Territory'], 'OK': ['Indian Territory', 'Oklahoma Territory'],
                   'AZ': ['Arizona Territory'], 'NM': ['New Mexico Territory'], 'WA': ['Washington Territory'], 'ID': ['Idaho Territory'],
                   'MT': ['Montana Territory'], 'WY': ['Wyoming Territory'], 'UT': ['Utah Territory'], 'NE': ['Nebraska Territory'],
                   'KS': ['Kansas Territory'], 'CO': ['Colorado Territory'], 'NV': ['Nevada Territory'], 'OR': ['Oregon Territory'],
                   'MN': ['Minnesota Territory'], 'FL': ['Florida Territory'], 'MI': ['Michigan Territory'], 'IN': ['Indiana Territory'],
                   'IL': ['Illinois Territory'], 'AL': ['Mississippi Territory', 'Alabama Territory'], 'OH': ['Northwest Territory']}
GENERIC_WORDS = {'river', 'creek', 'fork', 'forks', 'mountain', 'mountains', 'mts', 'canyon', 'canon', 'valley', 'springs', 'spring', 'lake',
                 'lakes', 'camp', 'station', 'agency', 'village', 'pass', 'butte', 'buttes', 'hills', 'hill', 'mesa', 'peak', 'trail', 'road',
                 'crossing', 'ford', 'branch', 'basin', 'prairie', 'plains', 'bluff', 'bluffs', 'swamp', 'hammock', 'island', 'bay', 'point',
                 'range', 'sierra', 'rio', 'arroyo', 'gap', 'draw', 'cave', 'caves', 'ranch', 'post', 'fort', 'big', 'little', 'upper', 'lower',
                 'old', 'new', 'great', 'small', 'head', 'headwaters', 'mouth', 'source', 'sources', 'north', 'south', 'east', 'west', 'middle',
                 'near', 'the', 'of', 'and', 'on', 'at', 'in', 'from', 'to', 'between', 'miles', 'mile', 'about', 'indian', 'indians', 'county',
                 'reservation', 'country', 'territory', 'line', 'side', 'bank', 'junction', 'city', 'town', 'wells', 'well', 'tanks', 'tank'}
ABBREVIATIONS = [(r'\bFt\b\.?', 'Fort'), (r'\bCr\b\.?', 'Creek'), (r'\bR\b\.?(?=[ ,)]|$)', 'River'), (r'\bMts?\b\.?', 'Mountains'),
                 (r'\bSpgs?\b\.?', 'Springs'), (r'\bCan\b\.?', 'Canyon'), (r'\bSta\b\.?', 'Station'), (r'\bSt\b\.?', 'Saint')]
ARMS = {'inf': 'Infantry', 'cav': 'Cavalry', 'dragoons': 'Dragoons', 'art': 'Artillery', 'arty': 'Artillery', 'mtd rifles': 'Mounted Rifles',
        'mounted rifles': 'Mounted Rifles', 'rifles': 'Rifles'}
ORDINAL_WORDS = {1: 'first', 2: 'second', 3: 'third', 4: 'fourth', 5: 'fifth', 6: 'sixth', 7: 'seventh', 8: 'eighth', 9: 'ninth', 10: 'tenth',
                 11: 'eleventh', 12: 'twelfth', 13: 'thirteenth', 14: 'fourteenth', 15: 'fifteenth', 16: 'sixteenth', 17: 'seventeenth',
                 18: 'eighteenth', 19: 'nineteenth', 20: 'twentieth', 21: 'twenty-first', 22: 'twenty-second', 23: 'twenty-third',
                 24: 'twenty-fourth', 25: 'twenty-fifth'}
MONTH_NAMES = 'January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec'


def normalize(text):
    text = re.sub(r"[\u2018\u2019'`]", '', str(text).lower())
    text = re.sub(r'[^a-z0-9 ]', ' ', text)
    return ' ' + ' '.join(word for word in text.split() if word not in {'the', 'of', 'a', 'an'}) + ' '


def ordinal(number):
    return f"{number}{'th' if 10 <= number % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th')}"


STATE_PHRASES = {name.lower() for name in STATE_NAMES.values()} | {'ariz', 'tex', 'mex', 'kans', 'fla', 'mont', 'dak', 'oreg', 'wyo', 'cal',
                 'nebr', 'colo', 'wash', 'nev', 'ala', 'ill', 'mich', 'ind', 'minn', 'mexico', 'sonora', 'chihuahua', 'territory',
                 'nation', 'choctaw nation', 'navajo country', 'apache country', 'indian territory'}


def place_phrases(place):
    text = str(place)
    for pattern, replacement in ABBREVIATIONS:
        text = re.sub(pattern, replacement, text)
    text = re.sub(r',\s*[A-Z][A-Za-z. ]{1,8}\.?\s*$', '', text)
    phrases = []
    for part in re.split(r'[,;()]|\bnear\b|\band\b|\bor\b|\bon\b|\bat\b|\bfrom\b|\bbetween\b|\bof the\b|\bin\b', text, flags=re.I):
        words = re.findall(r"[A-Za-z][A-Za-z'\-]+", part)
        specific = [word for word in words if word.lower() not in GENERIC_WORDS and len(word) >= 3]
        if specific and ' '.join(specific).lower() not in STATE_PHRASES:
            phrases.append({'phrase': ' '.join(words), 'specific': ' '.join(specific)})
    return phrases


def heitman_regiments(troops):
    text = str(troops).lower()
    found = set()
    for number, state_word, arm in re.findall(r'(\d{1,2})\s+([a-z]{2,6}\.?\s+)?(mtd rifles|mounted rifles|dragoons|rifles|inf|cav|arty|art)\b', text):
        found.add((int(number), state_word.strip(' .'), ARMS[arm]))
    return sorted(found)


def regiment_pattern(number, state_word, arm):
    number_text = rf'(?:{ordinal(number)}|{ORDINAL_WORDS.get(number, ordinal(number))})'
    state_text = rf'(?:{re.escape(state_word)}[a-z]*\.?\s+)?' if state_word else r'(?:U\.?\s?S\.?\s+|United States\s+|Regular\s+)?'
    return re.compile(rf'\b{number_text}\s+{state_text}(?:Regiment\s+(?:of\s+)?)?{arm}(?!\s+(?:Division|Corps|Brigade|Battalion))', re.I)


def clean_wikitext(text):
    text = re.sub(r'<!--.*?-->', ' ', text, flags=re.S)
    text = re.sub(r'<ref[^>/]*/>', ' ', text)
    text = re.sub(r'<ref[^>]*>.*?</ref>', ' ', text, flags=re.S)
    text = re.sub(r'\{\{(?:flagicon|flagcountry|flag|flagdeco)\|([^|}]+)[^}]*\}\}', r'\1', text, flags=re.I)
    text = re.sub(r'\{\{(?:start date|end date|date|start-date)\|(\d{4})\|(\d{1,2})\|(\d{1,2})[^}]*\}\}', r'\1-\2-\3', text, flags=re.I)
    for _ in range(4):
        text = re.sub(r'\{\{[^{}]*\}\}', ' ', text)
    text = re.sub(r'\[\[(?:File|Image|Category):[^\]]*\]\]', ' ', text, flags=re.I)
    text = re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]', r'\1', text)
    text = re.sub(r'\[\[([^\]]*)\]\]', r'\1', text)
    text = re.sub(r'\[https?://\S+\s([^\]]*)\]', r'\1', text)
    text = re.sub(r"'{2,}", '', text)
    text = re.sub(r'<[^>]+>', ' ', text)
    return re.sub(r'[ \t]+', ' ', text)


def extract_infobox(wikitext):
    start = re.search(r'\{\{\s*Infobox', wikitext, flags=re.I)
    if not start:
        return {}, wikitext
    depth, position = 0, start.start()
    while position < len(wikitext):
        if wikitext.startswith('{{', position):
            depth += 1
            position += 2
        elif wikitext.startswith('}}', position):
            depth -= 1
            position += 2
            if depth == 0:
                break
        else:
            position += 1
    body = wikitext[start.start() + 2:position - 2]
    fields, depth, current = {}, 0, ''
    parts = []
    index = 0
    while index < len(body):
        pair = body[index:index + 2]
        if pair in ('{{', '[['):
            depth += 1
            current += pair
            index += 2
        elif pair in ('}}', ']]'):
            depth -= 1
            current += pair
            index += 2
        elif body[index] == '|' and depth == 0:
            parts.append(current)
            current = ''
            index += 1
        else:
            current += body[index]
            index += 1
    parts.append(current)
    for part in parts[1:]:
        if '=' in part:
            key, value = part.split('=', 1)
            fields[key.strip().lower()] = value.strip()
    return fields, wikitext[:start.start()] + wikitext[position:]


def parse_date_text(text):
    text = clean_wikitext(text or '')
    iso = re.findall(r'(1[789]\d\d)-(\d{1,2})-(\d{1,2})', text)
    if iso:
        dates = [pd.Timestamp(int(y), int(m), int(d)) for y, m, d in iso]
        return min(dates), max(dates), 11
    text = text.replace('–', '-').replace('—', '-').replace('&ndash;', '-')
    patterns = [
        (rf'({MONTH_NAMES})\.?\s+(\d{{1,2}})\s*-\s*({MONTH_NAMES})\.?\s+(\d{{1,2}}),?\s+(1[789]\d\d)', lambda m: (f'{m[1]} {m[2]} {m[5]}', f'{m[3]} {m[4]} {m[5]}')),
        (rf'({MONTH_NAMES})\.?\s+(\d{{1,2}}),?\s+(1[789]\d\d)\s*-\s*({MONTH_NAMES})\.?\s+(\d{{1,2}}),?\s+(1[789]\d\d)', lambda m: (f'{m[1]} {m[2]} {m[3]}', f'{m[4]} {m[5]} {m[6]}')),
        (rf'({MONTH_NAMES})\.?\s+(\d{{1,2}})\s*-\s*(\d{{1,2}}),?\s+(1[789]\d\d)', lambda m: (f'{m[1]} {m[2]} {m[4]}', f'{m[1]} {m[3]} {m[4]}')),
        (rf'(\d{{1,2}})\s*-\s*(\d{{1,2}})\s+({MONTH_NAMES})\.?,?\s+(1[789]\d\d)', lambda m: (f'{m[3]} {m[1]} {m[4]}', f'{m[3]} {m[2]} {m[4]}')),
        (rf'(\d{{1,2}})\s+({MONTH_NAMES})\.?\s*-\s*(\d{{1,2}})\s+({MONTH_NAMES})\.?,?\s+(1[789]\d\d)', lambda m: (f'{m[2]} {m[1]} {m[5]}', f'{m[4]} {m[3]} {m[5]}')),
        (rf'({MONTH_NAMES})\.?\s+(\d{{1,2}}),?\s+(1[789]\d\d)', lambda m: (f'{m[1]} {m[2]} {m[3]}', f'{m[1]} {m[2]} {m[3]}')),
        (rf'(\d{{1,2}})\s+({MONTH_NAMES})\.?,?\s+(1[789]\d\d)', lambda m: (f'{m[2]} {m[1]} {m[3]}', f'{m[2]} {m[1]} {m[3]}')),
    ]
    for pattern, builder in patterns:
        match = re.search(pattern, text, flags=re.I)
        if match:
            start_text, end_text = builder(match)
            start, end = pd.to_datetime(start_text.replace('Sept', 'Sep'), errors='coerce'), pd.to_datetime(end_text.replace('Sept', 'Sep'), errors='coerce')
            if pd.notna(start):
                return start, end if pd.notna(end) and end >= start else start, 11
    match = re.search(rf'({MONTH_NAMES})\.?,?\s+(1[789]\d\d)', text, flags=re.I)
    if match:
        start = pd.to_datetime(f'{match[1].replace("Sept", "Sep")} 1 {match[2]}', errors='coerce')
        if pd.notna(start):
            return start, start + pd.offsets.MonthEnd(0), 10
    return pd.NaT, pd.NaT, 0


def parse_coord_template(text):
    match = re.search(r'\{\{\s*coord\s*\|([^{}]*)\}\}', text or '', flags=re.I)
    if not match:
        return None
    parts = [part.strip() for part in match.group(1).split('|') if '=' not in part and part.strip()]
    try:
        hemisphere_positions = [index for index, part in enumerate(parts) if part.upper() in ('N', 'S', 'E', 'W')]
        if len(hemisphere_positions) >= 2:
            first, second = hemisphere_positions[0], hemisphere_positions[1]
            latitude_parts, longitude_parts = parts[:first], parts[first + 1:second]
            latitude = sum(float(value) / 60 ** power for power, value in enumerate(latitude_parts))
            longitude = sum(float(value) / 60 ** power for power, value in enumerate(longitude_parts))
            latitude *= -1 if parts[first].upper() == 'S' else 1
            longitude *= -1 if parts[second].upper() == 'W' else 1
            return latitude, longitude
        return float(parts[0]), float(parts[1])
    except (ValueError, IndexError):
        return None


def infobox_type(wikitext):
    match = re.search(r'\{\{\s*Infobox\s+([^|\n}]+)', wikitext, flags=re.I)
    return match.group(1).strip().lower() if match else ''


EVENT_INFOBOX = re.compile(r'military conflict|civilian attack|event|battle|massacre|military operation|historical event|riot|terrorist', re.I)
SITE_INFOBOX = re.compile(r'nrhp|historic site|protected area|historic place|landmark|park|battlefield', re.I)
EVENT_TITLE = re.compile(r'battle|massacre|fight|skirmish|raid|siege|affair|attack|ambush|incident|engagement|defeat|surrender|capture|outbreak|killing', re.I)


# Article records ------------------------------------------------------------
wikidata_by_url = wikidata_candidates.drop_duplicates('event_url').set_index('event_url')
articles = {}
for page_path in (work_folder / 'pages').glob('*.json'):
    page = json.loads(page_path.read_text())
    wikitext = page['wikitext']
    if re.match(r'\s*#redirect', wikitext, re.I):
        continue
    infobox, remainder = extract_infobox(wikitext)
    lead = clean_wikitext(re.split(r'\n==', remainder, maxsplit=1)[0]).strip()
    body = clean_wikitext(remainder)
    url = 'https://en.wikipedia.org/wiki/' + page['title'].replace(' ', '_')
    start, end, precision = parse_date_text(infobox.get('date', '') or infobox.get('dates', ''))
    date_source = 'infobox date'
    wikidata_row = wikidata_by_url.loc[url] if url in wikidata_by_url.index else None
    if pd.isna(start) and wikidata_row is not None and wikidata_row.event_date:
        start = pd.to_datetime(wikidata_row.event_date, errors='coerce')
        end = pd.to_datetime(wikidata_row.end_date, errors='coerce') if wikidata_row.end_date else start
        precision, date_source = int(wikidata_row.date_precision), 'Wikidata point in time or start time'
        if precision == 10:
            end = start + pd.offsets.MonthEnd(0)
        end = end if pd.notna(end) and end >= start else start
    if pd.isna(start):
        start, end, precision = parse_date_text(lead[:600])
        date_source = 'first date in lead'
    coordinate = next(iter(page.get('coordinates', [])), None)
    infobox_coordinate = parse_coord_template(infobox.get('coordinates', '')) or parse_coord_template(wikitext)
    if coordinate is None and infobox_coordinate is not None and -90 <= infobox_coordinate[0] <= 90:
        coordinate = {'lat': infobox_coordinate[0], 'lon': infobox_coordinate[1], 'dim': None, 'from_template': True}
    latitude = coordinate['lat'] if coordinate else (float(wikidata_row.latitude) if wikidata_row is not None and wikidata_row.latitude != '' else None)
    longitude = coordinate['lon'] if coordinate else (float(wikidata_row.longitude) if wikidata_row is not None and wikidata_row.longitude != '' else None)
    coordinate_source = ('Wikipedia coordinate template in the article' if coordinate and coordinate.get('from_template') else 'Wikipedia article coordinates') if coordinate else ('Wikidata P625' if latitude is not None else '')
    entity_coordinates = wikidata_coordinates.get(page.get('wikibase_item') or '', [])
    if latitude is None and entity_coordinates:
        latitude, longitude = entity_coordinates[0]['latitude'], entity_coordinates[0]['longitude']
        coordinate_source = 'Wikidata P625 (entity API)'
    wikidata_reference_gnis = any(reference['property'] in GNIS_REFERENCE or (isinstance(reference['value'], str) and reference['value'] in GNIS_REFERENCE)
                                  for claim in entity_coordinates for reference in claim['references']
                                  if latitude is not None and abs(claim['latitude'] - latitude) < 0.01 and abs(claim['longitude'] - longitude) < 0.01)
    coordinate_dimension_m = coordinate.get('dim') if coordinate else None
    place_text = ' '.join(clean_wikitext(infobox.get(key, '')) for key in ('place', 'location', 'locmapin', 'nearest_city', 'area'))
    if wikidata_row is not None:
        place_text += ' ' + wikidata_row.location_label
    unit_text = ' '.join(clean_wikitext(value) for key, value in infobox.items() if re.match(r'(units|combatant|strength|commander|casualties|notes)', key))
    articles[url] = dict(event_url=url, event_title=page['title'], wikibase_item=page.get('wikibase_item') or '', start=start, end=end,
                         date_precision=precision, date_source=date_source, latitude=latitude, longitude=longitude,
                         coordinate_source=coordinate_source, coordinate_dimension_m=coordinate_dimension_m, place_text=place_text,
                         unit_text=unit_text, lead=lead, body=body,
                         coordinate_gnis_flag=bool(re.search(r'\{\{\s*coord[^}]*(?:gnis|source:gnis)', wikitext, re.I)) or wikidata_reference_gnis,
                         is_campaign=bool(re.search(r'\b(War|Wars|Campaign|Expedition|Rebellion|Uprising|Exodus|Conflict|Removal|Trail of)\b', page['title'])),
                         is_site=bool(re.search(r'Infobox\s+NRHP|Infobox\s+historic site|Infobox\s+protected area|State Historic Site|Battlefield', wikitext[:4000], re.I)),
                         infobox_type=infobox_type(wikitext))
articles = pd.DataFrame(articles.values())
articles['article_kind'] = ['event' if EVENT_INFOBOX.search(kind) or (not kind and EVENT_TITLE.search(title)) else
                            'site' if SITE_INFOBOX.search(kind) or (not kind and re.search(r'Battlefield|Site\b|Historic', title)) else 'other'
                            for kind, title in zip(articles.infobox_type, articles.event_title)]
articles['span_days'] = (articles.end - articles.start).dt.days
located_articles = articles.dropna(subset=['latitude', 'longitude'])
points = gpd.GeoDataFrame(located_articles, geometry=gpd.points_from_xy(located_articles.longitude, located_articles.latitude), crs=4326)
article_states = gpd.sjoin(points, states, how='left', predicate='within').groupby(level=0).STUSPS.first()
articles['point_state'] = article_states.reindex(articles.index)
articles.drop(columns=['body']).to_csv(output_folder / 'wikipedia_candidate_articles.csv', index=False)

# Candidate pairs: every article whose date overlaps the row --------------------
search_urls = {}
for row_id, result in search_results.items():
    for title in result['titles']:
        resolved = title_map.get(title, {}).get('resolved_title', title)
        search_urls.setdefault(int(row_id), set()).add('https://en.wikipedia.org/wiki/' + resolved.replace(' ', '_'))

dated_articles = articles[articles.start.notna() & (articles.date_precision >= 10) & articles.article_kind.isin(['event', 'site']) & (articles.span_days <= 31)]
pairs = []
for row in rows.dropna(subset=['heitman_start']).itertuples():
    period_states = [code for code in str(row.period_states).split('; ') if code and code != 'nan']
    overlap = dated_articles[(dated_articles.start <= row.heitman_end + pd.Timedelta(days=1)) & (dated_articles.end >= row.heitman_start - pd.Timedelta(days=1))]
    for article in overlap.itertuples():
        day_level = article.date_precision >= 11 and row.heitman_date_precision == 'day'
        exact_overlap = article.start <= row.heitman_end and article.end >= row.heitman_start
        if isinstance(article.point_state, str):
            state_agreement = article.point_state in period_states
            state_basis = f'point in {article.point_state}'
        else:
            names = [STATE_NAMES.get(code, '') for code in period_states] + sum((TERRITORY_NAMES.get(code, []) for code in period_states), [])
            text = article.place_text + ' ' + article.lead[:1500]
            named = [name for name in names if name and re.search(r'\b' + re.escape(name) + r'\b', text)]
            state_agreement = bool(named)
            state_basis = f'article names {named[0]}' if named else 'no point and no period state named'
        distance_to_period_state_km = ''
        if not state_agreement and isinstance(article.point_state, str) and period_states:
            point = gpd.GeoSeries(gpd.points_from_xy([article.longitude], [article.latitude]), crs=4326).to_crs(5070).iloc[0]
            distance_to_period_state_km = round(float(states_equal_area[states_equal_area.STUSPS.isin(period_states)].distance(point).min()) / 1000, 1)
        title_and_place = normalize(article.event_title + ' ' + article.place_text)
        lead_normalized = normalize(article.lead)
        place_hits, lead_hits, title_hits = [], [], []
        for phrase in place_phrases(row.place):
            full = normalize(phrase['phrase'])
            specific = normalize(phrase['specific'])
            if full in title_and_place or (len(specific.strip()) >= 5 and specific in title_and_place):
                place_hits.append(phrase['phrase'])
                if full in normalize(article.event_title) or (len(specific.strip()) >= 5 and specific in normalize(article.event_title)):
                    title_hits.append(phrase['phrase'])
            elif len(full.strip()) >= 8 and (fuzz.partial_ratio(full.strip(), title_and_place) >= 90 or
                                             (len(specific.strip()) >= 5 and any(fuzz.ratio(specific.strip(), word) >= 80 for word in title_and_place.split() if len(word) >= 5))):
                place_hits.append(phrase['phrase'] + ' (spelling variant)')
            elif full in lead_normalized:
                lead_hits.append(phrase['phrase'])
        regiments = heitman_regiments(row.troops_engaged)
        full_text = article.unit_text + ' ' + article.body
        unit_hits = [f'{ordinal(number)} {state_word + " " if state_word else ""}{arm}' for number, state_word, arm in regiments if regiment_pattern(number, state_word, arm).search(full_text)]
        pairs.append(dict(row_id=row.row_id, heitman_date_text=row.date_text, heitman_year=row.year, heitman_place=row.place,
                          heitman_troops=row.troops_engaged, period_states=row.period_states, event_title=article.event_title,
                          event_url=article.event_url, wikibase_item=article.wikibase_item, event_start=article.start.date(),
                          event_end=article.end.date(), event_date_source=article.date_source, date_agreement='day' if day_level else 'month only',
                          exact_date_overlap=exact_overlap, article_kind=article.article_kind, infobox_type=article.infobox_type,
                          state_agreement=state_agreement, distance_to_period_state_km=distance_to_period_state_km,
                          state_basis=state_basis, place_agreement='; '.join(place_hits), place_in_title='; '.join(title_hits), place_in_lead_only='; '.join(lead_hits),
                          unit_agreement='; '.join(unit_hits), heitman_regiment_count=len(regiments), found_by_row_search=article.event_url in search_urls.get(row.row_id, set()),
                          latitude=article.latitude, longitude=article.longitude, coordinate_source=article.coordinate_source,
                          coordinate_dimension_m=article.coordinate_dimension_m, coordinate_gnis_flag=article.coordinate_gnis_flag,
                          is_campaign=article.is_campaign, is_site=article.is_site, point_state=article.point_state))
pairs = pd.DataFrame(pairs)
place_agrees = pairs.place_agreement.ne('')
units_agree = pairs.unit_agreement.ne('')
pairs['meets_rule'] = (pairs.date_agreement.eq('day') & pairs.exact_date_overlap & ~pairs.is_campaign & pairs.state_agreement &
                       ((pairs.article_kind.eq('event') & (place_agrees | units_agree)) | (pairs.article_kind.eq('site') & place_agrees)))
pairs.to_csv(output_folder / 'wikipedia_join_all_pairs.csv', index=False)
print('articles', len(articles), 'dated', len(dated_articles), 'pairs (date and state)', len(pairs), 'meeting rule', int(pairs.meets_rule.sum()))


# Outputs --------------------------------------------------------------------
identifications_columns = ['row_id', 'identification', 'latitude', 'longitude', 'uncertainty_km', 'location_source_citation',
                           'identification_confidence', 'candidate_feature_ids']
matches = pairs[pairs.meets_rule].drop_duplicates(['row_id', 'event_url']).copy()
matches['agreement_strength'] = (matches.place_in_title.ne('').astype(int) * 4 + matches.place_agreement.ne('').astype(int) * 2 +
                                 matches.unit_agreement.ne('').astype(int))
strongest = matches.groupby('event_url').agreement_strength.transform('max')
outranked = matches[matches.agreement_strength < strongest]
matches = matches[matches.agreement_strength == strongest]
units_only = matches.place_agreement.eq('')
shared_units_only = matches[units_only].groupby('event_url').filter(lambda group: group.row_id.nunique() > 1 and group.heitman_place.nunique() > 1)
matches = matches[~matches.index.isin(shared_units_only.index)]
identification_records, review_records = [], []
for pair in shared_units_only.itertuples():
    review_records.append(dict(row_id=pair.row_id, review_reason='units alone match this article for several Heitman rows with different places on the same dates',
                               heitman_date_text=pair.heitman_date_text, heitman_year=pair.heitman_year, heitman_place=pair.heitman_place,
                               heitman_troops=pair.heitman_troops, event_title=pair.event_title, event_url=pair.event_url, event_start=pair.event_start,
                               event_end=pair.event_end, place_agreement=pair.place_agreement, unit_agreement=pair.unit_agreement,
                               state_basis=pair.state_basis, latitude=pair.latitude, longitude=pair.longitude))
for pair in outranked.itertuples():
    stronger_rows = '; '.join(str(value) for value in matches[matches.event_url == pair.event_url].row_id)
    review_records.append(dict(row_id=pair.row_id, review_reason=f'article meets the rule but Heitman row(s) {stronger_rows} on the same dates agree with it more closely',
                               heitman_date_text=pair.heitman_date_text, heitman_year=pair.heitman_year, heitman_place=pair.heitman_place,
                               heitman_troops=pair.heitman_troops, event_title=pair.event_title, event_url=pair.event_url, event_start=pair.event_start,
                               event_end=pair.event_end, place_agreement=pair.place_agreement, unit_agreement=pair.unit_agreement,
                               state_basis=pair.state_basis, latitude=pair.latitude, longitude=pair.longitude))
for row_id, group in matches.groupby('row_id'):
    located = group.dropna(subset=['latitude'])
    if len(group) > 1:
        if len(located) == len(group):
            points = gpd.GeoSeries(gpd.points_from_xy(located.longitude.astype(float), located.latitude.astype(float)), crs=4326).to_crs(5070)
            spread_km = max(points.iloc[i].distance(points.iloc[j]) for i in range(len(points)) for j in range(len(points))) / 1000
        else:
            spread_km = float('inf')
        if spread_km > 5:
            for pair in group.itertuples():
                review_records.append(dict(row_id=row_id, review_reason=f'{len(group)} articles meet the rule; points {"not all available" if spread_km == float("inf") else f"{spread_km:.1f} km apart"}',
                                           heitman_date_text=pair.heitman_date_text, heitman_year=pair.heitman_year, heitman_place=pair.heitman_place,
                                           heitman_troops=pair.heitman_troops, event_title=pair.event_title, event_url=pair.event_url,
                                           event_start=pair.event_start, event_end=pair.event_end, place_agreement=pair.place_agreement,
                                           unit_agreement=pair.unit_agreement, state_basis=pair.state_basis, latitude=pair.latitude, longitude=pair.longitude))
            continue
        group = group.assign(rank=group.article_kind.eq('event').astype(int) * 4 + group.place_agreement.ne('').astype(int) * 2 + group.unit_agreement.ne('').astype(int))
        group = group.sort_values('rank', ascending=False)
    chosen = group.iloc[0]
    others = [title for title in group.event_title.iloc[1:]]
    agreement = '; '.join(filter(None, [f'place: {chosen.place_agreement}' if chosen.place_agreement else '', f'units: {chosen.unit_agreement}' if chosen.unit_agreement else '']))
    confidence = 'high' if chosen.place_agreement and chosen.unit_agreement and chosen.exact_date_overlap else 'medium'
    date_range = str(chosen.event_start) if chosen.event_start == chosen.event_end else f'{chosen.event_start} to {chosen.event_end}'
    identification = f'{chosen.event_title}, {date_range} ({agreement}; {chosen.state_basis})'
    if others:
        identification += f'; also meets the rule, same site within 5 km: {"; ".join(others)}'
    if pd.isna(chosen.latitude) or chosen.coordinate_source.startswith('Wikidata'):
        review_records.append(dict(row_id=row_id, review_reason='identified, article gives no coordinates' + (' (Wikidata point not used: no source beyond the article)' if pd.notna(chosen.latitude) else ''), heitman_date_text=chosen.heitman_date_text,
                                   heitman_year=chosen.heitman_year, heitman_place=chosen.heitman_place, heitman_troops=chosen.heitman_troops,
                                   event_title=chosen.event_title, event_url=chosen.event_url, event_start=chosen.event_start, event_end=chosen.event_end,
                                   place_agreement=chosen.place_agreement, unit_agreement=chosen.unit_agreement, state_basis=chosen.state_basis,
                                   latitude='', longitude=''))
        continue
    dimension = pd.to_numeric(chosen.coordinate_dimension_m, errors='coerce')
    uncertainty_km = round(max(1.0, dimension / 2000), 1) if pd.notna(dimension) else 5.0
    coordinate_note = chosen.coordinate_source + (f', Wikidata {chosen.wikibase_item}' if chosen.wikibase_item else '')
    coordinate_note += '; coordinate template cites the Geographic Names Information System' if chosen.coordinate_gnis_flag else ''
    coordinate_note += f'; stated dimension {int(dimension)} m' if pd.notna(dimension) else '; no stated dimension, radius set to 5 km'
    citation = (f"Wikipedia, '{chosen.event_title}', {chosen.event_url} (date {date_range}, {chosen.event_date_source}); coordinates: {coordinate_note}. "
                f"Matched to Heitman (1903) by date, state and {'place and units' if confidence == 'high' else ('place' if chosen.place_agreement else 'units')}")
    identification_records.append(dict(row_id=row_id, identification=identification, latitude=float(chosen.latitude), longitude=float(chosen.longitude),
                                       uncertainty_km=uncertainty_km, location_source_citation=citation, identification_confidence=confidence,
                                       candidate_feature_ids=''))

near_misses = pairs[~pairs.meets_rule & pairs.date_agreement.eq('day') & ~pairs.is_campaign & ~pairs.row_id.isin(matches.row_id) & ~pairs.row_id.isin(outranked.row_id) & ~pairs.row_id.isin(shared_units_only.row_id) &
                    ((~pairs.state_agreement & (pairs.place_agreement.ne('') | pairs.unit_agreement.ne(''))) |
                     (pairs.state_agreement & (pairs.place_agreement.ne('') | pairs.unit_agreement.ne('')) & ~pairs.exact_date_overlap) |
                     (pairs.state_agreement & pairs.place_in_lead_only.ne('') & pairs.exact_date_overlap))]
for pair in near_misses.itertuples():
    reason = (f'state disagrees: article point in {pair.point_state}, Heitman period states {pair.period_states}, {pair.distance_to_period_state_km} km from them'
              if not pair.state_agreement else ('dates differ by one day' if not pair.exact_date_overlap else 'place named only in the article lead'))
    review_records.append(dict(row_id=pair.row_id, review_reason=reason, heitman_date_text=pair.heitman_date_text, heitman_year=pair.heitman_year,
                               heitman_place=pair.heitman_place, heitman_troops=pair.heitman_troops, event_title=pair.event_title, event_url=pair.event_url,
                               event_start=pair.event_start, event_end=pair.event_end, place_agreement=pair.place_agreement or pair.place_in_lead_only,
                               unit_agreement=pair.unit_agreement, state_basis=pair.state_basis, latitude=pair.latitude, longitude=pair.longitude))

identified = pd.DataFrame(identification_records, columns=identifications_columns).sort_values('row_id')
review = pd.DataFrame(review_records).sort_values(['row_id', 'event_title']) if review_records else pd.DataFrame()
identified.to_csv(output_folder / 'heitman_engagement_identifications_wikipedia.csv', index=False)
review.to_csv(output_folder / 'heitman_wikipedia_join_review.csv', index=False)
residue = rows[~rows.row_id.isin(identified.row_id)][['row_id', 'year', 'date_text', 'place', 'state_or_territory', 'troops_engaged']].copy()
residue['residue_reason'] = 'no Wikipedia or National Register article meets the date, state and place or units rule'
residue.loc[residue.row_id.isin(review.row_id if len(review) else []), 'residue_reason'] = 'listed for review (see heitman_wikipedia_join_review.csv)'
residue.to_csv(output_folder / 'heitman_identification_residue.csv', index=False)
print('identified', len(identified), 'high', int((identified.identification_confidence == 'high').sum()), 'review rows', review.row_id.nunique() if len(review) else 0, 'residue', len(residue))
