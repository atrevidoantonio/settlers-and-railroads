"""Place-name matching for rows that no source identifies.

Candidates: the army post gazetteer for post names (active at the date; stated offsets applied), then the Geographic Names
Information System, official and variant names, in the period states and the states adjacent to them. A candidate is
chosen when it is the only one, when a direction clue in Heitman's entry ("southeast of Los Lunas") leaves one, or when it
is clearly nearest the located engagements of the same companies within 30 days (the itinerary anchor). Scouts and marches
from a post are not placed; no point with a radius over 50 km is used.
Output: data/heitman/heitman_residue_place_name_points.csv.
Usage: python heitman_residue_place_names.py <project> [shard_index shard_count]; with shards, writes /tmp parts; then
python heitman_residue_place_names.py <project> combine <shard_count>"""
import math
import re
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

project = Path(sys.argv[1])
heitman_folder = project / 'data/heitman'
if len(sys.argv) > 2 and sys.argv[2] == 'combine':
    parts = pd.concat([pd.read_csv(f'/tmp/heitman_residue_part_{index}.csv') for index in range(int(sys.argv[3]))], ignore_index=True).sort_values('row_id')
    parts.to_csv(heitman_folder / 'heitman_residue_place_name_points.csv', index=False)
    print(parts.groupby('status_before').latitude.agg(lambda values: f'{values.notna().sum()} of {len(values)}').to_string())
    print(parts.method.str.replace(r'\d+', 'N', regex=True).str.extract(r'^([^;:]+)', expand=False).value_counts().head(14).to_string())
    sys.exit()
shard_index, shard_count = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 1)
geocoded = pd.read_csv(heitman_folder / 'heitman_geocoded.csv', low_memory=False)
engagements = pd.read_csv(heitman_folder / 'heitman_engagements_1790_1902.csv')
resolution = pd.read_csv(heitman_folder / 'heitman_element_resolution.csv').set_index('row_id')
posts = pd.read_csv(heitman_folder / 'army_posts_gazetteer.csv')
gnis = pd.read_pickle('/tmp/gnis_all.pkl').drop_duplicates('FEATURE_ID').set_index('FEATURE_ID')
gnis['PRIM_LAT_DEC'] = pd.to_numeric(gnis.PRIM_LAT_DEC, errors='coerce')
gnis['PRIM_LONG_DEC'] = pd.to_numeric(gnis.PRIM_LONG_DEC, errors='coerce')
gnis = gnis[gnis.PRIM_LAT_DEC.abs() > 1]
variants = pd.read_pickle('/tmp/gnis_variants.pkl').dropna()
variants = variants[variants.feature_id.isin(gnis.index)]
variants['STATE_ALPHA'] = variants.feature_id.map(gnis.STATE_ALPHA)
states = gpd.read_file(project / 'data/boundaries/cb_2018_us_state_20m.shp')[['STUSPS', 'NAME', 'geometry']].to_crs(5070)
state_names = dict(zip(states.NAME, states.STUSPS))
adjacent_states = {row.STUSPS: set(states[states.geometry.touches(row.geometry)].STUSPS) for row in states.itertuples()}

rows = geocoded.merge(engagements[['row_id', 'month', 'day', 'troops_engaged']], on='row_id', how='left')
rows['event_date'] = pd.to_datetime(dict(year=rows.year, month=rows.month.fillna(6), day=rows.day.fillna(15)), errors='coerce')
previously_residue = rows.location_status.fillna('').str.startswith('place-name match (residue')
before_rebuild_status = pd.read_csv(heitman_folder / 'heitman_geocoded_before_wikipedia_rebuild.csv', low_memory=False).set_index('row_id').location_status
rows['status_for_residue'] = rows.location_status.where(~previously_residue, rows.row_id.map(before_rebuild_status))

ARM = {'inf': 'inf', 'cav': 'cav', 'dragoons': 'dragoons', 'art': 'art', 'arty': 'art', 'mtd rifles': 'rifles', 'mounted rifles': 'rifles', 'mounted riflemen': 'rifles'}


def company_tokens(troops):
    tokens, regiments = set(), set()
    for clause in str(troops).lower().split(';'):
        for segment in re.split(r'(?<=inf|cav|art)\b\.?', clause):
            match = re.search(r'(\d{1,2})\s+(mtd rifles|mounted rifles|mounted riflemen|dragoons|arty|inf|cav|art)\b', segment)
            if not match:
                continue
            regiment = f'{match.group(1)} {ARM[match.group(2)]}'
            regiments.add(regiment)
            letters = re.findall(r'\b([a-m])\b', segment[:match.start()].replace('detachs', '').replace('detach', ''))
            tokens |= {f'{letter.upper()} {regiment}' for letter in letters if letter != 'j'}
    return tokens, regiments


parsed = rows.troops_engaged.map(company_tokens)
rows['company_tokens'] = parsed.map(lambda value: value[0])
rows['regiment_tokens'] = parsed.map(lambda value: value[1])
located = rows[rows.reported_latitude.notna() & ~previously_residue].copy()


def haversine_km(latitude_a, longitude_a, latitude_b, longitude_b):
    radians = np.pi / 180
    return 12742 * np.arcsin(np.sqrt(np.sin((latitude_b - latitude_a) * radians / 2) ** 2 + np.cos(latitude_a * radians) * np.cos(latitude_b * radians) * np.sin((longitude_b - longitude_a) * radians / 2) ** 2))


def bearing_degrees(latitude_a, longitude_a, latitude_b, longitude_b):
    y = math.sin(math.radians(longitude_b - longitude_a)) * math.cos(math.radians(latitude_b))
    x = math.cos(math.radians(latitude_a)) * math.sin(math.radians(latitude_b)) - math.sin(math.radians(latitude_a)) * math.cos(math.radians(latitude_b)) * math.cos(math.radians(longitude_b - longitude_a))
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def offset_point(latitude, longitude, distance_km, bearing):
    return (latitude + distance_km * math.cos(math.radians(bearing)) / 110.95,
            longitude + distance_km * math.sin(math.radians(bearing)) / (111.32 * math.cos(math.radians(latitude))))


DIRECTIONS = {'north': 0, 'northeast': 45, 'east': 90, 'southeast': 135, 'south': 180, 'southwest': 225, 'west': 270, 'northwest': 315,
              'n': 0, 'ne': 45, 'e': 90, 'se': 135, 's': 180, 'sw': 225, 'w': 270, 'nw': 315}


def itinerary_anchor(row):
    window = located[(located.row_id != row.row_id) & ((located.event_date - row.event_date).abs() <= pd.Timedelta(days=30))]
    shared = window[window.company_tokens.map(lambda tokens: bool(tokens & row.company_tokens))]
    basis = 'same companies'
    if shared.empty:
        shared = window[window.regiment_tokens.map(lambda tokens: bool(tokens & row.regiment_tokens)) & (window.state_or_territory == row.state_or_territory)]
        basis = 'same regiment in the same state'
    if shared.empty:
        return None
    return float(shared.reported_latitude.median()), float(shared.reported_longitude.median()), basis, '; '.join(str(value) for value in shared.row_id.head(6))


def feature_point(feature_id, place_text, anchor=None):
    feature = gnis.loc[feature_id]
    latitude, longitude = float(feature.PRIM_LAT_DEC), float(feature.PRIM_LONG_DEC)
    source_latitude, source_longitude = pd.to_numeric(feature.SOURCE_LAT_DEC, errors='coerce'), pd.to_numeric(feature.SOURCE_LONG_DEC, errors='coerce')
    wide = feature.FEATURE_CLASS in ('Range', 'Ridge', 'Area', 'Basin', 'Valley', 'Flat', 'Plain', 'Swamp', 'Island', 'Bay', 'Lake')
    if feature.FEATURE_CLASS != 'Stream' or pd.isna(source_latitude) or abs(source_latitude) < 1:
        return latitude, longitude, (20.0 if wide else 5.0), 'primary point'
    length = float(haversine_km(latitude, longitude, source_latitude, source_longitude))
    if re.search(r'(?i)\bhead', place_text):
        return source_latitude, source_longitude, 15.0, 'source point (Heitman: head or headwaters)'
    if re.search(r'(?i)\bmouth', place_text):
        return latitude, longitude, 10.0, 'mouth (Heitman: mouth)'
    if anchor is not None:
        fractions = np.linspace(0, 1, 101)
        line_latitudes = latitude + fractions * (source_latitude - latitude)
        line_longitudes = longitude + fractions * (source_longitude - longitude)
        nearest = int(np.argmin(haversine_km(anchor[0], anchor[1], line_latitudes, line_longitudes)))
        return float(line_latitudes[nearest]), float(line_longitudes[nearest]), round(min(25.0, max(5.0, length / 4)), 1), 'point on the mouth-to-source line nearest the anchor'
    return (latitude + source_latitude) / 2, (longitude + source_longitude) / 2, round(length / 2, 1), 'midpoint of the mouth-to-source line, radius half its length'


GENERIC = r'\b(near|on|at|the|of|and|in|from|head|headwaters|mouth|scout|camp near|vicinity|country)\b'
name_index = {}
CLASSES_FOR_GENERIC = {generic: {'Stream'} for generic in ('creek', 'river', 'fork', 'wash', 'branch', 'run', 'arroyo')}
CLASSES_FOR_GENERIC.update({generic: {'Summit', 'Range', 'Ridge', 'Cliff'} for generic in ('mountain', 'peak', 'butte', 'hill', 'mesa', 'bluff', 'range', 'ridge')})
CLASSES_FOR_GENERIC.update({'canyon': {'Valley', 'Gap'}, 'pass': {'Gap'}, 'valley': {'Valley', 'Basin', 'Flat'}, 'spring': {'Spring', 'Well'},
                            'well': {'Well', 'Spring'}, 'lake': {'Lake', 'Reservoir', 'Swamp'}, 'swamp': {'Swamp', 'Area'}, 'hammock': {'Swamp', 'Island', 'Woods', 'Area'},
                            'cave': {'Cave'}, 'prairie': {'Flat', 'Plain', 'Area'}, 'inlet': {'Bay', 'Channel'}, 'island': {'Island'}})
GENERIC_TERMS = {'river', 'creek', 'fork', 'mountain', 'hill', 'butte', 'canyon', 'valley', 'spring', 'lake', 'pass', 'peak', 'mesa', 'swamp', 'hammock',
                 'wash', 'well', 'gap', 'draw', 'basin', 'flat', 'prairie', 'plain', 'island', 'bay', 'inlet', 'cave', 'range', 'ridge', 'point', 'bend', 'bluff'}


def names_for_state(state):
    if state not in name_index:
        official = gnis[gnis.STATE_ALPHA == state].FEATURE_NAME
        variant = variants[variants.STATE_ALPHA == state].set_index('feature_id').feature_name
        name_index[state] = pd.concat([official, variant])
    return name_index[state]


def place_parts(place):
    text = re.sub(r'\([^)]*\)', ' ', str(place))
    text = re.sub(r',\s*[A-Z][A-Za-z. ]{1,8}\.?\s*$', '', text.strip())
    text = re.sub(r'\b(\w+(?:ern)?)\s+of\s+[A-Z][\w\' ]+$', '', text) if re.search(r'\b(north|south|east|west|northeast|northwest|southeast|southwest)\s+of\b', text, re.I) else text
    text = re.sub(r'\bFt\b\.?', 'Fort', text)
    text = re.sub(r'\bCr\b\.?', 'Creek', text)
    parts = []
    for part in re.split(r',|\bor\b|\band\b|\bnear\b|\bbetween\b', text):
        name = re.sub(GENERIC, ' ', part, flags=re.I).strip(" .'")
        name = re.sub(r'\s+', ' ', name)
        if len(name) >= 4 and not re.fullmatch(r'(?i)(river|creek|mountains?|valley|canyon|springs?|fork|miles?.*)', name):
            parts.append(name)
    return parts


def fuzzy_candidates(place, search_states, period_states=None):
    found = []
    period_states = period_states if period_states is not None else search_states
    for name in place_parts(place):
        for state in search_states:
            required = 92 if state in period_states else 95
            names = names_for_state(state)
            for match, score, feature_id in process.extract(name, names, scorer=fuzz.WRatio, limit=20, score_cutoff=85):
                feature_name = match.lower().replace(' (historical)', '')
                heitman_generic, feature_generic = name.lower().split()[-1], feature_name.split()[-1]
                same_generic = (heitman_generic.rstrip('s') not in GENERIC_TERMS or
                                (heitman_generic.rstrip('s') == feature_generic.rstrip('s') and (heitman_generic.endswith('s') == feature_generic.endswith('s') or feature_generic.rstrip('s') in ('spring', 'well'))))
                allowed_classes = CLASSES_FOR_GENERIC.get(heitman_generic.rstrip('s'))
                class_fits = allowed_classes is None or gnis.loc[feature_id, 'FEATURE_CLASS'] in allowed_classes
                if fuzz.ratio(name.lower().replace("'", ''), feature_name.replace("'", '')) >= required and same_generic and class_fits:
                    found.append(feature_id)
    return list(dict.fromkeys(found))


def post_key(name):
    return re.sub(r'[^a-z]', '', re.sub(r'\b(fort|ft|camp|cantonment|post of|old|new|\(.*\))\b', '', str(name).lower().replace('ln', 'in')))


posts['key'] = posts.name.map(post_key)
posts['state_code'] = posts.state.map(state_names)


def post_candidates(place, year, search_states):
    match = re.search(r"\b(?:Old\s+)?(?:Ft|Fort|Camp|Cantonment)\.?\s*\^?\s*([A-Z][\w'.]*(?:\s+[A-Z][\w'.]*){0,2})", str(place))
    if not match:
        return []
    key = post_key(match.group(1))
    if len(key) < 3:
        return []
    named = posts[posts.state_code.isin(search_states)]
    named = named[named.key.map(lambda value: fuzz.ratio(key, value) >= 88)]
    if len(named) > 1:
        named = named[(pd.to_numeric(named.established, errors='coerce').fillna(0) <= year + 1) & (pd.to_numeric(named.abandoned, errors='coerce').fillna(3000) >= year - 1)]
    return list(named.itertuples())


def stream_length_km(feature_id):
    feature = gnis.loc[feature_id]
    source_latitude, source_longitude = pd.to_numeric(feature.SOURCE_LAT_DEC, errors='coerce'), pd.to_numeric(feature.SOURCE_LONG_DEC, errors='coerce')
    if pd.isna(source_latitude) or abs(source_latitude) < 1:
        return 0.0
    return float(haversine_km(feature.PRIM_LAT_DEC, feature.PRIM_LONG_DEC, source_latitude, source_longitude))


def longer_namesake_nearby(feature_id, search_states):
    feature = gnis.loc[feature_id]
    if feature.FEATURE_CLASS != 'Stream':
        return False
    namesakes = gnis[(gnis.FEATURE_NAME == feature.FEATURE_NAME) & (gnis.FEATURE_CLASS == 'Stream') & gnis.STATE_ALPHA.isin(search_states) & (gnis.index != feature_id)]
    return any(stream_length_km(other) > stream_length_km(feature_id) for other in namesakes.index)


def distance_to_states_km(latitude, longitude, codes):
    point = gpd.GeoSeries(gpd.points_from_xy([longitude], [latitude]), crs=4326).to_crs(5070).iloc[0]
    return float(states[states.STUSPS.isin(codes)].distance(point).min()) / 1000 if codes else 0.0


medal_matches_path = heitman_folder / 'heitman_medal_of_honor_matches.csv'
medal_matches = pd.read_csv(medal_matches_path) if medal_matches_path.exists() else pd.DataFrame(columns=['row_id', 'agreement', 'place_of_action', 'recipient'])
medal_matches = medal_matches[medal_matches.agreement == 'company and regiment'].drop_duplicates('row_id').set_index('row_id')

records = []
residue = rows[((rows.location_basis == 'not located') | previously_residue) & rows.status_for_residue.isin(['ambiguous', 'stream line only', 'unmatched', 'partially_matched', 'no_state'])]
for position, row in enumerate(residue.itertuples()):
    if position % shard_count != shard_index:
        continue
    place = str(row.place)
    period_states = str(resolution.loc[row.row_id, 'period_states']).split('; ') if row.row_id in resolution.index else []
    period_states = [state for state in period_states if state and state != 'nan']
    search_states = sorted(set(period_states) | set().union(*(adjacent_states.get(state, set()) for state in period_states))) if period_states else []
    result = dict(row_id=row.row_id, place=place, status_before=row.status_for_residue, candidate_count=0, latitude=np.nan, longitude=np.nan,
                  uncertainty_km=np.nan, method='', location_source_citation='not found')
    if re.search(r'(?i)\bcountry\b', place) and not re.search(r'(?i)\b(creek|river|spring|canyon|mountain|butte|fort|camp)\b', place):
        result['method'] = 'a region (country), not a site'
        records.append(result)
        continue
    if re.match(r'(?i)\s*(scouts?|expedition|pursuit|march|operations)\s+(from|of)\b', place) or re.search(r'(?i)scout from\s*$', place):
        result['method'] = 'a scout or march from a post; Heitman gives no site'
        records.append(result)
        continue
    offset = re.search(r'(?i)(\d+)\s+miles?\s+(north|south|east|west|northeast|northwest|southeast|southwest|above|below|beyond)?\s*(?:of|from)?\s*(?:Old\s+)?(?:Ft|Fort|Camp)\b', place)
    post_hits = post_candidates(place, int(row.year), period_states or search_states)
    if post_hits:
        post = post_hits[0] if len(post_hits) == 1 else None
        if post is None:
            result['method'] = f'{len(post_hits)} active posts match the name'
        else:
            latitude, longitude, uncertainty, where = post.latitude, post.longitude, 3.0, 'at the post'
            if offset and offset.group(2) and offset.group(2).lower() in DIRECTIONS:
                latitude, longitude = offset_point(post.latitude, post.longitude, int(offset.group(1)) * 1.609344, DIRECTIONS[offset.group(2).lower()])
                uncertainty, where = max(5.0, round(int(offset.group(1)) * 1.609344 * 0.25, 1)), f'{offset.group(1)} miles {offset.group(2)} of the post, offset applied'
            elif offset:
                uncertainty, where = round(int(offset.group(1)) * 1.609344, 1), f'{offset.group(1)} miles from the post, direction not stated; radius the stated distance'
            elif re.search(r'(?i)\bnear\b', place):
                uncertainty, where = 15.0, 'near the post; the post marks a reference, radius 15 km'
            result.update(latitude=latitude, longitude=longitude, uncertainty_km=uncertainty, candidate_count=1, method=f'post gazetteer: {where}',
                          location_source_citation=f"Heitman (1903), vol. 2, entry as printed; {post.name} ({post.state}, active {post.established} to {post.abandoned}) from data/heitman/army_posts_gazetteer.csv ({post.date_source}); {where}")
        records.append(result)
        continue
    feature_ids = []
    if row.status_for_residue == 'stream line only':
        feature_id = resolution.loc[row.row_id, 'stream_feature_id'] if row.row_id in resolution.index else np.nan
        feature_id = feature_id if pd.notna(feature_id) else row.gnis_feature_id
        feature_ids = [str(int(float(feature_id)))] if pd.notna(feature_id) and re.match(r'^[\d.]+$', str(feature_id)) else []
    elif row.status_for_residue == 'ambiguous' and row.row_id in resolution.index:
        feature_ids = [value.strip() for value in str(resolution.loc[row.row_id, 'candidate_feature_ids']).split('; ') if value.strip().isdigit()]
    if not feature_ids and search_states:
        feature_ids = fuzzy_candidates(place, search_states, period_states)
    feature_ids = [feature_id for feature_id in feature_ids if feature_id in gnis.index and (not search_states or gnis.loc[feature_id, 'STATE_ALPHA'] in search_states)]
    outside = [feature_id for feature_id in feature_ids if gnis.loc[feature_id, 'STATE_ALPHA'] not in period_states]
    feature_ids = [feature_id for feature_id in feature_ids if feature_id not in outside or
                   distance_to_states_km(gnis.loc[feature_id, 'PRIM_LAT_DEC'], gnis.loc[feature_id, 'PRIM_LONG_DEC'], period_states) <= 60]
    if len(feature_ids) > 1:
        candidate_latitudes = gnis.loc[feature_ids, 'PRIM_LAT_DEC'].to_numpy()
        candidate_longitudes = gnis.loc[feature_ids, 'PRIM_LONG_DEC'].to_numpy()
        spread = max(float(haversine_km(candidate_latitudes[i], candidate_longitudes[i], candidate_latitudes[j], candidate_longitudes[j]))
                     for i in range(len(feature_ids)) for j in range(i + 1, len(feature_ids)))
        if spread <= 15 and all(gnis.loc[value, 'FEATURE_CLASS'] != 'Stream' for value in feature_ids):
            feature_ids = feature_ids[:1]
    feature_ids = [value for value in feature_ids if gnis.loc[value, 'FEATURE_CLASS'] not in ('Area', 'Plain', 'Civil', 'Census', 'Forest', 'Reserve', 'Park')]
    names_natural_feature = any(word.rstrip('s') in GENERIC_TERMS for word in re.findall(r'[a-z]+', place.lower()))
    names_settlement = bool(re.search(r'(?i)\b(ranch|town|village|station|mission|agency|city|settlement|house|mills?|store|ferry|crossing)\b', place))
    if names_natural_feature and not names_settlement:
        feature_ids = [value for value in feature_ids if gnis.loc[value, 'FEATURE_CLASS'] != 'Populated Place']
    result['candidate_count'] = len(feature_ids)
    direction = re.search(r'(?i)\b(north|south|east|west|northeast|northwest|southeast|southwest)\s+of\s+([A-Z][\w\' ]+?)\s*(?:,|$)', place)
    if direction and len(feature_ids) > 1:
        reference_ids = fuzzy_candidates(direction.group(2), period_states or search_states)
        reference_ids = [value for value in reference_ids if gnis.loc[value, 'FEATURE_CLASS'] in ('Populated Place', 'Locale', 'Military', 'Civil')]
        if len(reference_ids) >= 1:
            reference = gnis.loc[reference_ids[0]]
            wanted = DIRECTIONS[direction.group(1).lower()]
            kept = [value for value in feature_ids if abs(((bearing_degrees(reference.PRIM_LAT_DEC, reference.PRIM_LONG_DEC, gnis.loc[value, 'PRIM_LAT_DEC'], gnis.loc[value, 'PRIM_LONG_DEC']) - wanted) + 180) % 360 - 180) <= 67.5
                    and haversine_km(reference.PRIM_LAT_DEC, reference.PRIM_LONG_DEC, gnis.loc[value, 'PRIM_LAT_DEC'], gnis.loc[value, 'PRIM_LONG_DEC']) <= 200]
            if len(kept) == 1:
                latitude, longitude, uncertainty, where = feature_point(kept[0], place)
                feature = gnis.loc[kept[0]]
                result.update(latitude=latitude, longitude=longitude, uncertainty_km=uncertainty,
                              method=f'direction clue: the only one of {len(feature_ids)} candidates {direction.group(1).lower()} of {reference.FEATURE_NAME} within 200 km; {where}',
                              location_source_citation=f"Heitman (1903), vol. 2, entry as printed ({direction.group(0).strip()}); the Geographic Names Information System feature {kept[0]} ({feature.FEATURE_NAME}, {feature.COUNTY_NAME} County, {feature.STATE_ALPHA}), the only candidate in that direction from feature {reference_ids[0]} ({reference.FEATURE_NAME}); {where}")
                records.append(result)
                continue
    anchor = itinerary_anchor(row)
    if not feature_ids:
        result['method'] = 'no Geographic Names Information System candidate in the period or adjacent states'
    elif anchor is None:
        if len(feature_ids) == 1 and re.match(r'(?i)\s*between\b', place):
            result['method'] = 'between two features; only one found'
        elif len(feature_ids) == 1 and longer_namesake_nearby(feature_ids[0], search_states):
            result['method'] = 'single in-state candidate, but a longer stream of the same name lies in an adjacent state; no itinerary anchor'
        elif len(feature_ids) == 1 and row.status_for_residue == 'stream line only' and pd.notna(row.stream_midpoint_latitude) and not re.search(r'(?i)\b(head|mouth)', place):
            result.update(latitude=row.stream_midpoint_latitude, longitude=row.stream_midpoint_longitude, uncertainty_km=round(row.stream_length_in_state_km / 2, 1),
                          method='stream reach midpoint within the period state; no itinerary anchor',
                          location_source_citation=f"Heitman (1903), vol. 2, entry as printed; the Geographic Names Information System feature {feature_ids[0]}, midpoint of the reach in the period state, radius half the reach")
        elif len(feature_ids) == 1:
            latitude, longitude, uncertainty, where = feature_point(feature_ids[0], place)
            feature = gnis.loc[feature_ids[0]]
            result.update(latitude=latitude, longitude=longitude, uncertainty_km=uncertainty, method=f'single candidate; no itinerary anchor; {where}',
                          location_source_citation=f"Heitman (1903), vol. 2, entry as printed; the Geographic Names Information System feature {feature_ids[0]} ({feature.FEATURE_NAME}, {feature.COUNTY_NAME} County, {feature.STATE_ALPHA}), the only candidate, {where}")
        else:
            result['method'] = f'{len(feature_ids)} candidates and no located engagement of the same companies within 30 days'
    else:
        anchor_latitude, anchor_longitude, basis, anchor_rows = anchor
        scored = []
        for feature_id in feature_ids:
            latitude, longitude, uncertainty, where = feature_point(feature_id, place, (anchor_latitude, anchor_longitude))
            scored.append((float(haversine_km(anchor_latitude, anchor_longitude, latitude, longitude)), feature_id, latitude, longitude, uncertainty, where))
        scored.sort()
        nearest_distance, feature_id, latitude, longitude, uncertainty, where = scored[0]
        second_distance = scored[1][0] if len(scored) > 1 else np.inf
        if nearest_distance <= 75 and (second_distance >= 2 * nearest_distance or second_distance - nearest_distance >= 100):
            feature = gnis.loc[feature_id]
            result.update(latitude=round(latitude, 6), longitude=round(longitude, 6), uncertainty_km=uncertainty,
                          method=f"nearest of {len(scored)} candidates to the itinerary anchor ({basis}), {nearest_distance:.0f} km; next {second_distance:.0f} km; {where}",
                          location_source_citation=(f"Heitman (1903), vol. 2, entry as printed; the Geographic Names Information System feature {feature_id} ({feature.FEATURE_NAME}, "
                                                    f"{feature.COUNTY_NAME} County, {feature.STATE_ALPHA}), {where}; chosen as nearest to the located engagements of the {basis} within 30 days (rows {anchor_rows})"))
        else:
            result['method'] = f'{len(scored)} candidates; nearest {nearest_distance:.0f} km from the itinerary anchor, next {second_distance:.0f} km; not decisive'
    records.append(result)

output = pd.DataFrame(records)
for index, row_id in output.row_id.items():
    if row_id in medal_matches.index and output.at[index, 'location_source_citation'] != 'not found':
        output.at[index, 'location_source_citation'] += (f"; engagement identified by date, state, company and regiment in the Wikipedia List of Medal of Honor recipients "
                                                         f"for the Indian Wars ({medal_matches.loc[row_id, 'recipient']}, place of action: {medal_matches.loc[row_id, 'place_of_action']})")
stated_miles = output.place.str.extract(r'(?i)(\d+)\s+miles?', expand=False).astype(float) * 1.609344
widen = output.latitude.notna() & stated_miles.notna() & ~output.method.str.startswith('post gazetteer') & (output.uncertainty_km < stated_miles)
output.loc[widen, 'uncertainty_km'] = stated_miles[widen].round(1)
output.loc[widen, 'method'] = output.loc[widen, 'method'] + '; radius widened to the distance Heitman states'
too_coarse = output.uncertainty_km > 50
output.loc[too_coarse, 'method'] = output.loc[too_coarse, 'method'] + '; not used: radius ' + output.loc[too_coarse, 'uncertainty_km'].astype(str) + ' km exceeds 50 km'
output.loc[too_coarse, ['latitude', 'longitude', 'uncertainty_km']] = np.nan
output.loc[too_coarse, 'location_source_citation'] = 'not found'
output.to_csv(heitman_folder / 'heitman_residue_place_name_points.csv' if shard_count == 1 else f'/tmp/heitman_residue_part_{shard_index}.csv', index=False)
print(output.groupby('status_before').latitude.agg(lambda values: f'{values.notna().sum()} of {len(values)}').to_string())
print(output.method.str.replace(r'\d+', 'N', regex=True).str.extract(r'^([^;:]+)', expand=False).value_counts().head(12).to_string())
